# -*- coding: utf-8 -*-
"""
统一指标命名体系
================
整合 Gemini SIRS-V 模型 + Kimi 叙事经济学信号系统

指标映射关系：
- Gemini β (感染率) ≈ Kimi NIS × EDI
- Gemini γ (恢复率) ≈ Kimi NDW (反向)
- Gemini R0 = β/γ ≈ SignalScore 的另一种表达

统一命名采用中英文对照，保留两套系统的核心概念
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import datetime


# ==================== 枚举定义 ====================

class MarketCycle(Enum):
    """
    情绪周期六阶段（Kimi）
    对应 Gemini 状态：
    - ICE (冰点期) ≈ Dead/Dormant末期
    - START (启动期) ≈ 早期扩散
    - FERMENT (发酵期) ≈ Trending初期
    - PEAK (高潮期) ≈ Trending高峰
    - EBB (退潮期) ≈ Dormant
    - CHAOS (混沌期) ≈ 状态不明（Gemini未定义）
    """
    ICE = "冰点期"       # 连板高度2-3板，涨停<30家
    START = "启动期"     # 连板高度3-4板，涨停30-50家
    FERMENT = "发酵期"   # 连板高度5-6板，涨停50-100家
    PEAK = "高潮期"      # 连板高度7板+，涨停>100家
    EBB = "退潮期"       # 高度压缩，涨停快速减少
    CHAOS = "混沌期"     # 无主线，散乱


class SignalLevel(Enum):
    """信号等级（Kimi）"""
    STRONG = "一级信号（强）"        # SignalScore > 0.5
    STANDARD = "一级信号（标准）"    # SignalScore 0.3-0.5
    REFERENCE = "二级信号"           # SignalScore 0.15-0.3
    WATCH = "观望信号"               # SignalScore 0.05-0.15
    NO_SIGNAL = "无信号"             # SignalScore < 0.05


class RiskLevel(Enum):
    """风险等级 R1-R5（Kimi）"""
    R1 = "低风险"
    R2 = "中低风险"
    R3 = "中风险"
    R4 = "高风险"
    R5 = "极端风险"


class SIRSVStatus(Enum):
    """
    SIRS-V 状态（Gemini）
    用于第二波判断
    """
    TRENDING = "爆发态"     # β > γ, R0 > 1, 正反馈
    DORMANT = "休眠态"      # β < γ, 但 D/R 高（锁仓多）
    DEAD = "死亡态"         # μ→0, 资金彻底离场


class NDWLevel(Enum):
    """NDW 预警等级（Kimi）"""
    GREEN = "🟢绿色"        # NDW < 0.2, 叙事健康
    BLUE = "🔵蓝色预警"     # NDW 0.2-0.4, 提高警惕
    YELLOW = "🟡黄色预警"   # NDW 0.4-0.6, 开始减仓
    ORANGE = "🟠橙色预警"   # NDW 0.6-0.8, 大幅减仓
    RED = "🔴红色预警"      # NDW > 0.8, 立即清仓


# ==================== 数据类定义 ====================

@dataclass
class NarrativeMetrics:
    """
    叙事基础指标（席勒理论量化）
    
    P0/P1级可完全量化指标
    """
    # 传播速度 NV (Narrative Velocity)
    # 公式: (当期搜索指数-上期)/上期×100%
    nv: float = 0.0
    
    # 持续性天数 NP (Narrative Persistence)  
    # 搜索指数连续高于阈值的天数
    np: int = 0
    
    # 情感强度 NEI (Narrative Emotion Intensity)
    # 公式: (正面词-负面词)/总词数, 范围 [-1, 1]
    nei: float = 0.0
    
    # 叙事-价格背离度 NPD (Narrative-Price Divergence)
    # 公式: 叙事热度变化率 - 股价变化率
    npd: float = 0.0
    
    # 重复强化指数 NRI (Narrative Repetition Index)
    # 公式: Σ(各渠道出现次数×权重)/时间窗口
    nri: float = 0.0


@dataclass
class DiffusionMetrics:
    """情绪扩散指标（EDI子组件）"""
    # 扩散速度
    speed: float = 0.0
    # 扩散范围
    scope: float = 0.0
    # 扩散深度
    depth: float = 0.0
    # 散户参与比例
    retail_ratio: float = 0.0


@dataclass 
class AShareSpecificMetrics:
    """
    A股特色指标（Kimi）
    
    这些是区分 Gemini/Kimi 系统的关键
    """
    # 炸板率: 炸板家数 / (涨停家数 + 炸板家数)
    ban_rate: float = 0.0  # >50%为退潮期
    
    # 拉萨系占比: 拉萨系营业部买入金额 / 龙虎榜总买入金额
    lhasa_ratio: float = 0.0  # >40%为散户接盘信号
    
    # 连板高度: 当前最高连板数
    max_consecutive_limit: int = 0
    
    # 涨停家数
    limit_up_count: int = 0
    
    # 昨日涨停今日收益
    yesterday_limit_return: float = 0.0
    
    # 融资余额环比变化
    margin_balance_change: float = 0.0
    
    # 知名游资买入金额（万元）
    famous_trader_buy: float = 0.0


@dataclass
class SIRSVMetrics:
    """
    SIRS-V 模型参数（Gemini）
    
    用于计算 R0 和判断第二波
    """
    # β 感染率: 取决于价格动量和媒体热度
    # β = f(量价动量, 百度指数斜率, 股吧发帖速率)
    beta: float = 0.0
    
    # γ 恢复率: 获利/止损离场率
    # γ = f(换手率, 获利盘比例)
    gamma: float = 0.1
    
    # δ 锁仓转化率: 从投机者转化为坚定持有者
    # δ = f(大单净流入占比, 平均持仓时间变化)
    delta: float = 0.0
    
    # ξ 记忆遗忘/再激活率
    xi: float = 0.0
    
    # μ 主力唤醒率: 休眠筹码重新变为活跃推动力量
    mu: float = 0.0
    
    # R0 基本再生数: β / γ
    @property
    def R0(self) -> float:
        return self.beta / self.gamma if self.gamma > 0 else self.beta * 10
    
    # 当前状态
    status: SIRSVStatus = SIRSVStatus.DORMANT


@dataclass
class ResilienceMetrics:
    """
    叙事韧性度量（Gemini）
    
    NRM = ∫(情绪因子)/Max_Drawdown × 政策乘数
    """
    # 叙事半衰期 (天)
    # λ > 0.1 为强韧叙事
    half_life: float = 0.0
    
    # 最大回撤
    max_drawdown: float = 0.0
    
    # 情绪积分（热度面积）
    sentiment_integral: float = 0.0
    
    # 政策乘数 (1.0-2.0)
    policy_multiplier: float = 1.0
    
    # 韧性得分
    @property
    def resilience_score(self) -> float:
        if self.max_drawdown < 0.01:
            return self.sentiment_integral * self.policy_multiplier
        return (self.sentiment_integral / self.max_drawdown) * self.policy_multiplier


@dataclass
class SecondWaveSignal:
    """
    第二波信号（双意见模式）
    
    Gemini观点: 休眠期是第二波机会（VCP完成+倍量确认）
    Kimi观点: 退潮/混沌期应减仓观望
    """
    # VCP 完成度 (Gemini)
    vcp_complete: bool = False
    
    # 地量确认 (Gemini): 成交量 < 峰值的25%
    volume_shrink_confirmed: bool = False
    
    # 倍量触发 (Gemini): 当日成交量 > 休眠期均量 × 2
    volume_breakout: bool = False
    
    # 语义再激活 (Gemini): 关键词热度突变
    semantic_reactivation: bool = False
    
    # Gemini 建议
    gemini_recommendation: str = "观望"
    gemini_confidence: float = 0.0
    
    # Kimi 建议
    kimi_recommendation: str = "观望"
    kimi_confidence: float = 0.0
    
    # 综合建议
    final_recommendation: str = "观望"
    
    def generate_dual_opinion(self):
        """生成双意见报告"""
        gemini_score = sum([
            self.vcp_complete * 0.3,
            self.volume_shrink_confirmed * 0.2,
            self.volume_breakout * 0.3,
            self.semantic_reactivation * 0.2
        ])
        
        # Gemini: 积极看待休眠期
        if gemini_score >= 0.7:
            self.gemini_recommendation = "第二波启动，建议介入"
            self.gemini_confidence = gemini_score
        elif gemini_score >= 0.5:
            self.gemini_recommendation = "休眠蓄势中，可左侧潜伏"
            self.gemini_confidence = gemini_score
        else:
            self.gemini_recommendation = "条件未满足，继续观察"
            self.gemini_confidence = gemini_score
        
        # Kimi: 保守看待休眠期
        # (根据情绪周期判断，如果在退潮/混沌期则建议观望)
        self.kimi_recommendation = "休眠期风险较高，建议观望"
        self.kimi_confidence = 1 - gemini_score
        
        # 综合建议：取中间态度
        if gemini_score >= 0.8:
            self.final_recommendation = "可小仓位试探"
        elif gemini_score >= 0.5:
            self.final_recommendation = "密切关注，等待确认"
        else:
            self.final_recommendation = "继续观望"


@dataclass
class UnifiedSignal:
    """
    统一信号输出
    
    整合 Kimi SignalScore + Gemini R0
    """
    # ========== Kimi 核心指标 ==========
    # 叙事强度指标 NIS
    nis: float = 0.0
    
    # 情绪扩散指标 EDI
    edi: float = 0.0
    
    # 叙事断裂预警 NDW
    ndw: float = 0.0
    
    # 综合评分 SignalScore = NIS × EDI × (1-NDW) × M_cycle
    signal_score: float = 0.0
    
    # 信号等级
    signal_level: SignalLevel = SignalLevel.NO_SIGNAL
    
    # NDW 预警等级
    ndw_level: NDWLevel = NDWLevel.GREEN
    
    # ========== Gemini 核心指标 ==========
    # SIRS-V 参数
    sirs_v: SIRSVMetrics = field(default_factory=SIRSVMetrics)
    
    # 韧性度量
    resilience: ResilienceMetrics = field(default_factory=ResilienceMetrics)
    
    # ========== 情绪周期 ==========
    market_cycle: MarketCycle = MarketCycle.CHAOS
    cycle_factor: float = 0.8  # M_cycle
    
    # ========== A股特色指标 ==========
    ashare_metrics: AShareSpecificMetrics = field(default_factory=AShareSpecificMetrics)
    
    # ========== 交易建议 ==========
    risk_level: RiskLevel = RiskLevel.R3
    position_pct: float = 0.0  # 建议仓位
    action: str = "观望"
    
    # ========== 第二波判断 ==========
    second_wave: SecondWaveSignal = field(default_factory=SecondWaveSignal)
    
    # 时间戳
    timestamp: datetime = field(default_factory=datetime.now)


# ==================== 仓位矩阵（Kimi方案）====================

POSITION_MATRIX = {
    # (SignalScore区间, 情绪周期) -> 建议仓位
    # SignalScore >= 0.5 (一级强信号)
    (0.5, MarketCycle.START): 0.40,
    (0.5, MarketCycle.FERMENT): 0.60,
    (0.5, MarketCycle.PEAK): 0.30,
    (0.5, MarketCycle.CHAOS): 0.20,
    
    # SignalScore 0.3-0.5 (一级标准信号)
    (0.3, MarketCycle.START): 0.35,
    (0.3, MarketCycle.FERMENT): 0.50,
    (0.3, MarketCycle.PEAK): 0.20,
    (0.3, MarketCycle.CHAOS): 0.10,
    
    # SignalScore 0.15-0.3 (二级信号)
    (0.15, MarketCycle.START): 0.20,
    (0.15, MarketCycle.FERMENT): 0.30,
    (0.15, MarketCycle.PEAK): 0.10,
    (0.15, MarketCycle.CHAOS): 0.05,
}


def get_position_suggestion(signal_score: float, cycle: MarketCycle) -> float:
    """根据仓位矩阵获取建议仓位"""
    if cycle in [MarketCycle.ICE, MarketCycle.EBB]:
        return 0.0
    
    if signal_score >= 0.5:
        key = (0.5, cycle)
    elif signal_score >= 0.3:
        key = (0.3, cycle)
    elif signal_score >= 0.15:
        key = (0.15, cycle)
    else:
        return 0.0
    
    return POSITION_MATRIX.get(key, 0.0)


# ==================== 周期因子 ====================

CYCLE_FACTORS = {
    MarketCycle.ICE: 0.5,
    MarketCycle.START: 1.2,
    MarketCycle.FERMENT: 1.0,
    MarketCycle.PEAK: 0.7,
    MarketCycle.EBB: 0.0,
    MarketCycle.CHAOS: 0.8,
}


# ==================== 风控阈值（Kimi）====================

RISK_THRESHOLDS = {
    'stop_loss_pct': 0.07,          # 止损7%
    'time_stop_days': 5,            # 时间止损5日
    'max_position': 0.70,           # 最大仓位70%
    'profit_target_tier1': 0.20,    # 目标收益20%
    'single_stock_limit': 0.30,     # 单票上限30%
    'sector_limit': 0.60,           # 板块上限60%
    'ban_rate_limit': 0.50,         # 炸板率上限50%
    'lhasa_ratio_limit': 0.40,      # 拉萨系上限40%
    'ndw_warning': 0.6,             # NDW预警线
    'ndw_danger': 0.8,              # NDW危险线
}


# ==================== SIRS-V 阈值（Gemini）====================

SIRSV_THRESHOLDS = {
    'R0_trending': 1.5,             # R0 > 1.5 进入爆发态
    'R0_dormant': 1.0,              # R0 < 1 进入休眠态
    'half_life_strong': 7,          # 半衰期 > 7天 = 强韧叙事
    'half_life_weak': 1.5,          # 半衰期 < 1.5天 = 一日游
    'vcp_waves': 3,                 # VCP 至少3波收敛
    'volume_shrink_ratio': 0.25,    # 地量阈值：< 峰值25%
    'volume_breakout_ratio': 2.0,   # 倍量阈值：> 休眠期均量×2
}


if __name__ == "__main__":
    # 测试
    signal = UnifiedSignal(
        nis=0.6,
        edi=0.5,
        ndw=0.2,
        market_cycle=MarketCycle.FERMENT
    )
    signal.signal_score = signal.nis * signal.edi * (1 - signal.ndw) * CYCLE_FACTORS[signal.market_cycle]
    signal.position_pct = get_position_suggestion(signal.signal_score, signal.market_cycle)
    
    print(f"Signal Score: {signal.signal_score:.3f}")
    print(f"Position Suggestion: {signal.position_pct*100:.0f}%")
    print(f"R0: {signal.sirs_v.R0:.2f}")
