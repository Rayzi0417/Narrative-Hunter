# -*- coding: utf-8 -*-
"""
叙事数据引擎 v2.0
==================
用真实市场数据计算 NIS/EDI/NDW/SIRS-V 核心指标。

数据源（全部免费，来自 akshare）:
  - 东财人气榜 (stock_hot_rank_em)           → NV 传播速度代理
  - 千股千评 (stock_comment_em)              → NEI 情感+关注指数
  - 雪球热门讨论/关注 (stock_hot_tweet/follow_xq)  → NV/NP 社交热度
  - 百度股市通热搜 (stock_hot_search_baidu)  → NV 搜索热度
  - 涨停池 (stock_zt_pool_em)               → EDI 扩散范围
  - 炸板池 (stock_zt_pool_zbgc_em)          → NDW 衰退信号
  - 连板股 (stock_zt_pool_strong_em)        → 市场周期判断
  - 概念板块列表 (stock_board_concept_name_ths) → 叙事→板块映射

指标体系:
  NIS = 叙事强度指数 (故事有多热)
  EDI = 情绪扩散指数 (传到了多少人)
  NDW = 叙事断裂预警 (故事是否要凉)
  SignalScore = NIS × EDI × (1-NDW) × M周期

所有数据保存到 SQLite, 支持跨日对比和趋势分析。
"""

import sys
import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

try:
    import network_config
except:
    pass

import akshare as ak
import pandas as pd
import numpy as np

from data_cache import get_cache

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


# ==================== 层级叙事知识库 ====================

# 二级叙事体系: 大类 → 子叙事
# 每个子叙事有独立的关键词、概念板块、代表股
# 系统按子叙事维度跟踪，同时可按大类汇总

NARRATIVE_KNOWLEDGE = {
    # ===== AI 大类 =====
    'AI硬件-算力芯片': {
        'parent': 'AI', 'keywords': ['算力', 'GPU', 'AI芯片', '训练芯片', '推理芯片', 'NPU', 'TPU'],
        'concepts': ['AI算力', '算力概念', '芯片概念'],
        'sample_stocks': ['688256', '688041', '603019'],  # 寒武纪/海光/中科曙光
    },
    'AI硬件-光模块CPO': {
        'parent': 'AI', 'keywords': ['光模块', 'CPO', '光通信', '800G', '硅光', '光引擎', '光互连'],
        'concepts': ['CPO概念', '光通信'],
        'sample_stocks': ['300308', '002281', '300502'],  # 中际旭创/光迅/新易盛
    },
    'AI硬件-服务器': {
        'parent': 'AI', 'keywords': ['AI服务器', '算力服务器', '液冷', '散热', '机柜'],
        'concepts': ['服务器概念', '液冷概念'],
        'sample_stocks': ['000977', '603236'],  # 浪潮信息/移远通信
    },
    'AI应用-大模型': {
        'parent': 'AI', 'keywords': ['大模型', 'ChatGPT', 'DeepSeek', 'Qwen', 'GPT', 'Claude', 'Gemini', 'AGI'],
        'concepts': ['ChatGPT概念', '大模型', 'AIGC概念'],
        'sample_stocks': ['300474', '688083'],  # 景嘉微/斯达半导
    },
    'AI应用-Agent智能体': {
        'parent': 'AI', 'keywords': ['AI Agent', '智能体', 'MCP', 'Skills', '工作流', 'AI助手'],
        'concepts': ['人工智能'],
        'sample_stocks': [],
    },
    'AI应用-端侧AI': {
        'parent': 'AI', 'keywords': ['端侧AI', 'AI手机', 'AI PC', 'AI眼镜', '苹果AI', 'Apple Intelligence'],
        'concepts': ['消费电子', '苹果概念'],
        'sample_stocks': [],
    },
    'AI应用-自动驾驶': {
        'parent': 'AI', 'keywords': ['自动驾驶', '智驾', 'L4', '智能驾驶', '车路协同', 'Robotaxi'],
        'concepts': ['智能驾驶', '无人驾驶'],
        'sample_stocks': ['002405', '300496'],
    },
    'AI-英伟达链': {
        'parent': 'AI', 'keywords': ['英伟达', 'NVIDIA', 'NV', 'H100', 'B100', 'GB200', 'Blackwell'],
        'concepts': ['英伟达概念'],
        'sample_stocks': [],
    },
    'AI-谷歌链': {
        'parent': 'AI', 'keywords': ['谷歌', 'Google', 'Gemini', 'TPU', 'DeepMind'],
        'concepts': ['谷歌概念'],
        'sample_stocks': [],
    },
    # ===== 机器人 =====
    '人形机器人-整机': {
        'parent': '机器人', 'keywords': ['人形机器人', 'Optimus', '特斯拉机器人', '具身智能', 'Figure', '优必选'],
        'concepts': ['人形机器人', '具身智能'],
        'sample_stocks': ['002747', '300124'],  # 埃斯顿/汇川
    },
    '人形机器人-零部件': {
        'parent': '机器人', 'keywords': ['减速器', '谐波', '丝杠', '灵巧手', '力矩传感器', '伺服电机'],
        'concepts': ['减速器', '机器人概念'],
        'sample_stocks': ['688022', '300224'],  # 绿的谐波/正海磁材
    },
    # ===== 航天航空 =====
    '商业航天': {
        'parent': '航天', 'keywords': ['航天', '卫星', '火箭', '星链', '太空', '发射', '轨道', '星座'],
        'concepts': ['商业航天', '卫星导航'],
        'sample_stocks': ['600118', '600879'],
    },
    '低空经济': {
        'parent': '航天', 'keywords': ['低空', 'eVTOL', '无人机', '飞行汽车', '空管', '通航', '低空经济'],
        'concepts': ['低空经济', 'eVTOL', '无人机'],
        'sample_stocks': ['002097', '688239'],
    },
    # ===== 新能源 =====
    '固态电池': {
        'parent': '新能源', 'keywords': ['固态电池', '电解质', '全固态', '半固态', '硫化物'],
        'concepts': ['固态电池'],
        'sample_stocks': ['002074', '300207'],
    },
    '新能源车': {
        'parent': '新能源', 'keywords': ['新能源车', '电动车', '充电桩', '换电', '动力电池'],
        'concepts': ['新能源汽车', '充电桩'],
        'sample_stocks': ['002594', '601238'],
    },
    '光伏储能': {
        'parent': '新能源', 'keywords': ['光伏', '储能', '逆变器', '组件', '硅片', 'HJT', 'TOPCon'],
        'concepts': ['光伏概念', '储能'],
        'sample_stocks': ['601012', '300274'],
    },
    # ===== 前沿科技 =====
    '量子科技': {
        'parent': '前沿', 'keywords': ['量子', '量子计算', '量子通信', '量子芯片', '量子纠缠'],
        'concepts': ['量子科技'],
        'sample_stocks': ['688027', '600120'],
    },
    '可控核聚变': {
        'parent': '前沿', 'keywords': ['核聚变', '可控核聚变', '聚变能', 'ITER', '仿星器', '托卡马克'],
        'concepts': ['可控核聚变', '核电概念'],
        'sample_stocks': ['000881', '002130'],
    },
    '脑机接口': {
        'parent': '前沿', 'keywords': ['脑机', 'Neuralink', '脑机接口', '神经接口', '脑电'],
        'concepts': ['脑机接口'],
        'sample_stocks': [],
    },
    # ===== 数字经济 =====
    '数据要素': {
        'parent': '数字经济', 'keywords': ['数据资产', '数据交易', '数据确权', '数据要素', '数据安全'],
        'concepts': ['数据要素', '数据确权', '数字经济'],
        'sample_stocks': [],
    },
    '国产替代-信创': {
        'parent': '数字经济', 'keywords': ['国产替代', '自主可控', '信创', '国产芯片', '国产操作系统', 'EDA'],
        'concepts': ['信创概念', '国产软件', 'EDA概念'],
        'sample_stocks': ['688981', '300496'],
    },
    # ===== 消费医药 =====
    '医药创新': {
        'parent': '医药', 'keywords': ['创新药', '生物医药', 'GLP-1', '减肥药', '基因编辑', 'ADC', 'CAR-T'],
        'concepts': ['创新药', 'GLP-1概念', '减肥药'],
        'sample_stocks': ['300760', '688180'],
    },
    # ===== 避险/周期 =====
    '黄金避险': {
        'parent': '周期', 'keywords': ['黄金', '金价', '避险', '央行购金', '金矿'],
        'concepts': ['黄金概念', '贵金属'],
        'sample_stocks': ['600489', '002155'],
    },
}


class NarrativeDataEngine:
    """
    叙事数据引擎
    
    整合所有免费数据源，计算真实的 NIS/EDI/NDW 指标。
    """
    
    def __init__(self):
        self.cache = get_cache()
        self.trade_date = datetime.now().strftime('%Y%m%d')
        self._concept_list = None
        self._kg = None  # 知识图谱
    
    @property
    def kg(self):
        """懒加载知识图谱"""
        if self._kg is None:
            try:
                from narrative_knowledge_graph import NarrativeKnowledgeGraph
                self._kg = NarrativeKnowledgeGraph()
            except Exception as e:
                logger.warning(f"知识图谱加载失败: {e}")
        return self._kg
    
    # ==================== 数据采集层 ====================
    
    def collect_market_heat(self) -> Dict:
        """
        采集全部市场热度数据
        
        Returns:
            {
                'hot_rank': DataFrame,        # 人气榜 TOP100
                'comment': DataFrame,         # 千股千评 (含关注指数)
                'xueqiu_tweet': DataFrame,    # 雪球讨论
                'xueqiu_follow': DataFrame,   # 雪球关注
                'baidu_hot': DataFrame,       # 百度热搜
                'limit_up': DataFrame,        # 涨停池
                'limit_up_fail': DataFrame,   # 炸板池
                'strong_stocks': DataFrame,   # 连板股
            }
        """
        print("📊 采集市场热度数据...")
        data = {}
        
        apis = [
            ('hot_rank', '东财人气榜', lambda: ak.stock_hot_rank_em()),
            ('comment', '千股千评', lambda: ak.stock_comment_em()),
            ('xueqiu_tweet', '雪球讨论', lambda: ak.stock_hot_tweet_xq()),
            ('xueqiu_follow', '雪球关注', lambda: ak.stock_hot_follow_xq()),
            ('baidu_hot', '百度热搜', lambda: ak.stock_hot_search_baidu()),
            ('limit_up', '涨停池', lambda: ak.stock_zt_pool_em(date=self.trade_date)),
            ('limit_up_fail', '炸板池', lambda: ak.stock_zt_pool_zbgc_em(date=self.trade_date)),
            ('strong_stocks', '连板股', lambda: ak.stock_zt_pool_strong_em(date=self.trade_date)),
        ]
        
        for key, name, func in apis:
            try:
                df = func()
                if df is not None and not df.empty:
                    data[key] = df
                    print(f"  ✅ {name}: {len(df)} 条")
                    # 缓存到SQLite
                    self.cache.save_cached_data(f'engine_{key}', self.trade_date, df, expire_hours=24)
                else:
                    data[key] = pd.DataFrame()
                    print(f"  ⚠️ {name}: 空数据")
            except Exception as e:
                data[key] = pd.DataFrame()
                print(f"  ❌ {name}: {str(e)[:60]}")
        
        return data
    
    def get_concept_list(self) -> List[str]:
        """获取同花顺概念板块列表"""
        if self._concept_list is not None:
            return self._concept_list
        
        try:
            df = ak.stock_board_concept_name_ths()
            if df is not None and not df.empty:
                self._concept_list = df['name'].tolist()
                return self._concept_list
        except:
            pass
        
        return []
    
    # ==================== 叙事发现层 ====================
    
    def discover_narratives_from_news(self, market_data: Dict) -> List[Dict]:
        """
        从新闻流 + 社交媒体中发现潜在的新叙事
        
        数据来源（按优先级）:
        1. 主动采集: 引爆点监控新闻 + 社交媒体(TG/RSS)
        2. 缓存: 今日已缓存的新闻流
        3. 涨停池: 涨停股的所属行业作为叙事信号
        
        Returns:
            [{'name': '叙事名', 'keywords': [...], 'news_count': N, 'source': 'auto'}]
        """
        print("\n🔎 叙事发现 — 从新闻流中挖掘潜在叙事...")
        
        all_texts = []
        
        # 来源1: 主动采集新闻（引爆点监控的新闻源）
        try:
            from ignition_monitor import IgnitionMonitor
            monitor = IgnitionMonitor(use_llm=False, use_social_media=False)
            news_list = monitor.fetch_news_flow(max_items=100)
            for n in news_list:
                title = n.get('title', '')
                if title and len(title) > 5:
                    all_texts.append(title)
            print(f"  📰 新闻源: {len(news_list)} 条")
        except Exception as e:
            print(f"  ⚠️ 新闻采集失败: {str(e)[:40]}")
        
        # 来源2: 社交媒体 (TG频道 + RSS)
        try:
            from social_media_fetcher import SocialDataFetcher
            fetcher = SocialDataFetcher()
            messages = fetcher.fetch_all_messages(use_cache=True)
            for m in messages:
                text = m.title or m.content[:100]
                if text and len(text) > 5:
                    all_texts.append(text)
            print(f"  🌐 社交媒体: {len(messages)} 条")
        except Exception as e:
            print(f"  ⚠️ 社交媒体失败: {str(e)[:40]}")
        
        # 来源3: 缓存中的历史新闻
        news_cached = self.cache.get_cached_data('news_flow', self.trade_date)
        if news_cached is not None and not news_cached.empty:
            for col in ['title', '标题', '新闻标题']:
                if col in news_cached.columns:
                    cached_texts = news_cached[col].dropna().astype(str).tolist()
                    all_texts.extend(cached_texts)
                    print(f"  💾 缓存新闻: {len(cached_texts)} 条")
                    break
        
        # 来源4: 涨停池所属行业（作为叙事信号补充）
        limit_up = market_data.get('limit_up', pd.DataFrame())
        if not limit_up.empty and '所属行业' in limit_up.columns:
            industries = limit_up['所属行业'].dropna().astype(str).tolist()
            all_texts.extend(industries)
        
        # 去重
        all_texts = list(set(all_texts))
        
        if not all_texts:
            print("  ⚠️ 无新闻数据，跳过叙事发现")
            return []
        
        print(f"  📊 去重后共 {len(all_texts)} 条文本")
        
        # 2. 用知识图谱的375个概念做匹配
        concept_counts = defaultdict(int)
        category_counts = defaultdict(int)
        
        if self.kg:
            # 知识图谱批量分类
            concept_counts = self.kg.classify_news_batch(all_texts)
            
            # 统计大类
            for concept, count in concept_counts.items():
                if not concept.startswith('🆕'):
                    cat = self.kg.get_category(concept)
                    category_counts[cat] += count
        
        # 同时用硬编码关键词做补充匹配
        from collections import Counter
        narr_keyword_counts = defaultdict(int)
        for text in all_texts:
            for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
                for kw in narr_info.get('keywords', []):
                    if kw in text:
                        narr_keyword_counts[narr_name] += 1
                        break
        
        discovered = []
        for concept, count in sorted(concept_counts.items(), key=lambda x: x[1], reverse=True)[:20]:
            if count >= 2:
                is_new = concept.startswith('🆕')
                cat = self.kg.get_category(concept) if self.kg and not is_new else '未分类'
                discovered.append({
                    'keyword': concept,
                    'count': count,
                    'known_narrative': cat if cat != '未分类' else None,
                    'is_new': is_new,
                })
        
        # 保存命中统计（供NV计算使用）
        social_hits = [{'narrative': n, 'count': c} for n, c in narr_keyword_counts.items()]
        if social_hits:
            self.cache.save_cached_data('engine_social_hits', self.trade_date,
                                       pd.DataFrame(social_hits), expire_hours=24)
        
        # 显示发现
        if discovered:
            print(f"  📊 概念板块命中 TOP10:")
            for d in discovered[:10]:
                tag = f" → [{d['known_narrative']}]" if d['known_narrative'] else ""
                new = " 🆕" if d.get('is_new') else ""
                print(f"    {d['keyword']}: {d['count']}次{tag}{new}")
        
        if category_counts:
            print(f"  📊 大类热度:")
            for cat, cnt in sorted(category_counts.items(), key=lambda x: x[1], reverse=True)[:8]:
                print(f"    {cat}: {cnt}次")
        
        if narr_keyword_counts:
            print(f"  📊 细分叙事:")
            for narr, cnt in sorted(narr_keyword_counts.items(), key=lambda x: x[1], reverse=True)[:8]:
                print(f"    {narr}: {cnt}条")
        
        return discovered
    
    # ==================== 叙事匹配层 ====================
    
    def match_stocks_to_narratives(self, market_data: Dict) -> Dict[str, Dict]:
        """
        将市场数据中的股票匹配到叙事
        
        对每个叙事，找出:
        1. 涨停池中属于该叙事的股票
        2. 人气榜中属于该叙事的股票
        3. 雪球讨论中属于该叙事的股票
        
        Returns:
            {叙事名: {
                'limit_up_stocks': [...],    # 涨停股
                'hot_stocks': [...],          # 人气股
                'discussion_count': int,      # 讨论量
                'concept_match': [...],       # 匹配的概念板块
            }}
        """
        print("\n🔗 叙事→股票匹配...")
        
        result = {}
        limit_up = market_data.get('limit_up', pd.DataFrame())
        hot_rank = market_data.get('hot_rank', pd.DataFrame())
        
        for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
            match = {
                'limit_up_stocks': [],
                'hot_stocks': [],
                'discussion_count': 0,
                'heat_score': 0,
                'concept_match': [],
            }
            
            keywords = narr_info.get('keywords', [])
            concepts = narr_info.get('concepts', [])
            sample_stocks = narr_info.get('sample_stocks', [])
            
            # 1. 涨停池匹配（通过所属行业/概念/名称关键词）
            if not limit_up.empty:
                for _, row in limit_up.iterrows():
                    stock_name = str(row.get('名称', ''))
                    industry = str(row.get('所属行业', ''))
                    code = str(row.get('代码', ''))
                    
                    # 关键词匹配
                    matched = False
                    for kw in keywords:
                        if kw in stock_name or kw in industry:
                            matched = True
                            break
                    
                    # 代码匹配
                    if not matched and code in sample_stocks:
                        matched = True
                    
                    if matched:
                        match['limit_up_stocks'].append({
                            'code': code,
                            'name': stock_name,
                            'change_pct': row.get('涨跌幅', 0),
                            'first_time': str(row.get('首次封板时间', '')),
                            'consecutive': row.get('连板数', 1),
                            'amount': row.get('成交额', 0),
                            'industry': industry,
                        })
            
            # 2. 人气榜匹配
            if not hot_rank.empty:
                for _, row in hot_rank.iterrows():
                    stock_name = str(row.get('股票名称', ''))
                    code = str(row.get('代码', ''))
                    
                    matched = False
                    for kw in keywords:
                        if kw in stock_name:
                            matched = True
                            break
                    if not matched and code.replace('SZ', '').replace('SH', '') in sample_stocks:
                        matched = True
                    
                    if matched:
                        match['hot_stocks'].append({
                            'code': code,
                            'name': stock_name,
                            'rank': row.get('当前排名', 999),
                        })
            
            # 3. 概念板块匹配
            available_concepts = self.get_concept_list()
            for concept in concepts:
                if concept in available_concepts:
                    match['concept_match'].append(concept)
            
            result[narr_name] = match
        
        # 显示匹配结果
        for narr, m in result.items():
            lu = len(m['limit_up_stocks'])
            hs = len(m['hot_stocks'])
            if lu > 0 or hs > 0:
                print(f"  📌 {narr}: 涨停{lu}只, 人气榜{hs}只")
        
        return result
    
    # ==================== 指标计算层 ====================
    
    def calculate_market_cycle(self, market_data: Dict) -> Dict:
        """
        计算市场情绪周期
        
        基于:
        - 涨停家数
        - 炸板家数 → 炸板率
        - 最高连板数
        """
        limit_up = market_data.get('limit_up', pd.DataFrame())
        limit_up_fail = market_data.get('limit_up_fail', pd.DataFrame())
        
        limit_up_count = len(limit_up)
        fail_count = len(limit_up_fail)
        total = limit_up_count + fail_count
        ban_rate = fail_count / total if total > 0 else 0
        
        # 最高连板
        max_consecutive = 1
        if not limit_up.empty and '连板数' in limit_up.columns:
            try:
                max_consecutive = int(limit_up['连板数'].max())
            except:
                pass
        
        # 判断阶段
        if limit_up_count < 30 and max_consecutive <= 3:
            cycle = '冰点期'
            factor = 0.5
        elif limit_up_count < 50 and max_consecutive <= 4:
            cycle = '启动期'
            factor = 1.2
        elif limit_up_count < 100 and max_consecutive <= 6:
            cycle = '发酵期'
            factor = 1.0
        elif limit_up_count >= 100 or max_consecutive >= 7:
            cycle = '高潮期'
            factor = 0.7
        elif ban_rate > 0.5:
            cycle = '退潮期'
            factor = 0.0
        else:
            cycle = '混沌期'
            factor = 0.8
        
        result = {
            'cycle': cycle,
            'factor': factor,
            'limit_up_count': limit_up_count,
            'fail_count': fail_count,
            'ban_rate': round(ban_rate, 3),
            'max_consecutive': max_consecutive,
        }
        
        print(f"\n📈 市场周期: {cycle} (涨停{limit_up_count}家, 炸板{fail_count}家, "
              f"炸板率{ban_rate*100:.0f}%, 最高{max_consecutive}板)")
        
        return result
    
    def calculate_nis(self, narrative: str, match_data: Dict, 
                       market_data: Dict) -> Dict:
        """
        计算 NIS (叙事强度指数) — 多源热度融合版
        
        NIS = 0.4×NV + 0.35×NP + 0.25×NEI
        
        NV (传播速度) 多源融合:
          - 东财人气榜排名变化 (权重30%)
          - 雪球讨论量 (权重25%)  
          - 新闻/社交媒体关键词频次 (权重25%)
          - 涨停家数变化 (权重20%)
        
        NP (持续天数): 从SQLite历史数据计算连续有热度的天数
        
        NEI (情感强度): 千股千评综合得分 + 涨跌比 + 新闻情感
        """
        hot_stocks = match_data.get('hot_stocks', [])
        limit_up_stocks = match_data.get('limit_up_stocks', [])
        keywords = NARRATIVE_KNOWLEDGE.get(narrative, {}).get('keywords', [])
        
        # ========== NV: 多源热度融合 ==========
        
        # NV源1: 东财人气榜 (30%)
        top50_count = sum(1 for s in hot_stocks if s.get('rank', 999) <= 50)
        top100_count = len(hot_stocks)
        nv_hot_rank = min(1.0, top50_count * 0.2 + top100_count * 0.05)
        
        # NV源2: 雪球讨论量 (25%)
        nv_xueqiu = 0.0
        xq_tweet = market_data.get('xueqiu_tweet', pd.DataFrame())
        if not xq_tweet.empty and hot_stocks:
            xq_matches = 0
            for s in hot_stocks:
                code = s.get('code', '').replace('SZ', '').replace('SH', '')
                if xq_tweet['股票代码'].astype(str).str.contains(code).any():
                    xq_matches += 1
            nv_xueqiu = min(1.0, xq_matches * 0.2)
        
        # NV源3: 新闻/社交媒体关键词频次 (25%)
        nv_news = 0.0
        news_cached = self.cache.get_cached_data('news_flow', self.trade_date)
        if news_cached is not None and not news_cached.empty:
            title_col = None
            for col in ['title', '标题', '新闻标题']:
                if col in news_cached.columns:
                    title_col = col
                    break
            if title_col:
                news_hits = 0
                for _, row in news_cached.iterrows():
                    text = str(row.get(title_col, ''))
                    for kw in keywords:
                        if kw in text:
                            news_hits += 1
                            break
                nv_news = min(1.0, news_hits / 10.0)  # 10条为满分
        
        # 社交媒体消息 (也计入NV源3)
        social_cached = self.cache.get_cached_data('engine_social_hits', self.trade_date)
        if social_cached is not None and not social_cached.empty:
            narr_hits = social_cached[social_cached['narrative'] == narrative]
            if not narr_hits.empty:
                social_count = int(narr_hits.iloc[0].get('count', 0))
                nv_news = min(1.0, max(nv_news, social_count / 8.0))
        
        # NV源4: 涨停家数 (20%)
        lu_count = len(limit_up_stocks)
        nv_limit_up = min(1.0, lu_count * 0.15)
        
        # NV融合
        nv = (0.30 * nv_hot_rank + 
              0.25 * nv_xueqiu + 
              0.25 * nv_news + 
              0.20 * nv_limit_up)
        
        # 环比加速检测: 对比昨日NV，如果增长>100%则加成
        yesterday = (datetime.strptime(self.trade_date, '%Y%m%d') - timedelta(days=1)).strftime('%Y%m%d')
        cached_yesterday = self.cache.get_cached_data(f'nis_{narrative}', yesterday)
        nv_change_ratio = 0
        if cached_yesterday is not None and not cached_yesterday.empty:
            prev_nv = cached_yesterday.iloc[0].get('nv', 0)
            if prev_nv > 0.05:
                nv_change_ratio = (nv - prev_nv) / prev_nv
                if nv_change_ratio > 1.0:  # 环比增长>100%
                    nv = min(1.0, nv * 1.3)  # 加速加成
        
        # ========== NP: 持续天数 ==========
        np_days = 0
        for i in range(1, 15):
            past = (datetime.strptime(self.trade_date, '%Y%m%d') - timedelta(days=i)).strftime('%Y%m%d')
            cached = self.cache.get_cached_data(f'nis_{narrative}', past)
            if cached is not None and not cached.empty:
                past_nv = cached.iloc[0].get('nv', 0)
                if past_nv > 0.05:  # 有热度
                    np_days += 1
                else:
                    break
            else:
                break
        
        np_score = min(1.0, np_days / 10.0)  # 10天为满分
        
        # ========== NEI: 情感强度 ==========
        comment_df = market_data.get('comment', pd.DataFrame())
        nei = 0.5  # 默认中性
        
        # NEI源1: 涨停/跌停比
        if lu_count > 0:
            nei = min(1.0, 0.5 + lu_count * 0.08)
        
        # NEI源2: 千股千评综合得分 + 关注指数
        if not comment_df.empty and hot_stocks:
            scores = []
            attention_scores = []
            for s in hot_stocks:
                code = s.get('code', '').replace('SZ', '').replace('SH', '')
                mask = comment_df['代码'].astype(str).str.contains(code)
                if mask.any():
                    row = comment_df[mask].iloc[0]
                    score = row.get('综合得分', 50)
                    attention = row.get('关注指数', 50)
                    if pd.notna(score):
                        scores.append(float(score))
                    if pd.notna(attention):
                        attention_scores.append(float(attention))
            
            if scores:
                avg_score = sum(scores) / len(scores)
                nei_from_score = min(1.0, avg_score / 75.0)
                nei = 0.6 * nei_from_score + 0.4 * nei  # 混合
            
            if attention_scores:
                avg_attention = sum(attention_scores) / len(attention_scores)
                # 关注指数>70说明高度关注
                if avg_attention > 70:
                    nei = min(1.0, nei * 1.15)
        
        # ========== NIS = 加权融合 ==========
        nis = 0.4 * nv + 0.35 * np_score + 0.25 * nei
        
        result = {
            'nis': round(nis, 4),
            'nv': round(nv, 4),
            'nv_hot_rank': round(nv_hot_rank, 4),
            'nv_xueqiu': round(nv_xueqiu, 4),
            'nv_news': round(nv_news, 4),
            'nv_limit_up': round(nv_limit_up, 4),
            'nv_change_ratio': round(nv_change_ratio, 4),
            'np_days': np_days,
            'np_score': round(np_score, 4),
            'nei': round(nei, 4),
            'hot_top50': top50_count,
            'hot_top100': top100_count,
            'limit_up_count': lu_count,
        }
        
        return result
    
    def calculate_edi(self, narrative: str, match_data: Dict, 
                       market_data: Dict, cycle_data: Dict) -> Dict:
        """
        计算 EDI (情绪扩散指数)
        
        EDI = 0.5×速度 + 0.3×范围 + 0.2×深度
        """
        limit_up_stocks = match_data.get('limit_up_stocks', [])
        total_limit_up = cycle_data.get('limit_up_count', 1)
        
        # 扩散速度: 该叙事涨停数 / 昨日涨停数 的变化
        lu_count = len(limit_up_stocks)
        yesterday = (datetime.strptime(self.trade_date, '%Y%m%d') - timedelta(days=1)).strftime('%Y%m%d')
        cached_yesterday = self.cache.get_cached_data(f'edi_{narrative}', yesterday)
        prev_lu = 0
        if cached_yesterday is not None and not cached_yesterday.empty:
            prev_lu = cached_yesterday.iloc[0].get('limit_up_count', 0)
        
        if prev_lu > 0:
            speed = min(1.0, lu_count / prev_lu)
        elif lu_count > 0:
            speed = 1.0  # 从0到有，视为最快
        else:
            speed = 0.0
        
        # 扩散范围: 叙事涨停占全市场涨停的比例
        scope = min(1.0, lu_count / max(total_limit_up, 1) * 5)  # ×5放大
        
        # 扩散深度: 用雪球讨论量估算散户参与
        xq_tweet = market_data.get('xueqiu_tweet', pd.DataFrame())
        depth = 0.3  # 默认
        if not xq_tweet.empty and match_data.get('hot_stocks'):
            xq_matches = 0
            for s in match_data.get('hot_stocks', []):
                code = s.get('code', '')
                if xq_tweet['股票代码'].astype(str).str.contains(code.replace('SZ','').replace('SH','')).any():
                    xq_matches += 1
            depth = min(1.0, xq_matches * 0.15)
        
        edi = 0.5 * speed + 0.3 * scope + 0.2 * depth
        
        result = {
            'edi': round(edi, 4),
            'speed': round(speed, 4),
            'scope': round(scope, 4),
            'depth': round(depth, 4),
            'limit_up_count': lu_count,
            'prev_limit_up': prev_lu,
        }
        
        return result
    
    def calculate_ndw(self, narrative: str, nis_data: Dict, 
                       edi_data: Dict, market_data: Dict) -> Dict:
        """
        计算 NDW (叙事断裂预警)
        
        NDW = 0.35×F1 + 0.25×F2 + 0.25×F3 + 0.15×F4
        """
        # F1: 叙事-价格背离 (热度还在但股价不涨了)
        # 如果 NIS 高但涨停数少，说明背离
        nis = nis_data.get('nis', 0)
        lu_count = edi_data.get('limit_up_count', 0)
        
        if nis > 0.5 and lu_count == 0:
            f1 = 0.8  # 高热度但无涨停 = 背离
        elif nis > 0.3 and lu_count == 0:
            f1 = 0.5
        else:
            f1 = 0.1
        
        # F2: 传播速度衰减
        nv = nis_data.get('nv', 0)
        yesterday = (datetime.strptime(self.trade_date, '%Y%m%d') - timedelta(days=1)).strftime('%Y%m%d')
        cached = self.cache.get_cached_data(f'nis_{narrative}', yesterday)
        prev_nv = 0
        if cached is not None and not cached.empty:
            prev_nv = cached.iloc[0].get('nv', 0)
        
        if prev_nv > 0 and nv < prev_nv:
            f2 = min(1.0, (prev_nv - nv) / prev_nv)
        else:
            f2 = 0.0
        
        # F3: 情感逆转 (NEI 下降)
        nei = nis_data.get('nei', 0.5)
        prev_nei = 0.5
        if cached is not None and not cached.empty:
            prev_nei = cached.iloc[0].get('nei', 0.5)
        
        if nei < prev_nei - 0.1:
            f3 = min(1.0, (prev_nei - nei) * 2)
        else:
            f3 = 0.0
        
        # F4: 持续性中断
        np_days = nis_data.get('np_days', 0)
        if np_days >= 5:
            f4 = 0.0  # 持续性好
        elif np_days >= 3:
            f4 = 0.2
        elif np_days >= 1:
            f4 = 0.5
        else:
            f4 = 0.8
        
        # 炸板率修正
        limit_up_fail = market_data.get('limit_up_fail', pd.DataFrame())
        ban_rate_adj = 0
        if not limit_up_fail.empty and lu_count > 0:
            # 该叙事的炸板数
            keywords = NARRATIVE_KNOWLEDGE.get(narrative, {}).get('keywords', [])
            fail_count = 0
            for _, row in limit_up_fail.iterrows():
                name = str(row.get('名称', ''))
                for kw in keywords:
                    if kw in name:
                        fail_count += 1
                        break
            if fail_count > 0:
                ban_rate_adj = min(0.3, fail_count * 0.15)
        
        ndw = 0.35 * f1 + 0.25 * f2 + 0.25 * f3 + 0.15 * f4 + ban_rate_adj
        ndw = min(1.0, ndw)
        
        # NDW 等级
        if ndw < 0.2:
            level = '🟢绿色'
        elif ndw < 0.4:
            level = '🔵蓝色预警'
        elif ndw < 0.6:
            level = '🟡黄色预警'
        elif ndw < 0.8:
            level = '🟠橙色预警'
        else:
            level = '🔴红色预警'
        
        result = {
            'ndw': round(ndw, 4),
            'level': level,
            'f1_divergence': round(f1, 4),
            'f2_decay': round(f2, 4),
            'f3_reversal': round(f3, 4),
            'f4_break': round(f4, 4),
            'ban_rate_adj': round(ban_rate_adj, 4),
        }
        
        return result
    
    def calculate_signal_score(self, nis_data: Dict, edi_data: Dict, 
                                ndw_data: Dict, cycle_data: Dict) -> Dict:
        """
        计算综合信号评分
        
        SignalScore = NIS × EDI × (1 - NDW) × M周期
        """
        nis = nis_data.get('nis', 0)
        edi = edi_data.get('edi', 0)
        ndw = ndw_data.get('ndw', 0)
        factor = cycle_data.get('factor', 0.8)
        
        score = nis * edi * (1 - ndw) * factor
        
        # 信号等级
        if score > 0.5:
            level = '⭐⭐⭐ 一级强信号'
        elif score > 0.3:
            level = '⭐⭐ 一级标准信号'
        elif score > 0.15:
            level = '⭐ 二级信号'
        elif score > 0.05:
            level = '观望信号'
        else:
            level = '无信号'
        
        # 建议仓位
        cycle = cycle_data.get('cycle', '混沌期')
        position_matrix = {
            '启动期': {0.5: 40, 0.3: 35, 0.15: 20},
            '发酵期': {0.5: 60, 0.3: 50, 0.15: 30},
            '高潮期': {0.5: 30, 0.3: 20, 0.15: 10},
            '混沌期': {0.5: 20, 0.3: 10, 0.15: 5},
        }
        
        position_pct = 0
        if cycle in position_matrix:
            if score >= 0.5:
                position_pct = position_matrix[cycle][0.5]
            elif score >= 0.3:
                position_pct = position_matrix[cycle][0.3]
            elif score >= 0.15:
                position_pct = position_matrix[cycle][0.15]
        
        # 操作建议
        if cycle in ['退潮期', '冰点期']:
            action = '不操作'
            position_pct = 0
        elif score >= 0.3:
            action = '买入'
        elif score >= 0.15:
            action = '小仓参与'
        else:
            action = '观望'
        
        result = {
            'signal_score': round(score, 4),
            'signal_level': level,
            'position_pct': position_pct,
            'action': action,
        }
        
        return result
    
    # ==================== 主运行方法 ====================
    
    def run_full_analysis(self) -> Dict:
        """
        运行完整的叙事数据分析
        
        Returns:
            {
                'market_cycle': {...},
                'narratives': {
                    '叙事名': {
                        'nis': {...}, 'edi': {...}, 'ndw': {...}, 
                        'signal': {...}, 'stocks': [...]
                    }
                },
                'timestamp': str
            }
        """
        print("=" * 60)
        print("🎯 叙事数据引擎 v2.0 — 全量分析")
        print(f"📅 {self.trade_date}  ⏰ {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 60)
        
        # 1. 采集数据
        market_data = self.collect_market_heat()
        
        # 2. 叙事发现（从新闻流挖掘潜在叙事+统计命中数）
        discoveries = self.discover_narratives_from_news(market_data)
        
        # 3. 市场周期
        cycle_data = self.calculate_market_cycle(market_data)
        
        # 4. 叙事匹配
        narrative_matches = self.match_stocks_to_narratives(market_data)
        
        # 5. 逐叙事计算指标
        print("\n📊 计算叙事指标...")
        narratives_result = {}
        
        for narr_name, match_data in narrative_matches.items():
            # 跳过完全无热度的叙事
            if (len(match_data['limit_up_stocks']) == 0 and 
                len(match_data['hot_stocks']) == 0):
                continue
            
            # 计算各指标
            nis_data = self.calculate_nis(narr_name, match_data, market_data)
            edi_data = self.calculate_edi(narr_name, match_data, market_data, cycle_data)
            ndw_data = self.calculate_ndw(narr_name, nis_data, edi_data, market_data)
            signal_data = self.calculate_signal_score(nis_data, edi_data, ndw_data, cycle_data)
            
            narratives_result[narr_name] = {
                'nis': nis_data,
                'edi': edi_data,
                'ndw': ndw_data,
                'signal': signal_data,
                'stocks': match_data['limit_up_stocks'],
                'hot_stocks': match_data['hot_stocks'],
                'concept_match': match_data['concept_match'],
            }
            
            # 持久化每个叙事的指标（用于跨日对比）
            nis_df = pd.DataFrame([nis_data])
            self.cache.save_cached_data(f'nis_{narr_name}', self.trade_date, nis_df, expire_hours=720)
            edi_df = pd.DataFrame([edi_data])
            self.cache.save_cached_data(f'edi_{narr_name}', self.trade_date, edi_df, expire_hours=720)
            
            # 输出
            score = signal_data['signal_score']
            level = signal_data['signal_level']
            ndw_level = ndw_data['level']
            action = signal_data['action']
            
            print(f"\n  {'━' * 50}")
            print(f"  📌 {narr_name}")
            print(f"     NIS={nis_data['nis']:.3f} (NV={nis_data['nv']:.2f} NP={nis_data['np_days']}天 NEI={nis_data['nei']:.2f})")
            print(f"     EDI={edi_data['edi']:.3f} (速度={edi_data['speed']:.2f} 范围={edi_data['scope']:.2f} 深度={edi_data['depth']:.2f})")
            print(f"     NDW={ndw_data['ndw']:.3f} {ndw_level}")
            print(f"     Signal={score:.4f} {level} → {action} (仓位{signal_data['position_pct']}%)")
            if match_data['limit_up_stocks']:
                stocks_str = ', '.join(f"{s['name']}" for s in match_data['limit_up_stocks'][:5])
                print(f"     涨停: {stocks_str}")
        
        # 5. 保存完整结果
        result = {
            'market_cycle': cycle_data,
            'narratives': narratives_result,
            'timestamp': datetime.now().isoformat(),
            'trade_date': self.trade_date,
        }
        
        # 保存汇总到缓存
        summary_rows = []
        for narr, data in narratives_result.items():
            summary_rows.append({
                'narrative': narr,
                'nis': data['nis']['nis'],
                'edi': data['edi']['edi'],
                'ndw': data['ndw']['ndw'],
                'ndw_level': data['ndw']['level'],
                'signal_score': data['signal']['signal_score'],
                'signal_level': data['signal']['signal_level'],
                'action': data['signal']['action'],
                'position_pct': data['signal']['position_pct'],
                'limit_up_count': data['nis']['limit_up_count'],
                'cycle': cycle_data['cycle'],
            })
        
        if summary_rows:
            summary_df = pd.DataFrame(summary_rows)
            self.cache.save_cached_data('engine_summary', self.trade_date, summary_df, expire_hours=720)
        
        # 输出总结
        print("\n" + "=" * 60)
        print("📋 分析汇总")
        print(f"  市场周期: {cycle_data['cycle']}")
        print(f"  活跃叙事: {len(narratives_result)} 个")
        
        active = [(n, d['signal']['signal_score']) for n, d in narratives_result.items() if d['signal']['signal_score'] > 0.05]
        active.sort(key=lambda x: x[1], reverse=True)
        
        if active:
            print(f"  信号排名:")
            for name, score in active[:5]:
                data = narratives_result[name]
                print(f"    {data['signal']['signal_level']} {name}: Score={score:.4f} → {data['signal']['action']}")
        else:
            print("  无明确交易信号")
        
        print("=" * 60)
        
        return result


# ==================== CLI ====================

def main():
    engine = NarrativeDataEngine()
    result = engine.run_full_analysis()
    
    # 尝试推送
    try:
        from notifier import Notifier
        notifier = Notifier()
        if notifier.has_any_channel:
            active = []
            for narr, data in result['narratives'].items():
                if data['signal']['signal_score'] > 0.05:
                    active.append(f"• <b>{narr}</b> Signal={data['signal']['signal_score']:.3f} {data['signal']['action']}\n"
                                 f"  NIS={data['nis']['nis']:.2f} EDI={data['edi']['edi']:.2f} NDW={data['ndw']['ndw']:.2f} {data['ndw']['level']}")
            
            if active:
                content = f"市场: {result['market_cycle']['cycle']}\n\n" + "\n\n".join(active)
                notifier.send("📊 叙事引擎分析", content, level="info")
    except:
        pass
    
    return result


if __name__ == "__main__":
    main()
