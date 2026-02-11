# -*- coding: utf-8 -*-
"""
叙事引爆点监控模块 v2.0
========================
实时扫描快讯流 + 关键词突变检测 + 引爆点预警

数据来源 (v2.0):
- HotNewsAggregator: 14平台热点聚合 (~300条)
- akshare: 东方财富/CCTV等财经快讯
- 社交媒体: Telegram/RSS

关键词覆盖 (v2.0):
- 自动从 NARRATIVE_KNOWLEDGE (60叙事) 加载关键词
- 不再使用硬编码的13个叙事

引爆点判定条件（任一满足即触发）:
- 突变检测: 某叙事关键词频次环比增长 > 200%
- 龙头确认: 某叙事出现首板涨停 + 关键词热度上升
- 政策催化: LLM识别到重大政策利好 + 情绪分>80
- 跨平台共振: 同一叙事在3+平台同时出现
"""

import sys
import os
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import Counter, defaultdict
from dataclasses import dataclass, field, asdict

# 路径处理
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import akshare as ak
import pandas as pd

from data_cache import get_cache

logger = logging.getLogger(__name__)

# 从 NARRATIVE_KNOWLEDGE 加载60叙事关键词
try:
    from narrative_data_engine import NARRATIVE_KNOWLEDGE
    HAS_NK = True
except ImportError:
    HAS_NK = False
    NARRATIVE_KNOWLEDGE = {}

# 热点聚合器
try:
    from hot_news_aggregator import HotNewsAggregator
    HAS_HOT_NEWS = True
except ImportError:
    HAS_HOT_NEWS = False

# 可选: 社交媒体数据
try:
    from social_media_fetcher import SocialDataFetcher
    HAS_SOCIAL_MEDIA = True
except ImportError:
    HAS_SOCIAL_MEDIA = False


# ==================== 数据类 ====================

@dataclass
class IgnitionSignal:
    """引爆点信号"""
    narrative: str = ""              # 叙事名称
    trigger_type: str = ""           # 触发类型: keyword_spike/policy/leader_confirm/smart_money
    trigger_detail: str = ""         # 触发详情
    severity: str = "info"           # 严重性: info/warning/critical
    score: float = 0.0               # 引爆点评分 0-100
    related_stocks: List[str] = field(default_factory=list)
    related_news: List[str] = field(default_factory=list)
    timestamp: str = ""
    llm_analysis: Dict = field(default_factory=dict)  # LLM分析结果
    
    def to_alert_text(self) -> str:
        """生成预警文本"""
        severity_emoji = {'info': 'ℹ️', 'warning': '⚠️', 'critical': '🔥'}
        emoji = severity_emoji.get(self.severity, 'ℹ️')
        
        text = f"{emoji} [{self.severity.upper()}] 叙事引爆点预警\n"
        text += f"叙事: {self.narrative}\n"
        text += f"触发: {self.trigger_type} - {self.trigger_detail}\n"
        text += f"评分: {self.score:.0f}/100\n"
        if self.related_stocks:
            text += f"标的: {', '.join(self.related_stocks[:5])}\n"
        if self.related_news:
            text += f"关联新闻: {self.related_news[0]}\n"
        return text


@dataclass
class KeywordBaseline:
    """关键词基线（用于突变检测）"""
    keyword: str = ""
    avg_count_7d: float = 0.0        # 过去7天日均出现次数
    avg_count_1d: float = 0.0        # 昨日出现次数
    current_count: int = 0           # 今日出现次数
    spike_ratio: float = 0.0         # 突变倍数
    is_spike: bool = False


# ==================== 引爆点监控器 ====================

class IgnitionMonitor:
    """
    叙事引爆点监控器
    
    工作流程:
    1. fetch_news_flow() - 拉取最新快讯
    2. extract_keywords() - 提取关键词
    3. detect_keyword_spikes() - 检测关键词突变
    4. check_market_confirmation() - 检查市场确认信号
    5. llm_deep_analysis() - LLM深度分析事件影响
    6. generate_signals() - 生成引爆点信号
    """
    
    def __init__(self, use_llm: bool = True, use_social_media: bool = True):
        self.cache = get_cache()
        self.use_llm = use_llm
        self._llm = None
        self.trade_date = datetime.now().strftime('%Y%m%d')
        
        # 社交媒体数据源
        self._social_fetcher = None
        self.use_social_media = use_social_media and HAS_SOCIAL_MEDIA
        
        # 热点聚合器
        self._hot_agg = None
        
        # 从 NARRATIVE_KNOWLEDGE 自动构建关键词字典 (60叙事)
        self.narrative_keywords = self._build_keywords_from_knowledge()
        
        # 突变阈值
        self.SPIKE_THRESHOLD = 2.0     # 环比增长 > 200% 视为突变
        self.CRITICAL_SCORE = 80       # 评分 > 80 为 critical
        self.WARNING_SCORE = 50        # 评分 > 50 为 warning
    
    def _build_keywords_from_knowledge(self) -> Dict[str, List[str]]:
        """从 NARRATIVE_KNOWLEDGE 自动构建关键词字典"""
        if HAS_NK and NARRATIVE_KNOWLEDGE:
            kw_dict = {}
            for name, info in NARRATIVE_KNOWLEDGE.items():
                keywords = list(info.get('keywords', []))
                # 叙事名称本身也作为关键词
                if name not in keywords:
                    keywords.append(name)
                kw_dict[name] = keywords
            logger.info(f"从NARRATIVE_KNOWLEDGE加载 {len(kw_dict)} 个叙事关键词")
            return kw_dict
        
        # fallback: 硬编码基本叙事
        logger.warning("NARRATIVE_KNOWLEDGE不可用，使用内置基本叙事")
        return {
            'AI算力': ['算力', 'AI', '人工智能', 'GPU', '大模型', 'DeepSeek'],
            '低空经济': ['低空', 'eVTOL', '无人机', '飞行汽车'],
            '人形机器人': ['机器人', '人形', '具身智能'],
            '商业航天': ['航天', '卫星', '火箭', '星链'],
            '固态电池': ['固态电池', '电解质', '全固态'],
            '新能源车': ['新能源车', '电动车', '充电桩'],
            '黄金避险': ['黄金', '金价', '避险'],
            '半导体': ['半导体', '芯片', '晶圆', '光刻'],
        }
    
    @property
    def llm(self):
        """懒加载LLM"""
        if self._llm is None and self.use_llm:
            try:
                from llm_interface import get_llm
                self._llm = get_llm()
                if not self._llm.is_available():
                    self._llm = None
            except:
                self._llm = None
        return self._llm
    
    @property
    def social_fetcher(self):
        """懒加载社交媒体获取器"""
        if self._social_fetcher is None and self.use_social_media:
            try:
                self._social_fetcher = SocialDataFetcher()
            except Exception as e:
                logger.warning(f"社交媒体获取器初始化失败: {e}")
                self._social_fetcher = None
        return self._social_fetcher
    
    @property
    def hot_aggregator(self):
        """懒加载热点聚合器"""
        if self._hot_agg is None and HAS_HOT_NEWS:
            try:
                self._hot_agg = HotNewsAggregator()
            except Exception as e:
                logger.warning(f"热点聚合器初始化失败: {e}")
        return self._hot_agg
    
    # ==================== Step 1: 获取快讯流 ====================
    
    def fetch_news_flow(self, max_items: int = 500) -> List[Dict]:
        """
        获取最新快讯流 (v2.0: 14平台 + akshare + 社交媒体)
        
        数据来源:
        1. HotNewsAggregator: 14平台热点聚合 (主力, ~300条)
        2. akshare: 东方财富/CCTV 等财经快讯 (补充)
        3. 社交媒体: Telegram/RSS (补充)
        """
        print(f"📰 拉取多源快讯流 (v2.0)...")
        all_news = []
        seen_titles = set()  # 去重
        
        def _add_news(title, time_str='', source='', url=''):
            """去重添加"""
            t = title.strip()
            if t and len(t) > 5 and t not in seen_titles:
                seen_titles.add(t)
                all_news.append({
                    'title': t, 'time': time_str,
                    'source': source, 'url': url
                })
        
        # === 来源1: HotNewsAggregator (主力) ===
        if self.hot_aggregator is not None:
            try:
                items = self.hot_aggregator.fetch_all(use_cache=True)
                if items:
                    for item in items:
                        _add_news(item.title, source=item.source, url=getattr(item, 'url', ''))
                    print(f"  ✅ 多平台热点聚合: {len(items)} 条 → 去重后 {len(all_news)} 条")
            except Exception as e:
                print(f"  ❌ 热点聚合失败: {e}")
        
        # === 来源2: akshare 财经快讯 (补充) ===
        ak_count = 0
        # 东方财富快讯
        try:
            df = ak.stock_news_em(symbol="财经导读")
            if df is not None and not df.empty:
                title_col = next((c for c in ['新闻标题', '标题', 'title'] if c in df.columns), None)
                time_col = next((c for c in ['发布时间', '时间', 'datetime'] if c in df.columns), None)
                if title_col:
                    before = len(all_news)
                    for _, row in df.head(50).iterrows():
                        _add_news(str(row[title_col]),
                                  str(row[time_col]) if time_col else '',
                                  '东方财富快讯')
                    ak_count += len(all_news) - before
        except:
            pass
        
        # CCTV新闻
        try:
            df = ak.news_cctv()
            if df is not None and not df.empty:
                title_col = next((c for c in ['title', '标题'] if c in df.columns), None)
                if title_col:
                    before = len(all_news)
                    for _, row in df.head(30).iterrows():
                        _add_news(str(row[title_col]),
                                  str(row.get('date', '')), 'CCTV')
                    ak_count += len(all_news) - before
        except:
            pass
        
        # 全球资讯
        try:
            df = ak.stock_info_global_em()
            if df is not None and not df.empty:
                title_col = next((c for c in ['标题', 'title', '摘要'] if c in df.columns), None)
                if title_col:
                    before = len(all_news)
                    for _, row in df.head(30).iterrows():
                        _add_news(str(row[title_col]),
                                  str(row.get('时间', '')), '全球资讯')
                    ak_count += len(all_news) - before
        except:
            pass
        
        if ak_count > 0:
            print(f"  ✅ akshare财经快讯: {ak_count} 条 (去重后新增)")
        
        # === 来源3: 社交媒体 ===
        if self.social_fetcher is not None:
            try:
                social_news = self.social_fetcher.to_news_list()
                if social_news:
                    before = len(all_news)
                    for item in social_news:
                        _add_news(item.get('title', ''),
                                  item.get('time', ''),
                                  item.get('source', 'social_media'),
                                  item.get('url', ''))
                    added = len(all_news) - before
                    if added > 0:
                        print(f"  ✅ 社交媒体(TG/RSS): {added} 条")
            except Exception as e:
                print(f"  ❌ 社交媒体获取失败: {e}")
        
        print(f"  📊 共获取 {len(all_news)} 条快讯 (去重后)")
        
        # 缓存新闻
        if all_news:
            df = pd.DataFrame(all_news)
            self.cache.save_cached_data('news_flow', self.trade_date, df,
                                       expire_hours=2, source='multi_v2')
        
        return all_news
    
    # ==================== Step 2: 关键词提取与计数 ====================
    
    def extract_keywords(self, news_list: List[Dict]) -> Dict[str, List[str]]:
        """
        从新闻中提取关键词并按叙事分组 (v2.0: 60叙事)
        
        Returns:
            {叙事名: [匹配的新闻标题列表]}
        """
        narrative_hits = defaultdict(list)
        
        for news in news_list:
            title = news.get('title', '')
            
            for narrative, keywords in self.narrative_keywords.items():
                for kw in keywords:
                    if kw in title:
                        narrative_hits[narrative].append(title)
                        break  # 每条新闻每个叙事只匹配一次
        
        return dict(narrative_hits)
    
    def detect_cross_platform_resonance(self, news_list: List[Dict]) -> Dict[str, Dict]:
        """
        检测跨平台共振: 同一叙事在多个不同平台被提及
        
        Returns:
            {叙事名: {'platforms': set, 'count': int, 'is_resonance': bool}}
        """
        narrative_platforms = defaultdict(lambda: {'platforms': set(), 'count': 0, 'titles': []})
        
        for news in news_list:
            title = news.get('title', '')
            source = news.get('source', '')
            
            for narrative, keywords in self.narrative_keywords.items():
                for kw in keywords:
                    if kw in title:
                        narrative_platforms[narrative]['platforms'].add(source)
                        narrative_platforms[narrative]['count'] += 1
                        if len(narrative_platforms[narrative]['titles']) < 5:
                            narrative_platforms[narrative]['titles'].append(title)
                        break
        
        # 标记共振
        result = {}
        for narrative, data in narrative_platforms.items():
            platform_count = len(data['platforms'])
            data['is_resonance'] = platform_count >= 3
            data['platform_count'] = platform_count
            result[narrative] = data
        
        return result
    
    # ==================== Step 3: 关键词突变检测 ====================
    
    def detect_keyword_spikes(self, current_hits: Dict[str, List[str]]) -> List[KeywordBaseline]:
        """
        检测关键词突变
        
        对比今日关键词频次 vs 历史基线，发现异常增长
        """
        print(f"\n🔍 关键词突变检测...")
        
        spikes = []
        
        # 获取历史基线（过去7天的新闻关键词统计）
        historical_counts = self._get_historical_keyword_counts(days=7)
        
        for narrative, titles in current_hits.items():
            current_count = len(titles)
            
            # 历史平均
            hist_avg = historical_counts.get(narrative, 1.0)  # 默认基线为1
            
            # 计算突变倍数
            spike_ratio = current_count / max(hist_avg, 0.5)
            
            baseline = KeywordBaseline(
                keyword=narrative,
                avg_count_7d=hist_avg,
                current_count=current_count,
                spike_ratio=spike_ratio,
                is_spike=spike_ratio >= self.SPIKE_THRESHOLD
            )
            
            spikes.append(baseline)
            
            if baseline.is_spike:
                print(f"  🔥 [{narrative}] 突变! 今日{current_count}次 vs 均值{hist_avg:.1f} (x{spike_ratio:.1f})")
            elif current_count >= 3:
                print(f"  📈 [{narrative}] 活跃: 今日{current_count}次 (x{spike_ratio:.1f})")
        
        # 按突变倍数排序
        spikes.sort(key=lambda x: x.spike_ratio, reverse=True)
        
        return spikes
    
    def _get_historical_keyword_counts(self, days: int = 7) -> Dict[str, float]:
        """获取历史关键词日均计数（从缓存的新闻数据中统计）"""
        counts = defaultdict(list)
        
        dt = datetime.strptime(self.trade_date, '%Y%m%d')
        for i in range(1, days + 1):
            past_date = (dt - timedelta(days=i)).strftime('%Y%m%d')
            cached = self.cache.get_cached_data('news_flow', past_date)
            
            if cached is not None and not cached.empty:
                title_col = None
                for col in ['title', '标题', '新闻标题']:
                    if col in cached.columns:
                        title_col = col
                        break
                
                if title_col:
                    day_counts = defaultdict(int)
                    for _, row in cached.iterrows():
                        title = str(row[title_col])
                        for narrative, keywords in self.narrative_keywords.items():
                            for kw in keywords:
                                if kw in title:
                                    day_counts[narrative] += 1
                                    break
                    
                    for narrative, count in day_counts.items():
                        counts[narrative].append(count)
        
        # 计算日均值
        avg_counts = {}
        for narrative, daily_counts in counts.items():
            avg_counts[narrative] = sum(daily_counts) / max(len(daily_counts), 1)
        
        return avg_counts
    
    # ==================== Step 4: 市场确认检查 ====================
    
    def check_market_confirmation(self, spiked_narratives: List[str]) -> Dict[str, Dict]:
        """
        检查市场是否有确认信号
        
        确认信号:
        1. 叙事相关股票出现涨停
        2. 叙事相关股票出现在龙虎榜
        3. 概念板块涨幅居前
        """
        print(f"\n📈 检查市场确认信号...")
        confirmations = {}
        
        # 获取涨停股
        try:
            limit_up_df = ak.stock_zt_pool_em(date=self.trade_date)
        except:
            limit_up_df = pd.DataFrame()
        
        # 获取概念板块
        concept_changes = {}
        try:
            concept_df = ak.stock_board_concept_name_ths()
            if concept_df is not None and not concept_df.empty:
                name_col = '概念名称' if '概念名称' in concept_df.columns else '名称'
                change_col = '涨跌幅' if '涨跌幅' in concept_df.columns else '涨幅'
                if name_col in concept_df.columns and change_col in concept_df.columns:
                    for _, row in concept_df.iterrows():
                        concept_changes[str(row[name_col])] = float(row.get(change_col, 0) or 0)
        except:
            pass
        
        for narrative in spiked_narratives:
            confirm = {
                'limit_up_count': 0,
                'limit_up_stocks': [],
                'concept_change': 0,
                'has_market_confirmation': False
            }
            
            # 检查涨停股中是否有该叙事相关股票
            if not limit_up_df.empty:
                name_col = '名称' if '名称' in limit_up_df.columns else None
                if name_col:
                    keywords = self.narrative_keywords.get(narrative, [])
                    for _, row in limit_up_df.iterrows():
                        stock_name = str(row.get(name_col, ''))
                        for kw in keywords:
                            if kw in stock_name:
                                confirm['limit_up_count'] += 1
                                confirm['limit_up_stocks'].append(stock_name)
                                break
            
            # 检查概念板块涨幅
            for concept_name, change in concept_changes.items():
                if narrative in concept_name or any(kw in concept_name for kw in self.narrative_keywords.get(narrative, [])):
                    confirm['concept_change'] = max(confirm['concept_change'], change)
            
            # 判断是否有市场确认
            confirm['has_market_confirmation'] = (
                confirm['limit_up_count'] >= 1 or 
                confirm['concept_change'] > 2.0
            )
            
            if confirm['has_market_confirmation']:
                print(f"  ✅ [{narrative}] 市场确认: {confirm['limit_up_count']}只涨停, 板块涨幅{confirm['concept_change']:.1f}%")
            
            confirmations[narrative] = confirm
        
        return confirmations
    
    # ==================== Step 5: LLM深度分析 ====================
    
    def llm_deep_analysis(self, narrative: str, 
                           news_titles: List[str]) -> Dict:
        """
        用LLM深度分析引爆点事件
        """
        if self.llm is None:
            return {}
        
        try:
            # 情绪分析
            if news_titles:
                sentiment = self.llm.analyze_sentiment(
                    " | ".join(news_titles[:5]),
                    context=f"叙事主题: {narrative}"
                )
                
                # 产业链推理
                chain = self.llm.supply_chain_reasoning(
                    f"{narrative}: {news_titles[0]}"
                )
                
                return {
                    'sentiment_score': sentiment.score,
                    'sentiment': sentiment.sentiment,
                    'sectors': sentiment.sectors,
                    'logic': sentiment.logic,
                    'supply_chain': [asdict(chain)] if chain.chain_links else [],
                    'beneficiaries': chain.beneficiaries[:5],
                }
        except Exception as e:
            logger.warning(f"LLM分析失败: {e}")
        
        return {}
    
    # ==================== Step 6: 生成引爆点信号 ====================
    
    def generate_signals(self, 
                          spikes: List[KeywordBaseline],
                          news_hits: Dict[str, List[str]],
                          confirmations: Dict[str, Dict],
                          resonance: Dict[str, Dict] = None) -> List[IgnitionSignal]:
        """
        综合所有信息生成引爆点信号 (v2.0)
        
        评分规则:
        - 关键词突变: +30 (spike_ratio > 2)
        - 市场确认(涨停): +25 (有涨停)
        - 概念板块涨幅: +15 (>2%)
        - LLM情绪评分: +20 (>80)
        - 新闻数量密度: +10 (>5条)
        - 跨平台共振: +15 (3+平台)  [v2.0新增]
        """
        signals = []
        resonance = resonance or {}
        
        for spike in spikes:
            if not spike.is_spike and spike.current_count < 3:
                continue
            
            narrative = spike.keyword
            confirm = confirmations.get(narrative, {})
            news_titles = news_hits.get(narrative, [])
            res = resonance.get(narrative, {})
            
            # 计算评分
            score = 0
            trigger_parts = []
            
            # 关键词突变
            if spike.is_spike:
                score += min(30, spike.spike_ratio * 10)
                trigger_parts.append(f"关键词突变x{spike.spike_ratio:.1f}")
            
            # 市场确认
            limit_up = confirm.get('limit_up_count', 0)
            if limit_up > 0:
                score += min(25, limit_up * 8)
                trigger_parts.append(f"{limit_up}只涨停")
            
            # 概念板块
            concept_chg = confirm.get('concept_change', 0)
            if concept_chg > 2:
                score += min(15, concept_chg * 3)
                trigger_parts.append(f"板块涨{concept_chg:.1f}%")
            
            # 新闻密度
            if len(news_titles) > 5:
                score += 10
                trigger_parts.append(f"{len(news_titles)}条新闻")
            elif len(news_titles) > 2:
                score += 5
            
            # 跨平台共振 (v2.0新增)
            if res.get('is_resonance'):
                pc = res.get('platform_count', 0)
                score += min(15, pc * 5)
                trigger_parts.append(f"跨{pc}平台共振")
            
            # LLM分析 (仅对高分信号调用，节省API)
            llm_result = {}
            if score > 30 and self.llm is not None:
                llm_result = self.llm_deep_analysis(narrative, news_titles)
                if llm_result.get('sentiment_score', 50) > 80:
                    score += 20
                    trigger_parts.append("LLM情绪极高")
                elif llm_result.get('sentiment_score', 50) > 60:
                    score += 10
            
            # 确定严重性
            if score >= self.CRITICAL_SCORE:
                severity = 'critical'
            elif score >= self.WARNING_SCORE:
                severity = 'warning'
            else:
                severity = 'info'
            
            # 生成信号
            signal = IgnitionSignal(
                narrative=narrative,
                trigger_type='keyword_spike' if spike.is_spike else 'activity_increase',
                trigger_detail=' + '.join(trigger_parts),
                severity=severity,
                score=min(100, score),
                related_stocks=confirm.get('limit_up_stocks', [])[:5],
                related_news=news_titles[:3],
                timestamp=datetime.now().isoformat(),
                llm_analysis=llm_result
            )
            
            signals.append(signal)
        
        # 按评分排序
        signals.sort(key=lambda x: x.score, reverse=True)
        
        return signals
    
    # ==================== 主运行方法 ====================
    
    def run_scan(self) -> List[IgnitionSignal]:
        """
        执行一次完整的引爆点扫描 (v2.0)
        
        Returns:
            引爆点信号列表（按评分排序）
        """
        print("=" * 60)
        print(f"🔥 叙事引爆点监控 v2.0 ({len(self.narrative_keywords)}叙事)")
        print(f"📅 {self.trade_date}  ⏰ {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 60)
        
        # Step 1: 拉取多源快讯
        news_list = self.fetch_news_flow()
        
        if not news_list:
            print("\n⚠️ 未获取到新闻数据，跳过扫描")
            return []
        
        # Step 2: 关键词提取 (60叙事)
        news_hits = self.extract_keywords(news_list)
        print(f"\n📊 关键词匹配 ({len(news_hits)} 个叙事命中):")
        for narrative, titles in sorted(news_hits.items(), key=lambda x: len(x[1]), reverse=True)[:15]:
            if len(titles) >= 2:
                print(f"  {narrative}: {len(titles)}条")
        
        # Step 2.5: 跨平台共振检测 (v2.0新增)
        resonance = self.detect_cross_platform_resonance(news_list)
        resonant = {k: v for k, v in resonance.items() if v.get('is_resonance')}
        if resonant:
            print(f"\n🌐 跨平台共振 ({len(resonant)} 个叙事):")
            for narrative, data in sorted(resonant.items(), key=lambda x: x[1]['platform_count'], reverse=True)[:10]:
                print(f"  {narrative}: {data['platform_count']}个平台, {data['count']}条")
        
        # Step 3: 突变检测
        spikes = self.detect_keyword_spikes(news_hits)
        
        # Step 4: 市场确认
        active_narratives = [s.keyword for s in spikes if s.is_spike or s.current_count >= 3]
        confirmations = self.check_market_confirmation(active_narratives)
        
        # Step 5 + 6: LLM分析 + 生成信号 (带共振数据)
        signals = self.generate_signals(spikes, news_hits, confirmations, resonance)
        
        # 输出结果
        print("\n" + "=" * 60)
        print("📋 引爆点扫描结果")
        print("=" * 60)
        
        if signals:
            for sig in signals:
                print(f"\n{sig.to_alert_text()}")
        else:
            print("  未检测到明显引爆点信号")
        
        # 保存扫描结果
        self._save_scan_results(signals)
        
        return signals
    
    def _save_scan_results(self, signals: List[IgnitionSignal]):
        """保存扫描结果到缓存"""
        if not signals:
            return
        
        data = []
        for sig in signals:
            data.append({
                'narrative': sig.narrative,
                'trigger_type': sig.trigger_type,
                'trigger_detail': sig.trigger_detail,
                'severity': sig.severity,
                'score': sig.score,
                'related_stocks': json.dumps(sig.related_stocks, ensure_ascii=False),
                'related_news': json.dumps(sig.related_news[:3], ensure_ascii=False),
                'timestamp': sig.timestamp,
            })
        
        df = pd.DataFrame(data)
        self.cache.save_cached_data('ignition_signals', self.trade_date, df,
                                   expire_hours=24, source='ignition_monitor')
    
    def get_historical_signals(self, days: int = 7) -> List[Dict]:
        """获取历史引爆点信号"""
        all_signals = []
        dt = datetime.strptime(self.trade_date, '%Y%m%d')
        
        for i in range(days):
            date = (dt - timedelta(days=i)).strftime('%Y%m%d')
            cached = self.cache.get_cached_data('ignition_signals', date)
            if cached is not None and not cached.empty:
                for _, row in cached.iterrows():
                    sig = row.to_dict()
                    sig['date'] = date
                    all_signals.append(sig)
        
        return all_signals


# ==================== 测试 ====================

def main():
    """运行引爆点监控"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import network_config
    
    monitor = IgnitionMonitor(use_llm=True)
    signals = monitor.run_scan()
    
    print(f"\n✅ 扫描完成，共发现 {len(signals)} 个引爆点信号")
    
    # 输出高优先级信号
    critical = [s for s in signals if s.severity == 'critical']
    warnings = [s for s in signals if s.severity == 'warning']
    
    if critical:
        print(f"\n🔥 严重级别信号: {len(critical)} 个")
        for s in critical:
            print(f"  • {s.narrative}: {s.trigger_detail} (评分{s.score:.0f})")
    
    if warnings:
        print(f"\n⚠️ 警告级别信号: {len(warnings)} 个")
        for s in warnings:
            print(f"  • {s.narrative}: {s.trigger_detail} (评分{s.score:.0f})")


if __name__ == "__main__":
    main()
