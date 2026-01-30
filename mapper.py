"""
Module B: The Mapper (标的映射模块) - 网络优化版 v2
将抽象的"叙事话题"映射到具体的"A股标的"

网络适配策略：
- 概念板块名称: 同花顺 (东财push2被阻止)
- 实时行情: 新浪 (东财push2被阻止)  
- 个股人气榜: 东财 (可用)
- 盘口异动: 东财 (可用)
- 资金流向: 东财 (可用)
"""

# 网络配置 - 必须在 akshare 之前导入
import network_config

import sys
import io
import akshare as ak
import pandas as pd
from typing import List, Dict, Optional
from sentence_transformers import SentenceTransformer
import numpy as np
import time

# GPU 加速配置
import torch
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# 全局缓存
_embedding_model = None
_concept_cache = None
_stock_cache = None
_hot_stock_cache = None


def get_embedding_model():
    """获取向量模型（单例模式）"""
    global _embedding_model
    if _embedding_model is None:
        print("   -> 加载语义匹配模型...")
        _embedding_model = SentenceTransformer('BAAI/bge-m3', device=DEVICE)
    return _embedding_model


def get_concept_list() -> pd.DataFrame:
    """获取所有概念板块列表（使用同花顺数据源）"""
    global _concept_cache
    if _concept_cache is None:
        print("   -> 获取概念板块列表...")
        try:
            _concept_cache = ak.stock_board_concept_name_ths()
            _concept_cache.columns = ['name', 'code']
            print(f"      -> 获取到 {len(_concept_cache)} 个概念板块 (同花顺)")
        except Exception as e:
            print(f"      -> 获取概念板块失败: {e}")
            _concept_cache = pd.DataFrame(columns=['name', 'code'])
    return _concept_cache


def get_hot_stocks() -> pd.DataFrame:
    """获取个股人气榜（东财接口，可用）"""
    global _hot_stock_cache
    if _hot_stock_cache is None:
        print("   -> 获取个股人气榜...")
        try:
            _hot_stock_cache = ak.stock_hot_rank_em()
            print(f"      -> 获取到 {len(_hot_stock_cache)} 只热门股票")
        except Exception as e:
            print(f"      -> 获取人气榜失败: {e}")
            _hot_stock_cache = pd.DataFrame()
    return _hot_stock_cache


def get_all_stocks() -> pd.DataFrame:
    """获取所有A股实时行情（优先人气榜，备选新浪）"""
    global _stock_cache
    if _stock_cache is None:
        print("   -> 获取A股实时行情...")
        try:
            # 优先使用人气榜（东方财富接口稳定）
            df_hot = get_hot_stocks()
            if not df_hot.empty:
                # 转换列名以匹配标准格式
                df_hot.columns = ['排名', '代码', '名称', '最新价', '涨跌额', '涨跌幅']
                _stock_cache = df_hot[['代码', '名称', '最新价', '涨跌幅']].copy()
                print(f"      -> 人气榜获取到 {len(_stock_cache)} 只股票")
            else:
                # 备选：新浪数据
                _stock_cache = ak.stock_zh_a_spot()
                print(f"      -> 新浪获取到 {len(_stock_cache)} 只股票")
        except Exception as e:
            print(f"      -> 获取行情失败: {e}")
            _stock_cache = pd.DataFrame()
    return _stock_cache


def get_stock_changes(event_type: str = "大笔买入") -> pd.DataFrame:
    """获取盘口异动（东财接口，可用）"""
    print(f"   -> 获取盘口异动: {event_type}...")
    try:
        df = ak.stock_changes_em(symbol=event_type)
        print(f"      -> 获取到 {len(df)} 条异动记录")
        return df
    except Exception as e:
        print(f"      -> 获取盘口异动失败: {e}")
        return pd.DataFrame()


def get_fund_flow_concept() -> pd.DataFrame:
    """获取概念板块资金流向（东财接口，可用）"""
    print("   -> 获取概念资金流向...")
    try:
        df = ak.stock_fund_flow_concept(symbol="即时")
        print(f"      -> 获取到 {len(df)} 个板块资金流向")
        return df
    except Exception as e:
        print(f"      -> 获取资金流向失败: {e}")
        return pd.DataFrame()


def find_matching_concepts(narrative_keywords: str, top_n: int = 3) -> List[Dict]:
    """
    根据叙事关键词，找到最匹配的概念板块
    """
    print(f"\n   正在为叙事 [{narrative_keywords}] 匹配概念板块...")
    
    df_concepts = get_concept_list()
    if df_concepts.empty:
        return []
    
    concept_names = df_concepts['name'].tolist()
    
    # 语义匹配
    model = get_embedding_model()
    query_embedding = model.encode([narrative_keywords], show_progress_bar=False)
    concept_embeddings = model.encode(concept_names, show_progress_bar=False, batch_size=64)
    
    similarities = np.dot(concept_embeddings, query_embedding.T).flatten()
    top_indices = np.argsort(similarities)[::-1][:top_n]
    
    results = []
    for idx in top_indices:
        concept_name = concept_names[idx]
        similarity = similarities[idx]
        concept_code = df_concepts.iloc[idx]['code']
        
        results.append({
            'concept_name': concept_name,
            'concept_code': concept_code,
            'similarity': float(similarity),
        })
        print(f"      -> 匹配: {concept_name} (相似度: {similarity:.3f})")
    
    return results


def get_top_stocks_by_narrative(narrative_keywords: str, top_n: int = 5) -> List[Dict]:
    """
    综合多个数据源，找到与叙事最相关的热门股票
    
    数据源融合：
    1. 人气榜股票（东财）
    2. 盘口异动股票（东财）
    3. 全市场股票语义匹配（新浪）
    """
    print(f"   -> 综合筛选 [{narrative_keywords}] 相关股票...")
    
    candidates = []
    
    # 数据源1: 人气榜
    df_hot = get_hot_stocks()
    if not df_hot.empty:
        for _, row in df_hot.head(30).iterrows():
            candidates.append({
                'code': str(row.get('股票代码', '')),
                'name': str(row.get('股票名称', '')),
                'source': 'hot_rank',
                'rank': int(row.get('当前排名', 0) or 0),
            })
    
    # 数据源2: 盘口异动-大笔买入
    df_changes = get_stock_changes("大笔买入")
    if not df_changes.empty:
        for _, row in df_changes.head(20).iterrows():
            candidates.append({
                'code': str(row.get('代码', '')),
                'name': str(row.get('名称', '')),
                'source': 'big_buy',
                'time': str(row.get('时间', '')),
            })
    
    if not candidates:
        print("      -> 未获取到候选股票")
        return []
    
    # 去重
    seen = set()
    unique_candidates = []
    for c in candidates:
        if c['code'] and c['code'] not in seen:
            seen.add(c['code'])
            unique_candidates.append(c)
    
    print(f"      -> 候选池: {len(unique_candidates)} 只股票")
    
    # 语义匹配
    if unique_candidates:
        model = get_embedding_model()
        query_embedding = model.encode([narrative_keywords], show_progress_bar=False)
        
        stock_names = [c['name'] for c in unique_candidates]
        stock_embeddings = model.encode(stock_names, show_progress_bar=False)
        
        similarities = np.dot(stock_embeddings, query_embedding.T).flatten()
        
        for i, c in enumerate(unique_candidates):
            c['similarity'] = float(similarities[i])
        
        # 按相似度排序
        unique_candidates = sorted(unique_candidates, key=lambda x: x['similarity'], reverse=True)
    
    # 获取实时行情补充
    df_spot = get_all_stocks()
    if not df_spot.empty:
        spot_dict = {str(row['代码']): row for _, row in df_spot.iterrows()}
        for c in unique_candidates:
            if c['code'] in spot_dict:
                row = spot_dict[c['code']]
                c['price'] = float(row.get('最新价', 0) or 0)
                c['change_pct'] = float(row.get('涨跌幅', 0) or 0)
                c['volume'] = float(row.get('成交量', 0) or 0)
                c['amount'] = float(row.get('成交额', 0) or 0)
    
    result = unique_candidates[:top_n]
    for s in result:
        chg = s.get('change_pct', 0)
        sim = s.get('similarity', 0)
        print(f"         {s['code']} {s['name']}: {chg:+.2f}% (相似度: {sim:.3f})")
    
    return result


def map_narrative_to_stocks(narrative_keywords: str, top_concepts: int = 2, top_stocks: int = 5) -> Dict:
    """
    将叙事关键词映射到具体股票（主入口函数）
    """
    print(f"\n{'='*50}")
    print(f"叙事标的映射: {narrative_keywords}")
    print(f"{'='*50}")
    
    # 1. 匹配概念板块
    matched_concepts = find_matching_concepts(narrative_keywords, top_n=top_concepts)
    
    # 2. 综合筛选相关股票
    stocks = get_top_stocks_by_narrative(narrative_keywords, top_n=top_stocks)
    
    # 3. 添加概念标签
    for stock in stocks:
        if matched_concepts:
            stock['concept'] = matched_concepts[0]['concept_name']
        stock['narrative'] = narrative_keywords
    
    print(f"\n   映射完成: {len(stocks)} 只候选股票")
    
    return {
        'narrative': narrative_keywords,
        'concepts': matched_concepts,
        'stocks': stocks,
    }


# ==================== 测试代码 ====================
if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    
    print("=" * 60)
    print("Module B: Mapper v2 测试")
    print("=" * 60)
    
    # 测试
    test_narratives = ["商业航天", "人工智能"]
    
    for narrative in test_narratives:
        result = map_narrative_to_stocks(narrative, top_concepts=2, top_stocks=5)
        print(f"\n概念: {[c['concept_name'] for c in result['concepts']]}")
        print(f"股票: {[(s['code'], s['name']) for s in result['stocks'][:3]]}")
        print()
