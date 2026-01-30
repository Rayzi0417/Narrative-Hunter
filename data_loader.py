"""
Module A v2.0: The Hunter (数据采集与发现模块)
升级版数据加载器 - 多源数据采集 + 源权重加权

功能：
1. 多数据源采集（财联社电报、东财快讯、同花顺、富途、CCTV新闻联播）
2. 源权重预处理（Source Weighting）
3. 数据融合与去重
4. 个股热度数据采集

Author: Narrative Hunter System
Version: 2.0
"""

import os
# 禁用代理，直连国内财经数据源
os.environ['NO_PROXY'] = '*'
os.environ['no_proxy'] = '*'
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(key, None)

import pandas as pd
import akshare as ak
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import hashlib
import re

# ==================== 配置区域 ====================

# 关键人物/关键词列表（全球关键节点）
GLOBAL_KEY_NODES = [
    '马斯克', 'Musk', 'OpenAI', '特朗普', 'Trump', 
    '巴菲特', 'Buffett', '黄仁勋', 'Jensen Huang',
    '习近平', '李强', '耶伦', 'Yellen', '鲍威尔', 'Powell',
    'DeepSeek', 'ChatGPT', 'GPT-5', 'Sora',
]

# 政策级来源标识
POLICY_SOURCES = ['CCTV', '新闻联播', '国务院', '央行', '证监会', '发改委']

# 权重标签
WEIGHT_TAGS = {
    'POLICY_S_LEVEL': ' [POLICY_S_LEVEL] ',     # S级政策信号
    'RUMOR_MARKET': ' [RUMOR_MARKET] ',         # 市场传闻/小作文
    'GLOBAL_KEY_NODE': ' [GLOBAL_KEY_NODE] ',   # 全球关键人物
    'HOT_STOCK': ' [HOT_STOCK] ',               # 热门个股
}


# ==================== 数据结构 ====================

@dataclass
class WeightedDoc:
    """带权重的文档"""
    timestamp: datetime
    source: str
    content: str
    weight_tag: str
    original_content: str  # 保留原始内容用于显示
    
    def get_weighted_content(self) -> str:
        """获取加权后的内容（用于向量化）"""
        return self.content + self.weight_tag


# ==================== 数据源采集函数 ====================

def fetch_cls_telegraph() -> pd.DataFrame:
    """
    获取财联社电报（包含小作文/传闻）
    财联社是 A 股最快的消息源之一
    """
    print("   -> 📰 获取财联社电报...")
    try:
        df = ak.stock_info_global_cls()
        if df is not None and len(df) > 0:
            print(f"      ✓ 财联社电报: {len(df)} 条")
            # 标准化列名
            df = df.rename(columns={
                '内容': 'content',
                '发布时间': 'timestamp',
                '发布日期': 'date',
            })
            df['source'] = 'CLS_Telegraph'
            return df
    except Exception as e:
        print(f"      ❌ 财联社电报获取失败: {e}")
    return pd.DataFrame()


def fetch_eastmoney_news() -> pd.DataFrame:
    """获取东方财富全球财经快讯"""
    print("   -> 📰 获取东方财富快讯...")
    try:
        df = ak.stock_info_global_em()
        if df is not None and len(df) > 0:
            print(f"      ✓ 东方财富快讯: {len(df)} 条")
            df = df.rename(columns={
                '内容': 'content',
                '发布时间': 'timestamp',
            })
            df['source'] = 'EastMoney'
            return df
    except Exception as e:
        print(f"      ❌ 东方财富快讯获取失败: {e}")
    return pd.DataFrame()


def fetch_ths_news() -> pd.DataFrame:
    """获取同花顺全球财经快讯"""
    print("   -> 📰 获取同花顺快讯...")
    try:
        df = ak.stock_info_global_ths()
        if df is not None and len(df) > 0:
            print(f"      ✓ 同花顺快讯: {len(df)} 条")
            df = df.rename(columns={
                '内容': 'content',
                '发布时间': 'timestamp',
            })
            df['source'] = 'THS'
            return df
    except Exception as e:
        print(f"      ❌ 同花顺快讯获取失败: {e}")
    return pd.DataFrame()


def fetch_futu_news() -> pd.DataFrame:
    """获取富途牛牛快讯"""
    print("   -> 📰 获取富途牛牛快讯...")
    try:
        df = ak.stock_info_global_futu()
        if df is not None and len(df) > 0:
            print(f"      ✓ 富途牛牛快讯: {len(df)} 条")
            df = df.rename(columns={
                '内容': 'content',
                '标题': 'title',
            })
            # 如果没有 content 列，使用 title
            if 'content' not in df.columns and 'title' in df.columns:
                df['content'] = df['title']
            df['source'] = 'Futu'
            return df
    except Exception as e:
        print(f"      ❌ 富途牛牛快讯获取失败: {e}")
    return pd.DataFrame()


def fetch_cctv_news() -> pd.DataFrame:
    """
    获取 CCTV 新闻联播文字版（S级宏大叙事）
    这是捕捉顶层政策信号的关键数据源
    """
    print("   -> 📺 获取 CCTV 新闻联播...")
    try:
        # 获取最近几天的新闻联播
        today = datetime.now().strftime('%Y%m%d')
        df = ak.news_cctv(date=today)
        if df is not None and len(df) > 0:
            print(f"      ✓ CCTV 新闻联播: {len(df)} 条")
            df = df.rename(columns={
                '内容': 'content',
                'date': 'timestamp',
            })
            df['source'] = 'CCTV'
            return df
    except Exception as e:
        print(f"      ❌ CCTV 新闻联播获取失败: {e}")
    return pd.DataFrame()


def fetch_hot_stock_rank() -> pd.DataFrame:
    """
    获取东财个股人气榜（反映散户热度）
    这是捕捉市场情绪的重要指标
    """
    print("   -> 🔥 获取个股人气榜...")
    try:
        df = ak.stock_hot_rank_em()
        if df is not None and len(df) > 0:
            print(f"      ✓ 个股人气榜: {len(df)} 条")
            # 将热门股票转换为文本格式
            hot_stocks = []
            for _, row in df.head(50).iterrows():  # 取前50热门股
                code = row.get('代码', row.get('股票代码', ''))
                name = row.get('股票名称', row.get('名称', ''))
                rank = row.get('当前排名', row.get('排名', 0))
                if name:
                    hot_stocks.append({
                        'content': f"个股人气榜：{name}({code}) 当前排名第{rank}名，市场关注度极高",
                        'source': 'HotRank',
                        'stock_code': code,
                        'stock_name': name,
                        'rank': rank,
                    })
            return pd.DataFrame(hot_stocks)
    except Exception as e:
        print(f"      ❌ 个股人气榜获取失败: {e}")
    return pd.DataFrame()


# ==================== 源权重处理 ====================

def apply_source_weighting(content: str, source: str) -> Tuple[str, str]:
    """
    应用源权重逻辑
    
    Args:
        content: 原始内容
        source: 数据来源
    
    Returns:
        (加权后内容, 权重标签)
    """
    weight_tags = []
    weighted_content = content
    
    # 规则1: CCTV/政策级来源 → S级政策信号
    is_policy = False
    for policy_source in POLICY_SOURCES:
        if policy_source in source or policy_source in content:
            is_policy = True
            break
    
    if is_policy:
        weight_tags.append(WEIGHT_TAGS['POLICY_S_LEVEL'] * 5)
    
    # 规则2: 财联社电报 → 市场传闻
    if source == 'CLS_Telegraph':
        weight_tags.append(WEIGHT_TAGS['RUMOR_MARKET'] * 2)
    
    # 规则3: 包含全球关键人物 → 全球关键节点
    for key_node in GLOBAL_KEY_NODES:
        if key_node.lower() in content.lower():
            weight_tags.append(WEIGHT_TAGS['GLOBAL_KEY_NODE'] * 3)
            break  # 只添加一次
    
    # 规则4: 热门股票 → 热股标签
    if source == 'HotRank':
        weight_tags.append(WEIGHT_TAGS['HOT_STOCK'] * 2)
    
    # 合并权重标签
    combined_tags = ''.join(weight_tags)
    
    return weighted_content, combined_tags


def create_weighted_docs(df: pd.DataFrame) -> List[WeightedDoc]:
    """将 DataFrame 转换为带权重的文档列表"""
    docs = []
    
    for _, row in df.iterrows():
        content = str(row.get('content', ''))
        source = str(row.get('source', 'Unknown'))
        timestamp = row.get('timestamp', datetime.now())
        
        # 跳过空内容
        if not content or len(content) < 5:
            continue
        
        # 应用权重
        weighted_content, weight_tag = apply_source_weighting(content, source)
        
        doc = WeightedDoc(
            timestamp=timestamp,
            source=source,
            content=weighted_content,
            weight_tag=weight_tag,
            original_content=content,
        )
        docs.append(doc)
    
    return docs


# ==================== 数据融合与去重 ====================

def content_hash(text: str) -> str:
    """计算内容的哈希值用于去重"""
    # 移除空格和标点，只保留核心内容
    clean_text = re.sub(r'[\s\W]+', '', text.lower())
    return hashlib.md5(clean_text[:100].encode()).hexdigest()


def deduplicate_by_similarity(docs: List[WeightedDoc], threshold: float = 0.8) -> List[WeightedDoc]:
    """
    基于内容相似度去重
    使用简单的哈希去重 + 前缀匹配
    """
    seen_hashes = set()
    seen_prefixes = set()
    unique_docs = []
    
    for doc in docs:
        # 计算哈希
        doc_hash = content_hash(doc.original_content)
        
        # 检查哈希去重
        if doc_hash in seen_hashes:
            continue
        
        # 检查前缀去重（前30个字符相同视为重复）
        prefix = doc.original_content[:30] if len(doc.original_content) > 30 else doc.original_content
        prefix_clean = re.sub(r'[\s\W]+', '', prefix.lower())
        
        if prefix_clean in seen_prefixes:
            continue
        
        seen_hashes.add(doc_hash)
        seen_prefixes.add(prefix_clean)
        unique_docs.append(doc)
    
    return unique_docs


def merge_all_sources() -> Tuple[pd.DataFrame, List[WeightedDoc]]:
    """
    合并所有数据源
    
    Returns:
        (合并后的DataFrame, 带权重的文档列表)
    """
    print("\n📡 开始多源数据采集 (Module A v2.0)...")
    print("="*50)
    
    all_dfs = []
    
    # 1. 采集各数据源
    dfs_fetchers = [
        fetch_cls_telegraph,      # 财联社电报
        fetch_eastmoney_news,     # 东方财富
        fetch_ths_news,           # 同花顺
        fetch_futu_news,          # 富途牛牛
        fetch_cctv_news,          # CCTV 新闻联播
        fetch_hot_stock_rank,     # 个股人气榜
    ]
    
    for fetcher in dfs_fetchers:
        try:
            df = fetcher()
            if df is not None and len(df) > 0:
                all_dfs.append(df)
        except Exception as e:
            print(f"      ⚠️ 数据源获取异常: {e}")
    
    if not all_dfs:
        print("❌ 未获取到任何数据")
        return pd.DataFrame(), []
    
    # 2. 合并数据
    print("\n   -> 🔄 合并数据源...")
    merged_df = pd.concat(all_dfs, ignore_index=True)
    print(f"      合并后总计: {len(merged_df)} 条")
    
    # 3. 标准化 DataFrame
    if 'content' not in merged_df.columns:
        print("      ⚠️ 缺少 content 列")
        return pd.DataFrame(), []
    
    # 确保必要列存在
    if 'timestamp' not in merged_df.columns:
        merged_df['timestamp'] = datetime.now()
    if 'source' not in merged_df.columns:
        merged_df['source'] = 'Unknown'
    
    # 4. 创建带权重的文档
    print("   -> ⚖️ 应用源权重...")
    weighted_docs = create_weighted_docs(merged_df)
    print(f"      加权文档: {len(weighted_docs)} 条")
    
    # 5. 去重
    print("   -> 🔍 基于内容相似度去重...")
    unique_docs = deduplicate_by_similarity(weighted_docs)
    print(f"      去重后: {len(unique_docs)} 条")
    
    # 6. 统计权重分布
    policy_count = sum(1 for d in unique_docs if 'POLICY_S_LEVEL' in d.weight_tag)
    rumor_count = sum(1 for d in unique_docs if 'RUMOR_MARKET' in d.weight_tag)
    global_count = sum(1 for d in unique_docs if 'GLOBAL_KEY_NODE' in d.weight_tag)
    hot_count = sum(1 for d in unique_docs if 'HOT_STOCK' in d.weight_tag)
    
    print(f"\n   📊 权重分布:")
    print(f"      - S级政策信号: {policy_count} 条")
    print(f"      - 市场传闻: {rumor_count} 条")
    print(f"      - 全球关键人物: {global_count} 条")
    print(f"      - 热门个股: {hot_count} 条")
    
    # 7. 创建最终 DataFrame
    final_data = []
    for doc in unique_docs:
        final_data.append({
            'timestamp': doc.timestamp,
            'source': doc.source,
            'content': doc.original_content,
            'weight_tag': doc.weight_tag,
            'weighted_content': doc.get_weighted_content(),
        })
    
    final_df = pd.DataFrame(final_data)
    
    print("="*50)
    print(f"✅ 数据采集完成！有效新闻: {len(unique_docs)} 条")
    
    return final_df, unique_docs


def get_weighted_contents(docs: List[WeightedDoc]) -> List[str]:
    """获取加权后的内容列表（用于向量化）"""
    return [doc.get_weighted_content() for doc in docs]


def get_original_contents(docs: List[WeightedDoc]) -> List[str]:
    """获取原始内容列表（用于显示）"""
    return [doc.original_content for doc in docs]


# ==================== 兼容性接口 ====================

def fetch_real_news() -> Tuple[List[str], List[str]]:
    """
    兼容旧版接口
    返回: (加权内容列表, 原始内容列表)
    """
    df, docs = merge_all_sources()
    
    if not docs:
        return [], []
    
    weighted_contents = get_weighted_contents(docs)
    original_contents = get_original_contents(docs)
    
    return weighted_contents, original_contents


# ==================== 测试代码 ====================

if __name__ == "__main__":
    # 测试数据采集
    df, docs = merge_all_sources()
    
    if docs:
        print("\n" + "="*60)
        print("📋 示例数据（前10条）:")
        print("="*60)
        
        for i, doc in enumerate(docs[:10], 1):
            print(f"\n[{i}] 来源: {doc.source}")
            print(f"    内容: {doc.original_content[:80]}...")
            if doc.weight_tag:
                print(f"    权重: {doc.weight_tag[:50]}...")
