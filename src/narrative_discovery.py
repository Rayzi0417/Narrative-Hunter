# -*- coding: utf-8 -*-
"""
叙事发现模块
============
从多数据源发现当前市场的活跃叙事（主题、概念、故事）

数据来源:
1. 概念板块涨幅榜 - 已经有热度的叙事
2. 新闻热词 - 正在形成的叙事
3. 搜索热度 - 潜伏期叙事

流程:
1. 获取概念板块数据 -> 识别热门板块
2. 获取财经新闻 -> 提取关键词/主题
3. 合并去重 -> 输出叙事列表
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 网络配置（国内站点直连）
import network_config

# UTF-8 输出
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from collections import Counter
import re
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class NarrativeDiscovery:
    """叙事发现器（LLM增强版）"""
    
    def __init__(self, use_llm: bool = True):
        """
        Args:
            use_llm: 是否启用LLM辅助（默认开启，不可用时自动降级）
        """
        self.use_llm = use_llm
        self._llm = None
        
        # 概念板块关键词映射（扩展）
        self.narrative_keywords = {
            '商业航天': ['航天', '卫星', '火箭', '星链', '太空'],
            'AI算力': ['算力', 'AI', '人工智能', 'GPU', '芯片', '大模型', 'DeepSeek'],
            '低空经济': ['低空', 'eVTOL', '无人机', '飞行汽车', '空管'],
            '固态电池': ['固态电池', '电解质', '锂电', '新能源'],
            '人形机器人': ['机器人', '人形', '具身智能', '灵巧手'],
            '数据要素': ['数据', '数据资产', '数据交易', '数据确权'],
            '国产替代': ['国产', '自主可控', '信创', '替代'],
            '新能源车': ['新能源', '电动车', '充电桩', '智能驾驶'],
            '医药创新': ['创新药', '生物医药', 'CXO', '基因'],
            '消费复苏': ['消费', '零售', '餐饮', '旅游'],
        }
    
    # ==================== 概念板块发现 ====================
    
    def discover_from_concept_boards(self, top_n: int = 20) -> List[Dict]:
        """
        从概念板块涨幅榜发现叙事
        
        优先使用同花顺概念板块（更稳定），东财作为备选
        """
        logger.info("从概念板块涨幅榜发现叙事...")
        
        # 方案1: 同花顺概念板块
        try:
            logger.info("  尝试同花顺概念板块...")
            df = ak.stock_board_concept_name_ths()
            
            if df is not None and not df.empty:
                narratives = []
                # 同花顺返回的列名可能不同
                name_col = '概念名称' if '概念名称' in df.columns else '名称'
                change_col = '涨跌幅' if '涨跌幅' in df.columns else '涨幅'
                
                # 按涨幅排序
                if change_col in df.columns:
                    df[change_col] = pd.to_numeric(df[change_col], errors='coerce')
                    df = df.sort_values(change_col, ascending=False)
                
                for i, row in df.head(top_n).iterrows():
                    name = str(row.get(name_col, ''))
                    change_pct = float(row.get(change_col, 0)) if pd.notna(row.get(change_col)) else 0
                    
                    if name and self._is_valid_narrative(name):
                        narratives.append({
                            'name': name,
                            'source': '同花顺概念',
                            'change_pct': change_pct,
                            'rank': len(narratives) + 1,
                            'heat_level': 'high' if change_pct > 3 else ('medium' if change_pct > 1 else 'low')
                        })
                
                if narratives:
                    logger.info(f"  [OK] 同花顺: 发现 {len(narratives)} 个概念板块叙事")
                    return narratives
        except Exception as e:
            logger.warning(f"  同花顺概念板块失败: {e}")
        
        # 方案2: 东财概念板块
        try:
            logger.info("  尝试东财概念板块...")
            df = ak.stock_board_concept_name_em()
            
            if df is not None and not df.empty:
                if '涨跌幅' in df.columns:
                    df = df.sort_values('涨跌幅', ascending=False)
                
                narratives = []
                for i, row in df.head(top_n).iterrows():
                    name = row.get('板块名称', '')
                    change_pct = float(row.get('涨跌幅', 0))
                    
                    if self._is_valid_narrative(name):
                        narratives.append({
                            'name': name,
                            'source': '东财概念',
                            'change_pct': change_pct,
                            'rank': len(narratives) + 1,
                            'heat_level': 'high' if change_pct > 3 else ('medium' if change_pct > 1 else 'low')
                        })
                
                if narratives:
                    logger.info(f"  [OK] 东财: 发现 {len(narratives)} 个概念板块叙事")
                    return narratives
        except Exception as e:
            logger.warning(f"  东财概念板块失败: {e}")
        
        # 方案3: 从涨停股推断
        logger.warning("  概念板块都失败，使用涨停股推断...")
        return self._discover_from_limit_up_stocks(top_n)
    
    def _discover_from_hot_stocks_backup(self, top_n: int = 15) -> List[Dict]:
        """
        备用方案：从东财人气榜反推叙事
        """
        logger.info("使用备用方案：从东财人气榜发现叙事...")
        
        try:
            df = ak.stock_hot_rank_em()
            if df is None or df.empty:
                return self._get_predefined_narratives()
            
            # 预定义的叙事关键词映射
            narratives_found = {}
            
            for i, row in df.head(50).iterrows():
                name = str(row.get('股票名称', ''))
                change_pct = float(row.get('涨跌幅', 0)) if '涨跌幅' in df.columns else 0
                
                # 尝试匹配预定义叙事
                for narrative, keywords in self.narrative_keywords.items():
                    for kw in keywords:
                        if kw in name:
                            if narrative not in narratives_found:
                                narratives_found[narrative] = {
                                    'name': narrative,
                                    'source': '人气榜推断',
                                    'change_pct': change_pct,
                                    'heat_score': 3,
                                    'heat_level': 'high' if change_pct > 3 else 'medium'
                                }
                            break
            
            result = list(narratives_found.values())[:top_n]
            
            # 如果匹配太少，补充预定义叙事
            if len(result) < 5:
                result.extend(self._get_predefined_narratives()[:5-len(result)])
            
            logger.info(f"备用方案发现 {len(result)} 个叙事")
            return result
            
        except Exception as e:
            logger.error(f"备用方案也失败: {e}")
            return self._get_predefined_narratives()
    
    def _discover_from_limit_up_stocks(self, top_n: int = 15) -> List[Dict]:
        """
        从涨停股推断叙事
        
        通过分析涨停股的名称和所属行业来推断当前热门叙事
        """
        logger.info("从涨停股推断叙事...")
        
        try:
            from datetime import datetime
            today = datetime.now().strftime('%Y%m%d')
            df = ak.stock_zt_pool_em(date=today)
            
            if df is None or df.empty:
                return self._get_predefined_narratives()
            
            logger.info(f"  获取到 {len(df)} 只涨停股")
            
            # 统计涨停股关键词
            keyword_counts = {}
            
            for i, row in df.iterrows():
                name = str(row.get('名称', ''))
                
                # 尝试匹配预定义叙事
                for narrative, keywords in self.narrative_keywords.items():
                    for kw in keywords:
                        if kw in name:
                            if narrative not in keyword_counts:
                                keyword_counts[narrative] = {'count': 0, 'stocks': []}
                            keyword_counts[narrative]['count'] += 1
                            keyword_counts[narrative]['stocks'].append(name)
                            break
                
                # 特殊行业识别
                if '黄金' in name or '金' in name:
                    if '黄金' not in keyword_counts:
                        keyword_counts['黄金'] = {'count': 0, 'stocks': []}
                    keyword_counts['黄金']['count'] += 1
                    keyword_counts['黄金']['stocks'].append(name)
                elif '石油' in name or '油服' in name or '能源' in name:
                    if '石油能源' not in keyword_counts:
                        keyword_counts['石油能源'] = {'count': 0, 'stocks': []}
                    keyword_counts['石油能源']['count'] += 1
                    keyword_counts['石油能源']['stocks'].append(name)
            
            # 按涨停股数量排序
            sorted_narratives = sorted(keyword_counts.items(), key=lambda x: x[1]['count'], reverse=True)
            
            narratives = []
            for name, data in sorted_narratives[:top_n]:
                if data['count'] >= 2:  # 至少2只涨停
                    narratives.append({
                        'name': name,
                        'source': '涨停推断',
                        'change_pct': 5.0,  # 涨停默认10%，取中间值
                        'limit_up_count': data['count'],
                        'stocks': data['stocks'][:5],
                        'heat_level': 'high',
                        'heat_score': data['count']
                    })
            
            if narratives:
                logger.info(f"  从涨停股推断出 {len(narratives)} 个叙事")
                return narratives
            
            return self._get_predefined_narratives()
            
        except Exception as e:
            logger.error(f"  涨停股推断失败: {e}")
            return self._get_predefined_narratives()
    
    def _get_predefined_narratives(self) -> List[Dict]:
        """
        返回预定义的热门叙事（当所有API都失败时）
        """
        logger.info("使用预定义叙事列表...")
        return [
            {'name': 'AI算力', 'source': '预定义', 'change_pct': 2.5, 'heat_score': 3, 'heat_level': 'high'},
            {'name': '商业航天', 'source': '预定义', 'change_pct': 2.0, 'heat_score': 3, 'heat_level': 'high'},
            {'name': '低空经济', 'source': '预定义', 'change_pct': 1.8, 'heat_score': 3, 'heat_level': 'medium'},
            {'name': '人形机器人', 'source': '预定义', 'change_pct': 1.5, 'heat_score': 3, 'heat_level': 'medium'},
            {'name': '固态电池', 'source': '预定义', 'change_pct': 1.2, 'heat_score': 3, 'heat_level': 'medium'},
        ]
    
    @property
    def llm(self):
        """懒加载LLM接口"""
        if self._llm is None and self.use_llm:
            try:
                from src.llm_interface import get_llm
                self._llm = get_llm()
                if not self._llm.is_available():
                    logger.info("LLM不可用，叙事发现将使用纯规则模式")
                    self._llm = None
            except Exception as e:
                logger.warning(f"LLM加载失败: {e}")
                self._llm = None
        return self._llm
    
    def _is_valid_narrative(self, name: str) -> bool:
        """判断是否是有效的叙事（过滤掉地域、ST等）"""
        invalid_patterns = [
            '地区', '省份', 'ST', '退市', '摘帽', '解禁',
            '回购', '分红', '股东', '重组', '定增'
        ]
        for pattern in invalid_patterns:
            if pattern in name:
                return False
        return True
    
    # ==================== 新闻发现 ====================
    
    def discover_from_news(self, top_n: int = 10) -> List[Dict]:
        """
        从财经新闻发现叙事
        
        优先使用LLM分析新闻提取叙事（更智能），
        LLM不可用时降级为关键词匹配模式。
        """
        logger.info("从财经新闻发现叙事...")
        
        try:
            # 获取财经新闻
            titles = []
            df = None
            
            try:
                df = ak.stock_news_em(symbol="财经导读")
            except:
                pass
            
            if df is None or df.empty:
                try:
                    df = ak.news_cctv()
                except:
                    pass
            
            if df is not None and not df.empty:
                for col in ['新闻标题', '标题', 'title']:
                    if col in df.columns:
                        titles = df[col].tolist()[:50]
                        break
            
            if not titles:
                logger.warning("获取新闻数据失败")
                return []
            
            logger.info(f"  获取到 {len(titles)} 条新闻")
            
            # ===== 方案1: LLM智能分析（优先）=====
            if self.llm is not None:
                try:
                    logger.info("  使用LLM分析新闻...")
                    digest = self.llm.news_digest(titles[:20])
                    
                    narratives = []
                    for n in digest.get('narratives', []):
                        name = n.get('name', '')
                        if name and self._is_valid_narrative(name):
                            importance = n.get('importance', '中')
                            heat_map = {'高': 'high', '中': 'medium', '低': 'low'}
                            narratives.append({
                                'name': name,
                                'source': 'LLM新闻分析',
                                'sentiment': n.get('sentiment', '中性'),
                                'importance': importance,
                                'heat_level': heat_map.get(importance, 'medium'),
                                'mention_count': len(n.get('related_news', [])),
                            })
                    
                    # 同时提取关键事件
                    key_events = digest.get('key_events', [])
                    if key_events:
                        logger.info(f"  LLM发现关键事件:")
                        for evt in key_events[:3]:
                            logger.info(f"    • {evt.get('event', '')} → {evt.get('sectors', [])}")
                    
                    if narratives:
                        logger.info(f"  [OK] LLM从新闻发现 {len(narratives)} 个叙事")
                        return narratives[:top_n]
                except Exception as e:
                    logger.warning(f"  LLM分析失败，降级为关键词模式: {e}")
            
            # ===== 方案2: 关键词匹配模式（降级）=====
            keyword_counts = Counter()
            for title in titles:
                for narrative, keywords in self.narrative_keywords.items():
                    for kw in keywords:
                        if kw in str(title):
                            keyword_counts[narrative] += 1
                            break
            
            narratives = []
            for narrative, count in keyword_counts.most_common(top_n):
                if count >= 2:
                    narratives.append({
                        'name': narrative,
                        'source': '新闻热词',
                        'mention_count': count,
                        'heat_level': 'high' if count >= 5 else ('medium' if count >= 3 else 'low')
                    })
            
            logger.info(f"发现 {len(narratives)} 个新闻热词叙事")
            return narratives
            
        except Exception as e:
            logger.error(f"获取新闻失败: {e}")
            return []
    
    # ==================== 热门股票反推叙事 ====================
    
    def discover_from_hot_stocks(self, top_n: int = 10) -> List[Dict]:
        """
        从热门股票反推叙事
        
        通过人气榜股票所属的概念板块来发现叙事
        """
        logger.info("从热门股票反推叙事...")
        
        try:
            # 获取人气榜
            df = ak.stock_hot_rank_em()
            
            if df is None or df.empty:
                return []
            
            # 获取前N只热门股票的概念
            hot_concepts = Counter()
            
            for i, row in df.head(20).iterrows():
                code = str(row.get('代码', ''))
                name = row.get('名称', '')
                
                try:
                    # 获取个股所属概念
                    concepts = ak.stock_board_concept_cons_em(symbol=name)
                    if concepts is not None and not concepts.empty:
                        for _, c_row in concepts.iterrows():
                            concept_name = c_row.get('板块名称', '')
                            if self._is_valid_narrative(concept_name):
                                hot_concepts[concept_name] += 1
                except:
                    continue
            
            # 转换为叙事列表
            narratives = []
            for concept, count in hot_concepts.most_common(top_n):
                narratives.append({
                    'name': concept,
                    'source': '热门股票',
                    'hot_stock_count': count,
                    'heat_level': 'high' if count >= 5 else ('medium' if count >= 3 else 'low')
                })
            
            logger.info(f"发现 {len(narratives)} 个热门股票叙事")
            return narratives
            
        except Exception as e:
            logger.error(f"获取热门股票失败: {e}")
            return []
    
    # ==================== 综合发现 ====================
    
    def discover_all_narratives(self, max_narratives: int = 15) -> List[Dict]:
        """
        综合多数据源发现叙事
        
        返回去重合并后的叙事列表，按热度排序
        """
        logger.info("=" * 50)
        logger.info("开始综合叙事发现...")
        logger.info("=" * 50)
        
        all_narratives = {}
        
        # 1. 概念板块（权重最高）
        concept_narratives = self.discover_from_concept_boards(top_n=15)
        for n in concept_narratives:
            name = n['name']
            if name not in all_narratives:
                all_narratives[name] = {
                    'name': name,
                    'sources': [],
                    'heat_score': 0,
                    'change_pct': 0
                }
            all_narratives[name]['sources'].append('概念板块')
            all_narratives[name]['heat_score'] += 3  # 概念板块权重3
            all_narratives[name]['change_pct'] = n.get('change_pct', 0)
        
        # 2. 新闻热词（权重中等）
        news_narratives = self.discover_from_news(top_n=10)
        for n in news_narratives:
            name = n['name']
            if name not in all_narratives:
                all_narratives[name] = {
                    'name': name,
                    'sources': [],
                    'heat_score': 0,
                    'change_pct': 0
                }
            all_narratives[name]['sources'].append('新闻热词')
            all_narratives[name]['heat_score'] += 2  # 新闻权重2
            all_narratives[name]['mention_count'] = n.get('mention_count', 0)
        
        # 3. 热门股票（权重中等）- 这个比较慢，可选
        # hot_narratives = self.discover_from_hot_stocks(top_n=10)
        # for n in hot_narratives:
        #     name = n['name']
        #     if name not in all_narratives:
        #         all_narratives[name] = {...}
        #     all_narratives[name]['sources'].append('热门股票')
        #     all_narratives[name]['heat_score'] += 2
        
        # 按热度排序
        sorted_narratives = sorted(
            all_narratives.values(),
            key=lambda x: (x['heat_score'], x['change_pct']),
            reverse=True
        )
        
        # 返回前N个
        result = sorted_narratives[:max_narratives]
        
        logger.info("=" * 50)
        logger.info(f"综合发现 {len(result)} 个叙事:")
        for i, n in enumerate(result[:10], 1):
            logger.info(f"  {i}. {n['name']} (来源: {', '.join(n['sources'])}, 热度: {n['heat_score']})")
        logger.info("=" * 50)
        
        return result
    
    # ==================== 获取叙事相关股票 ====================
    
    def get_narrative_stocks(self, narrative_name: str, max_stocks: int = 10) -> List[Dict]:
        """
        获取叙事相关的股票标的
        
        优先从概念板块成分股获取，失败时用LLM推理
        """
        logger.info(f"获取叙事 [{narrative_name}] 的相关股票...")
        
        # 方案1: 概念板块成分股（精确数据）
        try:
            df = ak.stock_board_concept_cons_em(symbol=narrative_name)
            
            if df is not None and not df.empty:
                if '涨跌幅' in df.columns:
                    df = df.sort_values('涨跌幅', ascending=False)
                
                stocks = []
                for i, row in df.head(max_stocks).iterrows():
                    stocks.append({
                        'code': str(row.get('代码', '')),
                        'name': row.get('名称', ''),
                        'price': float(row.get('最新价', 0)) if pd.notna(row.get('最新价')) else 0,
                        'change_pct': float(row.get('涨跌幅', 0)) if pd.notna(row.get('涨跌幅')) else 0,
                        'narrative': narrative_name
                    })
                
                logger.info(f"找到 {len(stocks)} 只相关股票（板块成分股）")
                return stocks
            
        except Exception as e:
            logger.warning(f"获取成分股失败: {e}")
        
        # 方案2: LLM推理标的（降级方案）
        if self.llm is not None:
            try:
                logger.info(f"  使用LLM推理 [{narrative_name}] 相关标的...")
                mapping = self.llm.narrative_to_stocks(narrative_name)
                
                if mapping.top_picks:
                    stocks = []
                    for pick in mapping.top_picks[:max_stocks]:
                        stocks.append({
                            'code': '',  # LLM不一定给代码
                            'name': pick,
                            'price': 0,
                            'change_pct': 0,
                            'narrative': narrative_name,
                            'source': 'LLM推理',
                            'supply_chain': mapping.supply_chain,
                            'logic': mapping.logic
                        })
                    logger.info(f"  LLM推理出 {len(stocks)} 只标的: {mapping.top_picks}")
                    return stocks
            except Exception as e:
                logger.warning(f"  LLM推理失败: {e}")
        
        logger.warning(f"未找到 {narrative_name} 的相关股票")
        return []


def test_discovery():
    """测试叙事发现"""
    discovery = NarrativeDiscovery()
    
    print("\n" + "=" * 60)
    print("测试叙事发现模块")
    print("=" * 60)
    
    # 综合发现
    narratives = discovery.discover_all_narratives(max_narratives=10)
    
    print("\n发现的叙事:")
    for i, n in enumerate(narratives, 1):
        print(f"{i}. {n['name']}")
        print(f"   来源: {', '.join(n['sources'])}")
        print(f"   热度评分: {n['heat_score']}")
        if n.get('change_pct'):
            print(f"   板块涨幅: {n['change_pct']:.2f}%")
    
    # 获取第一个叙事的相关股票
    if narratives:
        print(f"\n获取 [{narratives[0]['name']}] 的相关股票:")
        stocks = discovery.get_narrative_stocks(narratives[0]['name'], max_stocks=5)
        for s in stocks:
            print(f"  {s['code']} {s['name']} 涨幅: {s['change_pct']:.2f}%")


if __name__ == "__main__":
    test_discovery()
