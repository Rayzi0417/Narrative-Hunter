# -*- coding: utf-8 -*-
"""
SIRS-V 病毒传播模型引擎
============================
基于 Gemini 研究报告的量化实现

β (感染率) = 新闻热度 + 雪球关注 + 百度热搜
γ (康复率) = 龙虎榜卖出占比 + 负面情绪词频
R0 = β / γ  (基本再生数)

阶段判断:
- 潜伏期: I 低, dI/dt > 0
- 早期扩散: I 上升, R0 > 1 ★买入★
- 爆发期: I 高, dI/dt 减缓
- 休眠期: I 下降但 D(锁仓) 高
- 衰退期: γ > β, 资金离场
"""

import sys
import io

# 安全设置 UTF-8
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
elif hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import warnings
warnings.filterwarnings('ignore')


# ==================== 数据类定义 ====================

@dataclass
class SIRSVMetrics:
    """SIRS-V 模型指标"""
    beta: float           # 感染率
    gamma: float          # 康复率
    R0: float             # 基本再生数
    I_current: float      # 当前感染规模 (热度)
    dI_dt: float          # 感染速度 (热度变化率)
    stage: str            # 阶段名称
    action: str           # 建议操作
    description: str      # 阶段描述
    confidence: float     # 置信度
    
    # 详细数据
    news_heat: float = 0  # 新闻热度分
    social_heat: float = 0  # 社交热度分 (雪球)
    search_heat: float = 0  # 搜索热度分 (百度)
    lhb_sell_ratio: float = 0  # 龙虎榜卖出比例
    sentiment_score: float = 0  # 情绪得分


# ==================== 热度数据获取 ====================

def get_xueqiu_heat(stock_codes: List[str] = None) -> Dict[str, float]:
    """
    获取雪球热度数据
    
    返回: {股票代码: 关注度}
    """
    heat_map = {}
    
    try:
        # 获取雪球关注热度
        df = ak.stock_hot_follow_xq(symbol='最热门')
        if df is not None and len(df) > 0:
            for _, row in df.iterrows():
                code = row['股票代码'].replace('SH', '').replace('SZ', '')
                heat_map[code] = float(row['关注'])
        print(f"   ✓ 雪球关注数据: {len(heat_map)} 只股票")
    except Exception as e:
        print(f"   ⚠️ 雪球数据获取失败: {e}")
    
    return heat_map


def get_xueqiu_discussion_heat() -> Dict[str, float]:
    """
    获取雪球讨论热度
    
    返回: {股票代码: 讨论数}
    """
    heat_map = {}
    
    try:
        df = ak.stock_hot_tweet_xq(symbol='本周新增')
        if df is not None and len(df) > 0:
            for _, row in df.iterrows():
                code = row['股票代码'].replace('SH', '').replace('SZ', '')
                heat_map[code] = float(row['关注'])  # 这里的关注实际是讨论数
        print(f"   ✓ 雪球讨论数据: {len(heat_map)} 只股票")
    except Exception as e:
        print(f"   ⚠️ 雪球讨论数据获取失败: {e}")
    
    return heat_map


def get_eastmoney_hot_rank() -> Dict[str, Dict]:
    """
    获取东方财富人气榜数据
    
    返回: {股票代码: {排名, 涨跌幅, 最新价}}
    """
    hot_map = {}
    
    try:
        df = ak.stock_hot_rank_em()
        if df is not None and len(df) > 0:
            df.columns = ['排名', '代码', '名称', '最新价', '涨跌额', '涨跌幅']
            for _, row in df.iterrows():
                hot_map[row['代码']] = {
                    'rank': int(row['排名']),
                    'change_pct': float(row['涨跌幅']) if pd.notna(row['涨跌幅']) else 0,
                    'price': float(row['最新价']) if pd.notna(row['最新价']) else 0,
                    'name': row['名称']
                }
        print(f"   ✓ 东财人气榜: {len(hot_map)} 只股票")
    except Exception as e:
        print(f"   ⚠️ 东财人气榜获取失败: {e}")
    
    return hot_map


# ==================== 龙虎榜数据获取 ====================

def get_lhb_data(date: str = None) -> pd.DataFrame:
    """
    获取龙虎榜详情数据
    
    返回: DataFrame with 龙虎榜买卖数据
    """
    if date is None:
        date = datetime.now().strftime('%Y%m%d')
    
    try:
        df = ak.stock_lhb_detail_em(start_date=date, end_date=date)
        if df is not None and len(df) > 0:
            print(f"   ✓ 龙虎榜数据: {len(df)} 条记录")
            return df
    except Exception as e:
        print(f"   ⚠️ 龙虎榜数据获取失败: {e}")
    
    return pd.DataFrame()


def get_lhb_trader_stats() -> Dict[str, Dict]:
    """
    获取龙虎榜游资/机构统计
    
    返回: {营业部名称: {买入额, 卖出额, 买卖比}}
    """
    trader_map = {}
    
    try:
        df = ak.stock_lhb_traderstatistic_em(symbol='近一月')
        if df is not None and len(df) > 0:
            for _, row in df.iterrows():
                name = row['营业部名称']
                buy = float(row['买入额']) if pd.notna(row['买入额']) else 0
                sell = float(row['卖出额']) if pd.notna(row['卖出额']) else 0
                trader_map[name] = {
                    'buy': buy,
                    'sell': sell,
                    'ratio': buy / sell if sell > 0 else 10,  # 买卖比
                    'total': float(row['龙虎榜成交金额']) if pd.notna(row['龙虎榜成交金额']) else 0
                }
        print(f"   ✓ 游资统计: {len(trader_map)} 个席位")
    except Exception as e:
        print(f"   ⚠️ 游资统计获取失败: {e}")
    
    return trader_map


def calculate_lhb_sell_pressure(stock_code: str, lhb_df: pd.DataFrame) -> float:
    """
    计算个股的龙虎榜卖出压力
    
    返回: 0-1 之间的卖出压力系数
    """
    if lhb_df.empty:
        return 0.3  # 默认值
    
    # 查找该股票的龙虎榜记录
    stock_data = lhb_df[lhb_df['代码'] == stock_code]
    
    if stock_data.empty:
        return 0.3  # 未上榜，默认较低卖压
    
    # 计算卖出占比
    total_buy = stock_data['龙虎榜买入额'].sum()
    total_sell = stock_data['龙虎榜卖出额'].sum()
    
    if total_buy + total_sell > 0:
        sell_ratio = total_sell / (total_buy + total_sell)
        return min(sell_ratio, 1.0)
    
    return 0.3


# ==================== SIRS-V 核心计算 ====================

def calculate_beta(news_count: int, 
                   stock_codes: List[str],
                   xueqiu_heat: Dict[str, float],
                   em_hot_rank: Dict[str, Dict]) -> Tuple[float, Dict]:
    """
    计算感染率 β
    
    β = w1 * news_heat + w2 * social_heat + w3 * search_heat
    
    返回: (beta_value, detail_dict)
    """
    # 权重配置
    W_NEWS = 0.4    # 新闻热度权重
    W_SOCIAL = 0.4  # 社交热度权重
    W_RANK = 0.2    # 人气排名权重
    
    # 1. 新闻热度 (归一化到 0-1)
    news_heat = min(news_count / 10, 1.0)  # 10条新闻满分
    
    # 2. 社交热度 (雪球关注)
    social_heat = 0
    if xueqiu_heat and stock_codes:
        total_follow = sum(xueqiu_heat.get(c, 0) for c in stock_codes)
        # 归一化: 100万关注满分
        social_heat = min(total_follow / 1_000_000, 1.0)
    
    # 3. 人气排名热度
    rank_heat = 0
    if em_hot_rank and stock_codes:
        ranks = [em_hot_rank.get(c, {}).get('rank', 1000) for c in stock_codes]
        valid_ranks = [r for r in ranks if r < 500]
        if valid_ranks:
            avg_rank = sum(valid_ranks) / len(valid_ranks)
            # 排名越靠前，热度越高
            rank_heat = max(0, (100 - avg_rank) / 100)
    
    # 计算 β
    beta = W_NEWS * news_heat + W_SOCIAL * social_heat + W_RANK * rank_heat
    
    detail = {
        'news_heat': news_heat,
        'social_heat': social_heat,
        'rank_heat': rank_heat,
        'weights': {'news': W_NEWS, 'social': W_SOCIAL, 'rank': W_RANK}
    }
    
    return beta, detail


def calculate_gamma(stock_codes: List[str],
                    lhb_df: pd.DataFrame,
                    avg_change_pct: float) -> Tuple[float, Dict]:
    """
    计算康复率 γ
    
    γ = w1 * lhb_sell_ratio + w2 * profit_taking_pressure
    
    返回: (gamma_value, detail_dict)
    """
    # 权重配置
    W_LHB = 0.5     # 龙虎榜卖压权重
    W_PROFIT = 0.5  # 获利盘压力权重
    
    # 1. 龙虎榜卖出压力
    lhb_sell = 0
    if not lhb_df.empty and stock_codes:
        sell_pressures = [calculate_lhb_sell_pressure(c, lhb_df) for c in stock_codes]
        if sell_pressures:
            lhb_sell = sum(sell_pressures) / len(sell_pressures)
    
    # 2. 获利盘压力 (涨幅越大，抛压越大)
    profit_pressure = 0
    if avg_change_pct > 5:
        profit_pressure = min((avg_change_pct - 5) / 20, 1.0)  # 5%以上开始有抛压
    elif avg_change_pct > 15:
        profit_pressure = 0.8  # 高位强抛压
    elif avg_change_pct > 25:
        profit_pressure = 1.0  # 极端抛压
    
    # 计算 γ (最低 0.1，防止除零)
    gamma = max(0.1, W_LHB * lhb_sell + W_PROFIT * profit_pressure)
    
    detail = {
        'lhb_sell_ratio': lhb_sell,
        'profit_pressure': profit_pressure,
        'weights': {'lhb': W_LHB, 'profit': W_PROFIT}
    }
    
    return gamma, detail


def determine_sirs_v_stage(beta: float, gamma: float, 
                            news_count: int, avg_change: float) -> Dict:
    """
    根据 β, γ, R0 判断 SIRS-V 阶段
    
    返回阶段详情
    """
    R0 = beta / gamma if gamma > 0 else 10
    
    # 估算当前感染规模 I (用涨幅代理)
    I_current = min(avg_change / 20, 1.0) if avg_change > 0 else 0.1
    
    # 估算感染速度 dI/dt (用 R0 和 I 估算)
    dI_dt = (R0 - 1) * I_current * 0.1  # 简化的 SIR 微分
    
    # 阶段判断逻辑
    if news_count <= 2 and avg_change < 2:
        stage = '潜伏期'
        action = '🟡 观察'
        desc = f'叙事萌芽 | β={beta:.2f}, γ={gamma:.2f}, R0={R0:.1f} | 等待催化剂'
        position = 0.15  # 钟形曲线位置
        
    elif R0 > 1.5 and avg_change < 8 and news_count >= 2:
        stage = '早期扩散'
        action = '✅ 买入'
        desc = f'传播加速 | β={beta:.2f} > γ={gamma:.2f}, R0={R0:.1f} | 最佳买点！'
        position = 0.35
        
    elif avg_change >= 8 and avg_change < 20 and R0 > 1:
        stage = '爆发期'
        action = '⚠️ 持有/减仓'
        desc = f'全面爆发 | I={I_current:.1%}, dI/dt正在减缓 | 注意止盈'
        position = 0.65
        
    elif avg_change >= 20 or (R0 < 1 and avg_change > 10):
        stage = '爆发顶部'
        action = '🔴 卖出'
        desc = f'见顶信号 | γ={gamma:.2f}追上β={beta:.2f} | 立即止盈！'
        position = 0.85
        
    elif news_count >= 3 and avg_change < 5 and avg_change > -3:
        stage = '休眠期'
        action = '🔵 等待二波'
        desc = f'缩量横盘 | 筹码锁定中 | 关注新催化剂'
        position = 0.90
        
    else:
        stage = '衰退期'
        action = '⚫ 回避'
        desc = f'资金离场 | R0={R0:.1f}<1 | 等待下一个叙事'
        position = 0.95
    
    return {
        'stage': stage,
        'action': action,
        'description': desc,
        'position': position,  # 在钟形曲线上的位置 (0-1)
        'R0': R0,
        'I_current': I_current,
        'dI_dt': dI_dt
    }


# ==================== 主计算函数 ====================

def calculate_sirs_v_metrics(narrative_name: str,
                              news_count: int,
                              candidate_stocks: List[Dict],
                              verbose: bool = True) -> SIRSVMetrics:
    """
    计算完整的 SIRS-V 指标
    
    参数:
        narrative_name: 叙事名称
        news_count: 相关新闻数量
        candidate_stocks: 候选股票列表 [{code, name, change_pct, price}]
        verbose: 是否打印详情
    
    返回: SIRSVMetrics 对象
    """
    if verbose:
        print(f"\n   📊 计算 SIRS-V 指标: {narrative_name}")
    
    # 提取股票代码
    stock_codes = [s.get('code', '') for s in candidate_stocks if s.get('code')]
    
    # 计算平均涨幅
    changes = [s.get('change_pct', 0) for s in candidate_stocks if isinstance(s.get('change_pct'), (int, float))]
    avg_change = sum(changes) / len(changes) if changes else 0
    
    # 获取外部数据
    if verbose:
        print("   获取热度数据...")
    
    xueqiu_heat = get_xueqiu_heat()
    em_hot_rank = get_eastmoney_hot_rank()
    lhb_df = get_lhb_data()
    
    # 计算 β (感染率)
    beta, beta_detail = calculate_beta(
        news_count=news_count,
        stock_codes=stock_codes,
        xueqiu_heat=xueqiu_heat,
        em_hot_rank=em_hot_rank
    )
    
    # 计算 γ (康复率)
    gamma, gamma_detail = calculate_gamma(
        stock_codes=stock_codes,
        lhb_df=lhb_df,
        avg_change_pct=avg_change
    )
    
    # 判断阶段
    stage_info = determine_sirs_v_stage(
        beta=beta,
        gamma=gamma,
        news_count=news_count,
        avg_change=avg_change
    )
    
    # 计算置信度 (数据完整度)
    data_completeness = (
        (0.3 if xueqiu_heat else 0) +
        (0.3 if em_hot_rank else 0) +
        (0.2 if not lhb_df.empty else 0) +
        (0.2 if news_count > 0 else 0)
    )
    
    if verbose:
        print(f"   β(感染率) = {beta:.3f} | 新闻:{beta_detail['news_heat']:.2f}, 社交:{beta_detail['social_heat']:.2f}")
        print(f"   γ(康复率) = {gamma:.3f} | 龙虎榜卖压:{gamma_detail['lhb_sell_ratio']:.2f}, 获利盘:{gamma_detail['profit_pressure']:.2f}")
        print(f"   R0 = {stage_info['R0']:.2f} | 阶段: {stage_info['stage']} | {stage_info['action']}")
    
    return SIRSVMetrics(
        beta=beta,
        gamma=gamma,
        R0=stage_info['R0'],
        I_current=stage_info['I_current'],
        dI_dt=stage_info['dI_dt'],
        stage=stage_info['stage'],
        action=stage_info['action'],
        description=stage_info['description'],
        confidence=data_completeness,
        news_heat=beta_detail['news_heat'],
        social_heat=beta_detail['social_heat'],
        search_heat=beta_detail.get('rank_heat', 0),
        lhb_sell_ratio=gamma_detail['lhb_sell_ratio'],
        sentiment_score=1 - gamma_detail['profit_pressure']
    )


# ==================== 测试入口 ====================

if __name__ == "__main__":
    print("=" * 60)
    print("🧪 SIRS-V 引擎测试")
    print("=" * 60)
    
    # 模拟数据
    test_stocks = [
        {'code': '600519', 'name': '贵州茅台', 'change_pct': 2.5, 'price': 1800},
        {'code': '000858', 'name': '五粮液', 'change_pct': 3.2, 'price': 150},
        {'code': '002304', 'name': '洋河股份', 'change_pct': 1.8, 'price': 100},
    ]
    
    metrics = calculate_sirs_v_metrics(
        narrative_name="白酒消费复苏",
        news_count=5,
        candidate_stocks=test_stocks,
        verbose=True
    )
    
    print("\n" + "=" * 60)
    print("📊 SIRS-V 指标汇总")
    print("=" * 60)
    print(f"  β (感染率): {metrics.beta:.3f}")
    print(f"  γ (康复率): {metrics.gamma:.3f}")
    print(f"  R0 (再生数): {metrics.R0:.2f}")
    print(f"  阶段: {metrics.stage}")
    print(f"  建议: {metrics.action}")
    print(f"  描述: {metrics.description}")
    print(f"  置信度: {metrics.confidence:.0%}")
