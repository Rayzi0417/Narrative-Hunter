# -*- coding: utf-8 -*-
"""
龙头识别算法模块
================
识别每个叙事中的龙头股（领涨标的）

龙头评分维度:
1. 首封时间 (30%): 首次封涨停的时间越早越好
   - 09:30-09:45: 100分（一字板/秒板）
   - 09:45-10:00: 80分
   - 10:00-10:30: 60分
   - 10:30-11:30: 40分
   - 13:00-14:30: 20分
   - 14:30-15:00: 10分

2. 封成比 (25%): 封单金额/流通市值
   - >10%: 100分（超强封单）
   - 5-10%: 80分
   - 2-5%: 60分
   - 1-2%: 40分
   - <1%: 20分

3. 连板数 (25%): 连续涨停板天数
   - ≥5板: 100分
   - 4板: 80分
   - 3板: 60分
   - 2板: 40分
   - 首板: 20分

4. 板块地位 (10%): 在叙事中的影响力
   - 板块龙一: 100分
   - 板块龙二: 70分
   - 跟风股: 30分

5. 市值适配度 (10%): 适合短线的流通市值
   - 50-200亿: 100分（最佳）
   - 200-500亿: 80分
   - 30-50亿: 70分
   - 500亿+: 50分
   - <30亿: 40分

龙头确认条件:
- 龙头评分 > 70
- 连板数 ≥ 2 或 首封时间在10:00前
- 所属叙事处于启动期/发酵期
"""

import sys
import os
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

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


@dataclass
class LeaderScore:
    """龙头评分结果"""
    code: str = ""
    name: str = ""
    narrative: str = ""
    
    # 各维度得分 (0-100)
    first_seal_score: float = 0.0    # 首封时间得分
    seal_ratio_score: float = 0.0    # 封成比得分
    consecutive_score: float = 0.0   # 连板数得分
    sector_rank_score: float = 0.0   # 板块地位得分
    market_cap_score: float = 0.0    # 市值适配度得分
    
    # 原始数据
    first_seal_time: str = ""        # 首封时间
    seal_amount: float = 0.0         # 封单金额（万）
    seal_ratio: float = 0.0          # 封成比(%)
    consecutive_days: int = 0        # 连板天数
    market_cap: float = 0.0          # 流通市值（亿）
    change_pct: float = 0.0          # 涨跌幅
    turnover: float = 0.0            # 成交额（万）
    
    # 综合评分
    total_score: float = 0.0
    is_leader: bool = False
    rank: int = 0                    # 在叙事中的排名
    
    @property
    def label(self) -> str:
        if self.rank == 1:
            return '🏆龙一'
        elif self.rank == 2:
            return '🥈龙二'
        elif self.rank == 3:
            return '🥉龙三'
        elif self.is_leader:
            return '⭐龙头'
        return ''
    
    def summary(self) -> str:
        return (f"{self.label} {self.name}({self.code}) "
                f"总分={self.total_score:.0f} "
                f"[首封={self.first_seal_score:.0f} 封比={self.seal_ratio_score:.0f} "
                f"连板={self.consecutive_score:.0f} 地位={self.sector_rank_score:.0f} "
                f"市值={self.market_cap_score:.0f}]")


class LeaderDetector:
    """
    龙头识别器
    
    输入：某个叙事的涨停股列表
    输出：龙头评分排名
    """
    
    # 权重配置
    WEIGHTS = {
        'first_seal': 0.30,    # 首封时间
        'seal_ratio': 0.25,    # 封成比
        'consecutive': 0.25,   # 连板数
        'sector_rank': 0.10,   # 板块地位
        'market_cap': 0.10,    # 市值适配度
    }
    
    # 龙头确认阈值
    LEADER_THRESHOLD = 60
    
    def __init__(self):
        self.cache = get_cache()
        self.trade_date = datetime.now().strftime('%Y%m%d')
    
    def score_first_seal_time(self, seal_time: str) -> float:
        """
        首封时间评分
        
        Args:
            seal_time: 首封时间字符串 (HH:MM:SS 或 HH:MM)
        """
        if not seal_time or seal_time == 'N/A':
            return 20  # 无数据默认低分
        
        try:
            # 解析时间
            parts = seal_time.split(':')
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
            time_minutes = hour * 60 + minute
            
            # 评分区间
            if time_minutes <= 9 * 60 + 35:    # 09:35前（秒板）
                return 100
            elif time_minutes <= 9 * 60 + 45:  # 09:45前
                return 90
            elif time_minutes <= 10 * 60:       # 10:00前
                return 80
            elif time_minutes <= 10 * 60 + 30:  # 10:30前
                return 60
            elif time_minutes <= 11 * 60 + 30:  # 11:30前
                return 40
            elif time_minutes <= 14 * 60 + 30:  # 14:30前
                return 20
            else:                                # 14:30后
                return 10
        except:
            return 20
    
    def score_seal_ratio(self, seal_ratio: float) -> float:
        """
        封成比评分
        
        Args:
            seal_ratio: 封单金额/流通市值 (%)
        """
        if seal_ratio >= 10:
            return 100
        elif seal_ratio >= 5:
            return 80
        elif seal_ratio >= 2:
            return 60
        elif seal_ratio >= 1:
            return 40
        else:
            return 20
    
    def score_consecutive(self, days: int) -> float:
        """
        连板数评分
        
        Args:
            days: 连续涨停天数
        """
        if days >= 5:
            return 100
        elif days == 4:
            return 80
        elif days == 3:
            return 60
        elif days == 2:
            return 40
        else:
            return 20
    
    def score_market_cap(self, market_cap_yi: float) -> float:
        """
        市值适配度评分
        
        Args:
            market_cap_yi: 流通市值（亿元）
        """
        if 50 <= market_cap_yi <= 200:
            return 100  # 最佳区间
        elif 200 < market_cap_yi <= 500:
            return 80
        elif 30 <= market_cap_yi < 50:
            return 70
        elif market_cap_yi > 500:
            return 50
        else:
            return 40  # <30亿太小
    
    def detect_leaders(self, narrative: str, 
                        stocks: List[Dict],
                        limit_up_df: pd.DataFrame = None) -> List[LeaderScore]:
        """
        识别叙事中的龙头股
        
        Args:
            narrative: 叙事名称
            stocks: 相关股票列表 [{'code', 'name', 'continuous', ...}]
            limit_up_df: 涨停池原始数据
            
        Returns:
            龙头评分列表（按总分降序）
        """
        scores = []
        
        for stock in stocks:
            score = LeaderScore(
                code=stock.get('code', ''),
                name=stock.get('name', ''),
                narrative=narrative,
                consecutive_days=int(stock.get('continuous', stock.get('连板数', 1)))
            )
            
            # 从涨停池获取详细数据
            if limit_up_df is not None and not limit_up_df.empty:
                stock_row = self._find_stock_in_df(score.code, score.name, limit_up_df)
                if stock_row is not None:
                    # 首封时间
                    for col in ['首次封板时间', '涨停时间', '最终涨停时间']:
                        if col in stock_row.index:
                            score.first_seal_time = str(stock_row[col])
                            break
                    
                    # 封单金额
                    for col in ['封单金额', '封单资金']:
                        if col in stock_row.index:
                            val = stock_row[col]
                            if pd.notna(val):
                                score.seal_amount = float(val) / 10000  # 转万
                            break
                    
                    # 流通市值
                    for col in ['流通市值', '流通市值(元)']:
                        if col in stock_row.index:
                            val = stock_row[col]
                            if pd.notna(val):
                                score.market_cap = float(val) / 1e8  # 转亿
                            break
                    
                    # 成交额
                    for col in ['成交额', '成交额(元)']:
                        if col in stock_row.index:
                            val = stock_row[col]
                            if pd.notna(val):
                                score.turnover = float(val) / 10000  # 转万
                            break
                    
                    # 涨跌幅
                    for col in ['涨跌幅', '涨幅']:
                        if col in stock_row.index:
                            val = stock_row[col]
                            if pd.notna(val):
                                score.change_pct = float(val)
                            break
                    
                    # 连板数
                    for col in ['连板数', '涨停统计', '连续涨停天数']:
                        if col in stock_row.index:
                            val = stock_row[col]
                            if pd.notna(val):
                                try:
                                    # 处理 "3天2板" 这种格式
                                    val_str = str(val)
                                    if '天' in val_str and '板' in val_str:
                                        score.consecutive_days = int(val_str.split('天')[0])
                                    else:
                                        score.consecutive_days = int(float(val))
                                except:
                                    pass
                            break
            
            # 计算封成比
            if score.market_cap > 0 and score.seal_amount > 0:
                score.seal_ratio = score.seal_amount / (score.market_cap * 10000) * 100
            
            # 各维度评分
            score.first_seal_score = self.score_first_seal_time(score.first_seal_time)
            score.seal_ratio_score = self.score_seal_ratio(score.seal_ratio)
            score.consecutive_score = self.score_consecutive(score.consecutive_days)
            score.market_cap_score = self.score_market_cap(score.market_cap)
            
            scores.append(score)
        
        # 板块地位评分（基于排名）
        # 先按连板+首封排序确定初始地位
        scores.sort(key=lambda s: (s.consecutive_days, s.first_seal_score), reverse=True)
        for i, s in enumerate(scores):
            if i == 0:
                s.sector_rank_score = 100
            elif i == 1:
                s.sector_rank_score = 70
            elif i == 2:
                s.sector_rank_score = 50
            else:
                s.sector_rank_score = 30
        
        # 计算综合评分
        for s in scores:
            s.total_score = (
                self.WEIGHTS['first_seal'] * s.first_seal_score +
                self.WEIGHTS['seal_ratio'] * s.seal_ratio_score +
                self.WEIGHTS['consecutive'] * s.consecutive_score +
                self.WEIGHTS['sector_rank'] * s.sector_rank_score +
                self.WEIGHTS['market_cap'] * s.market_cap_score
            )
            s.is_leader = s.total_score >= self.LEADER_THRESHOLD
        
        # 最终排序
        scores.sort(key=lambda s: s.total_score, reverse=True)
        for i, s in enumerate(scores):
            s.rank = i + 1
        
        return scores
    
    def _find_stock_in_df(self, code: str, name: str, df: pd.DataFrame):
        """在DataFrame中查找股票"""
        if df.empty:
            return None
        
        # 按代码查找
        for col in ['代码', '股票代码']:
            if col in df.columns:
                mask = df[col].astype(str).str.contains(str(code).replace('.', ''), na=False)
                if mask.any():
                    return df[mask].iloc[0]
        
        # 按名称查找
        for col in ['名称', '股票名称']:
            if col in df.columns:
                mask = df[col].str.contains(name, na=False)
                if mask.any():
                    return df[mask].iloc[0]
        
        return None
    
    def detect_leaders_for_all_narratives(self, 
                                           narratives: Dict[str, List[Dict]],
                                           limit_up_df: pd.DataFrame = None) -> Dict[str, List[LeaderScore]]:
        """
        为所有叙事识别龙头
        
        Args:
            narratives: {叙事名: [股票列表]}
            limit_up_df: 涨停池数据
            
        Returns:
            {叙事名: [龙头评分列表]}
        """
        all_leaders = {}
        
        print("🏆 龙头识别")
        print("─" * 50)
        
        for narrative, stocks in narratives.items():
            if len(stocks) < 1:
                continue
            
            leaders = self.detect_leaders(narrative, stocks, limit_up_df)
            all_leaders[narrative] = leaders
            
            # 显示结果
            top_leaders = [l for l in leaders if l.is_leader]
            if top_leaders:
                print(f"\n  📌 [{narrative}] 龙头:")
                for l in top_leaders[:3]:
                    print(f"    {l.summary()}")
            else:
                print(f"\n  📌 [{narrative}] 暂无确认龙头 (最高分: {leaders[0].total_score:.0f})" if leaders else f"\n  📌 [{narrative}] 无数据")
        
        return all_leaders


# ==================== 测试 ====================

def test_leader_detector():
    """测试龙头识别"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import network_config
    
    detector = LeaderDetector()
    
    print("=" * 60)
    print("🏆 龙头识别算法测试")
    print("=" * 60)
    
    # 获取涨停池数据
    try:
        limit_up_df = ak.stock_zt_pool_em(date=detector.trade_date)
        print(f"获取到 {len(limit_up_df)} 只涨停股")
        print(f"列名: {list(limit_up_df.columns)}")
    except Exception as e:
        print(f"获取涨停池失败: {e}")
        limit_up_df = pd.DataFrame()
    
    # 模拟叙事数据
    test_narratives = {
        'AI算力': [
            {'code': '688256', 'name': '寒武纪', 'continuous': 3},
            {'code': '688041', 'name': '海光信息', 'continuous': 2},
            {'code': '603019', 'name': '中科曙光', 'continuous': 1},
        ],
        '人形机器人': [
            {'code': '002747', 'name': '埃斯顿', 'continuous': 2},
            {'code': '300124', 'name': '汇川技术', 'continuous': 1},
        ]
    }
    
    results = detector.detect_leaders_for_all_narratives(test_narratives, limit_up_df)
    
    print(f"\n\n识别完成，共分析 {len(results)} 个叙事")


if __name__ == "__main__":
    test_leader_detector()
