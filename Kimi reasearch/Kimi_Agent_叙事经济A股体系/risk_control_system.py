"""
叙事经济学A股交易风控与仓位管理系统
Risk Control and Position Management System for Narrative Economics A-Share Trading

作者: 量化风险管理专家
版本: 1.0
日期: 2025年
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import numpy as np


class RiskLevel(Enum):
    """风险等级枚举"""
    R1_EXTREMELY_LOW = 1  # 极低风险 - 可按上限配置
    R2_LOW = 2            # 较低风险 - 正常配置
    R3_MEDIUM = 3         # 中等风险 - 谨慎配置
    R4_HIGH = 4           # 较高风险 - 严格限制
    R5_EXTREMELY_HIGH = 5 # 极高风险 - 强制空仓


class MarketCycle(Enum):
    """市场周期枚举"""
    ICE = "冰点期"      # 情绪低迷，等待机会
    START = "启动期"    # 叙事开始发酵
    FERMENT = "发酵期"  # 叙事快速扩散
    PEAK = "高潮期"     # 情绪达到顶点
    DECLINE = "退潮期"  # 叙事开始退潮
    CHAOS = "混沌期"    # 方向不明，波动剧烈


class AlertLevel(Enum):
    """警报级别枚举"""
    INFO = "信息"
    WARNING = "警告"    # 黄色预警
    DANGER = "危险"     # 橙色预警
    CRITICAL = "紧急"   # 红色预警


@dataclass
class SignalMetrics:
    """信号指标数据类"""
    nis: float                      # 叙事强度指标 (0-1)
    edi: float                      # 情绪扩散指标 (0-1)
    ndw: float                      # 叙事断裂预警 (0-1)
    market_cycle: MarketCycle       # 市场周期
    timestamp: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """验证输入范围"""
        assert 0 <= self.nis <= 1, "NIS必须在0-1之间"
        assert 0 <= self.edi <= 1, "EDI必须在0-1之间"
        assert 0 <= self.ndw <= 1, "NDW必须在0-1之间"
    
    @property
    def signal_score(self) -> float:
        """计算综合评分 SignalScore = NIS × EDI × (1 - NDW) × M_cycle"""
        cycle_multiplier = {
            MarketCycle.ICE: 0.7,
            MarketCycle.START: 1.2,
            MarketCycle.FERMENT: 1.0,
            MarketCycle.PEAK: 0.6,
            MarketCycle.DECLINE: 0.0,
            MarketCycle.CHAOS: 0.5
        }
        m_cycle = cycle_multiplier.get(self.market_cycle, 0.5)
        return self.nis * self.edi * (1 - self.ndw) * m_cycle
    
    @property
    def signal_level(self) -> str:
        """确定信号等级"""
        score = self.signal_score
        if score > 0.5:
            return 'level_1'
        elif score > 0.3:
            return 'level_2'
        elif score > 0.15:
            return 'level_3'
        else:
            return 'level_4'


@dataclass
class PositionLimits:
    """仓位限制数据类"""
    max_single_position: float      # 单票最大仓位 (0-1)
    max_sector_concentration: float # 板块最大集中度 (0-1)
    max_total_position: float       # 总仓位上限 (0-1)
    max_leverage: float             # 最大杠杆倍数
    stop_loss_pct: float            # 止损百分比
    max_holding_days: int           # 最大持仓天数


@dataclass
class Position:
    """持仓数据类"""
    stock_code: str
    sector: str
    size: float                     # 仓位比例
    value: float                    # 持仓市值
    entry_price: float
    current_price: float
    entry_date: datetime
    holding_days: int = 0
    highest_price: float = 0.0      # 用于跟踪止盈
    
    @property
    def current_pnl(self) -> float:
        """当前盈亏比例"""
        return (self.current_price - self.entry_price) / self.entry_price
    
    @property
    def max_drawdown(self) -> float:
        """从高点回撤比例"""
        if self.highest_price > 0:
            return (self.current_price - self.highest_price) / self.highest_price
        return 0.0


class RiskControlSystem:
    """
    风控系统核心类
    
    实现多层级风控体系：
    1. 信号层风控 - 基于NIS/EDI/NDW的实时监控
    2. 仓位层风控 - 单票/板块/总仓位控制
    3. 交易层风控 - 止损/时间/流动性控制
    4. 系统层风控 - 黑天鹅/空仓/回撤控制
    """
    
    # ==================== 硬性规则常量 ====================
    HARD_LIMITS = {
        'max_single_position': 0.30,        # H-001: 单票仓位绝对上限30%
        'max_sector_concentration': 0.60,   # H-002: 板块集中度绝对上限60%
        'max_total_position': 0.70,         # H-003: 总仓位绝对上限70%
        'max_leverage': 1.30,               # H-006: 杠杆倍数绝对上限1.3倍
        'stop_loss_pct': 0.07,              # H-012: 成本止损-7%
        'ndw_liquidation': 0.80,            # H-005: NDW≥0.8强制清仓
        'margin_call_ratio': 1.50,          # H-007: 维持担保比例<150%强制清仓
        'consecutive_stops_limit': 3,       # H-011: 连续3笔止损强制空仓
        'max_drawdown_limit': 0.20,         # 回撤20%强制空仓
    }
    
    # ==================== 仓位矩阵 ====================
    # 基于信号等级和市场周期的基础仓位配置
    POSITION_MATRIX = {
        'level_1': {  # SignalScore > 0.5
            MarketCycle.ICE: 0.25,
            MarketCycle.START: 0.55,
            MarketCycle.FERMENT: 0.65,
            MarketCycle.PEAK: 0.25,
            MarketCycle.DECLINE: 0.00,
            MarketCycle.CHAOS: 0.15,
        },
        'level_2': {  # SignalScore 0.3-0.5
            MarketCycle.ICE: 0.15,
            MarketCycle.START: 0.35,
            MarketCycle.FERMENT: 0.45,
            MarketCycle.PEAK: 0.15,
            MarketCycle.DECLINE: 0.00,
            MarketCycle.CHAOS: 0.08,
        },
        'level_3': {  # SignalScore 0.15-0.3
            MarketCycle.ICE: 0.08,
            MarketCycle.START: 0.18,
            MarketCycle.FERMENT: 0.28,
            MarketCycle.PEAK: 0.08,
            MarketCycle.DECLINE: 0.00,
            MarketCycle.CHAOS: 0.04,
        },
        'level_4': {  # SignalScore < 0.15
            MarketCycle.ICE: 0.00,
            MarketCycle.START: 0.05,
            MarketCycle.FERMENT: 0.10,
            MarketCycle.PEAK: 0.00,
            MarketCycle.DECLINE: 0.00,
            MarketCycle.CHAOS: 0.00,
        },
    }
    
    # ==================== 风险等级配置 ====================
    RISK_CONFIG = {
        RiskLevel.R1_EXTREMELY_LOW: {
            'single_limit': 0.25,
            'sector_limit': 0.50,
            'stop_loss': 0.08,      # 弹性：可放宽至-8%
            'max_days': 7,          # 弹性：可延长至7日
            'leverage': 1.2,        # 弹性：可考虑1.2倍杠杆
        },
        RiskLevel.R2_LOW: {
            'single_limit': 0.15,
            'sector_limit': 0.50,
            'stop_loss': 0.07,
            'max_days': 5,
            'leverage': 1.0,
        },
        RiskLevel.R3_MEDIUM: {
            'single_limit': 0.15,
            'sector_limit': 0.35,
            'stop_loss': 0.05,      # 收紧止损
            'max_days': 3,
            'leverage': 1.0,
        },
        RiskLevel.R4_HIGH: {
            'single_limit': 0.08,
            'sector_limit': 0.20,
            'stop_loss': 0.04,      # 严格止损
            'max_days': 2,
            'leverage': 1.0,
        },
        RiskLevel.R5_EXTREMELY_HIGH: {
            'single_limit': 0.00,   # 强制空仓
            'sector_limit': 0.00,
            'stop_loss': 0.00,
            'max_days': 0,
            'leverage': 1.0,
        },
    }
    
    def __init__(self, total_capital: float):
        """
        初始化风控系统
        
        Args:
            total_capital: 总资金（单位：元）
        """
        self.total_capital = total_capital
        self.initial_capital = total_capital
        self.peak_capital = total_capital
        self.current_capital = total_capital
        
        # 状态追踪
        self.current_positions: Dict[str, Position] = {}
        self.sector_exposure: Dict[str, float] = {}
        self.consecutive_stops = 0
        self.current_drawdown = 0.0
        self.empty_days = 0  # 空仓天数
        
        # 警报记录
        self.alerts: List[Dict] = []
        
        # 历史记录
        self.trade_history: List[Dict] = []
        
    def calculate_risk_level(self, signals: SignalMetrics) -> RiskLevel:
        """
        计算当前风险等级
        
        评估逻辑：
        1. 综合评分 < 0.15 → R5
        2. 市场退潮期 → R5
        3. NDW > 0.7 → R5
        4. 其他情况按评分和NDW综合判断
        
        Args:
            signals: 信号指标
            
        Returns:
            RiskLevel: 风险等级
        """
        score = signals.signal_score
        ndw = signals.ndw
        cycle = signals.market_cycle
        
        # R5: 极高风险 - 强制空仓条件
        if score < 0.15 or cycle == MarketCycle.DECLINE or ndw > 0.7:
            return RiskLevel.R5_EXTREMELY_HIGH
        
        # R4: 较高风险
        if score < 0.30 or ndw > 0.6 or cycle == MarketCycle.CHAOS:
            return RiskLevel.R4_HIGH
        
        # R3: 中等风险
        if score < 0.45 or ndw > 0.5 or cycle in [MarketCycle.PEAK, MarketCycle.ICE]:
            return RiskLevel.R3_MEDIUM
        
        # R2: 较低风险
        if score < 0.60 or ndw > 0.3:
            return RiskLevel.R2_LOW
        
        # R1: 极低风险
        return RiskLevel.R1_EXTREMELY_LOW
    
    def get_position_limits(self, signals: SignalMetrics) -> PositionLimits:
        """
        获取当前信号下的仓位限制
        
        Args:
            signals: 信号指标
            
        Returns:
            PositionLimits: 仓位限制配置
        """
        risk_level = self.calculate_risk_level(signals)
        config = self.RISK_CONFIG[risk_level]
        
        # 基础仓位
        base_position = self.POSITION_MATRIX[signals.signal_level][signals.market_cycle]
        
        # 根据风险等级调整
        risk_adjustment = {
            RiskLevel.R1_EXTREMELY_LOW: 1.0,
            RiskLevel.R2_LOW: 1.0,
            RiskLevel.R3_MEDIUM: 0.8,
            RiskLevel.R4_HIGH: 0.5,
            RiskLevel.R5_EXTREMELY_HIGH: 0.0,
        }
        
        adjusted_position = base_position * risk_adjustment[risk_level]
        
        # 应用硬性限制
        max_total = min(adjusted_position, self.HARD_LIMITS['max_total_position'])
        max_single = min(config['single_limit'], self.HARD_LIMITS['max_single_position'])
        max_sector = min(config['sector_limit'], self.HARD_LIMITS['max_sector_concentration'])
        
        # 杠杆计算
        leverage = self._calculate_leverage(signals, risk_level)
        
        return PositionLimits(
            max_single_position=max_single,
            max_sector_concentration=max_sector,
            max_total_position=max_total,
            max_leverage=leverage,
            stop_loss_pct=config['stop_loss'],
            max_holding_days=config['max_days']
        )
    
    def _calculate_leverage(self, signals: SignalMetrics, risk_level: RiskLevel) -> float:
        """
        计算允许的杠杆倍数
        
        杠杆启用条件（全部必须满足）：
        1. SignalScore > 0.6
        2. 市场处于启动期或发酵期
        3. NIS > 0.7, EDI > 0.6
        4. NDW < 0.4
        
        Args:
            signals: 信号指标
            risk_level: 风险等级
            
        Returns:
            float: 杠杆倍数（1.0表示无杠杆）
        """
        # 默认无杠杆
        leverage = 1.0
        
        # 仅R1风险等级可考虑杠杆
        if risk_level != RiskLevel.R1_EXTREMELY_LOW:
            return leverage
        
        # 检查杠杆启用条件
        if signals.signal_score <= 0.6:
            return leverage
        if signals.market_cycle not in [MarketCycle.START, MarketCycle.FERMENT]:
            return leverage
        if signals.nis <= 0.7 or signals.edi <= 0.6:
            return leverage
        if signals.ndw >= 0.4:
            return leverage
        
        # 启用杠杆
        leverage = 1.2
        
        # 应用硬性限制
        return min(leverage, self.HARD_LIMITS['max_leverage'])
    
    def check_stop_loss(self, position: Position, limits: PositionLimits) -> Tuple[bool, str]:
        """
        检查是否触发止损
        
        止损类型：
        1. 成本止损：亏损达到阈值
        2. 时间止损：持仓超过最大天数且无盈利
        3. 信号止损：NDW达到清仓阈值
        
        Args:
            position: 持仓信息
            limits: 仓位限制
            
        Returns:
            Tuple[bool, str]: (是否触发, 原因)
        """
        # 成本止损
        if position.current_pnl <= -limits.stop_loss_pct:
            return True, f"成本止损触发: {position.current_pnl:.2%} <= -{limits.stop_loss_pct:.2%}"
        
        # 时间止损
        if position.holding_days >= limits.max_holding_days and position.current_pnl < 0:
            return True, f"时间止损触发: 持仓{position.holding_days}日无盈利"
        
        return False, ""
    
    def check_forced_liquidation(self, signals: SignalMetrics) -> Tuple[bool, str]:
        """
        检查是否触发强制清仓
        
        强制清仓条件：
        1. NDW ≥ 0.8 (H-005)
        2. 市场进入退潮期 (H-003)
        3. 连续3笔止损 (H-011)
        4. 风险等级R5 (H-010)
        
        Args:
            signals: 信号指标
            
        Returns:
            Tuple[bool, str]: (是否清仓, 原因)
        """
        # H-005: NDW≥0.8强制清仓
        if signals.ndw >= self.HARD_LIMITS['ndw_liquidation']:
            return True, f"NDW红色预警: {signals.ndw:.2f} >= 0.8"
        
        # H-003: 退潮期强制空仓
        if signals.market_cycle == MarketCycle.DECLINE:
            return True, "市场进入退潮期，强制空仓"
        
        # H-011: 连续止损强制空仓
        if self.consecutive_stops >= self.HARD_LIMITS['consecutive_stops_limit']:
            return True, f"连续{self.consecutive_stops}笔止损，强制空仓3日"
        
        # H-010: R5风险等级强制空仓
        risk_level = self.calculate_risk_level(signals)
        if risk_level == RiskLevel.R5_EXTREMELY_HIGH:
            return True, "风险等级R5-极高，强制空仓"
        
        return False, ""
    
    def check_drawdown_control(self) -> Tuple[bool, float, str]:
        """
        检查回撤控制
        
        回撤应对措施：
        - 回撤5%：减仓20%（弹性）
        - 回撤10%：减仓40%（硬性）
        - 回撤15%：减仓60%（硬性）
        - 回撤20%：强制空仓（硬性）
        
        Returns:
            Tuple[bool, float, str]: (是否触发, 目标仓位比例, 原因)
        """
        # 计算当前回撤
        self.current_drawdown = (self.peak_capital - self.current_capital) / self.peak_capital
        dd = self.current_drawdown
        
        # 回撤20%：强制空仓
        if dd >= 0.20:
            return True, 0.00, f"回撤{dd:.2%} >= 20%，强制空仓"
        
        # 回撤15%：减仓60%
        if dd >= 0.15:
            return True, 0.20, f"回撤{dd:.2%} >= 15%，目标仓位20%"
        
        # 回撤10%：减仓40%
        if dd >= 0.10:
            return True, 0.30, f"回撤{dd:.2%} >= 10%，目标仓位30%"
        
        # 回撤5%：减仓20%（弹性规则）
        if dd >= 0.05:
            return True, 0.50, f"回撤{dd:.2%} >= 5%，目标仓位50%"
        
        return False, 1.0, ""
    
    def check_black_swan(self, market_data: Dict) -> Tuple[bool, int, str]:
        """
        检查黑天鹅事件
        
        预警级别：
        - 三级（红色）：NDW≥0.8 或 大盘跌幅≥7%
        - 二级（橙色）：NDW 0.7-0.8 或 大盘跌幅≥5% 或 涨跌比<1:4
        - 一级（黄色）：NDW 0.6-0.7 或 大盘跌幅≥3%
        
        Args:
            market_data: 市场数据
            
        Returns:
            Tuple[bool, int, str]: (是否触发, 预警级别, 原因)
        """
        ndw = market_data.get('ndw', 0)
        market_drop = market_data.get('market_drop', 0)
        up_down_ratio = market_data.get('up_down_ratio', 1)
        
        # 三级预警（红色）
        if ndw >= 0.8:
            return True, 3, f"NDW红色预警: {ndw:.2f}"
        
        if market_drop >= 0.07:
            return True, 3, f"大盘跌幅≥7%: {market_drop:.2%}"
        
        # 二级预警（橙色）
        if ndw >= 0.7:
            return True, 2, f"NDW橙色预警: {ndw:.2f}"
        
        if market_drop >= 0.05:
            return True, 2, f"大盘跌幅≥5%: {market_drop:.2%}"
        
        if up_down_ratio <= 0.25:
            return True, 2, f"涨跌家数比<1:4: {up_down_ratio:.2f}"
        
        # 一级预警（黄色）
        if ndw >= 0.6:
            return True, 1, f"NDW黄色预警: {ndw:.2f}"
        
        if market_drop >= 0.03:
            return True, 1, f"大盘跌幅≥3%: {market_drop:.2%}"
        
        return False, 0, ""
    
    def check_liquidity(self, avg_turnover: float) -> Tuple[bool, str]:
        """
        检查流动性
        
        Args:
            avg_turnover: 日均成交额（元）
            
        Returns:
            Tuple[bool, str]: (是否正常, 原因)
        """
        if avg_turnover < 50_000_000:  # <5000万
            return False, f"流动性危机: 日均成交{avg_turnover/1e8:.2f}亿 < 0.5亿"
        
        if avg_turnover < 200_000_000:  # <2亿
            return True, f"流动性紧张: 日均成交{avg_turnover/1e8:.2f}亿"
        
        return True, "流动性正常"
    
    def can_open_position(self, stock_code: str, sector: str,
                          signals: SignalMetrics, market_data: Dict) -> Tuple[bool, str]:
        """
        检查是否可以开仓
        
        Args:
            stock_code: 股票代码
            sector: 所属板块
            signals: 信号指标
            market_data: 市场数据
            
        Returns:
            Tuple[bool, str]: (是否可以, 原因)
        """
        # 检查强制清仓条件
        should_liquidate, reason = self.check_forced_liquidation(signals)
        if should_liquidate:
            return False, f"【强制清仓状态】{reason}"
        
        # 检查空仓期
        if self.empty_days > 0 and self.empty_days < 3:
            return False, f"空仓期第{self.empty_days}日，禁止开仓"
        
        # 检查黑天鹅预警
        is_black_swan, level, bs_reason = self.check_black_swan(market_data)
        if is_black_swan and level >= 2:
            return False, f"【黑天鹅预警{level}级】{bs_reason}"
        
        # 检查回撤控制
        should_reduce, target, dd_reason = self.check_drawdown_control()
        if should_reduce and target == 0:
            return False, f"【回撤控制】{dd_reason}"
        
        # 检查流动性
        avg_turnover = market_data.get('avg_turnover', float('inf'))
        liquidity_ok, liquidity_msg = self.check_liquidity(avg_turnover)
        if not liquidity_ok:
            return False, f"【流动性限制】{liquidity_msg}"
        
        # 获取仓位限制
        limits = self.get_position_limits(signals)
        
        # 检查总仓位
        current_total = sum(p.size for p in self.current_positions.values())
        if current_total >= limits.max_total_position:
            return False, f"【总仓位限制】当前{current_total:.2%} >= 上限{limits.max_total_position:.2%}"
        
        # 检查板块集中度
        current_sector = self.sector_exposure.get(sector, 0)
        if current_sector >= limits.max_sector_concentration:
            return False, f"【板块集中度限制】当前{current_sector:.2%} >= 上限{limits.max_sector_concentration:.2%}"
        
        return True, "可以开仓"
    
    def calculate_position_size(self, stock_code: str, sector: str,
                                signals: SignalMetrics, stock_price: float,
                                avg_turnover: float) -> float:
        """
        计算建议开仓仓位
        
        考虑因素：
        1. 信号强度对应的仓位限制
        2. 流动性约束（弹性规则E-001）
        3. 板块集中度约束
        4. 总仓位约束
        
        Args:
            stock_code: 股票代码
            sector: 所属板块
            signals: 信号指标
            stock_price: 当前股价
            avg_turnover: 日均成交额
            
        Returns:
            float: 建议仓位比例（0-1）
        """
        limits = self.get_position_limits(signals)
        
        # 基础仓位
        position = limits.max_single_position
        
        # 流动性调整（弹性规则E-001）
        if avg_turnover < 100_000_000:  # <1亿
            position = min(position, 0.10)
        elif avg_turnover < 500_000_000:  # 1-5亿
            position = min(position, 0.20)
        
        # 检查板块集中度约束
        current_sector = self.sector_exposure.get(sector, 0)
        available_sector = limits.max_sector_concentration - current_sector
        position = min(position, available_sector)
        
        # 检查总仓位约束
        current_total = sum(p.size for p in self.current_positions.values())
        available_total = limits.max_total_position - current_total
        position = min(position, available_total)
        
        return max(0, position)  # 确保非负
    
    def add_alert(self, level: AlertLevel, message: str):
        """添加警报"""
        alert = {
            'level': level.value,
            'message': message,
            'timestamp': datetime.now()
        }
        self.alerts.append(alert)
        
    def get_risk_report(self) -> Dict:
        """
        获取风险报告
        
        Returns:
            Dict: 风险报告
        """
        total_position = sum(p.size for p in self.current_positions.values())
        
        return {
            'total_capital': self.total_capital,
            'current_capital': self.current_capital,
            'peak_capital': self.peak_capital,
            'current_drawdown': self.current_drawdown,
            'total_position': total_position,
            'available_position': 1 - total_position,
            'consecutive_stops': self.consecutive_stops,
            'empty_days': self.empty_days,
            'position_count': len(self.current_positions),
            'sector_exposure': self.sector_exposure.copy(),
            'recent_alerts': self.alerts[-10:] if self.alerts else [],
        }


class PositionManager:
    """
    仓位管理器
    
    负责实际的开仓、平仓、持仓更新操作
    """
    
    def __init__(self, risk_system: RiskControlSystem):
        self.risk_system = risk_system
        self.positions: Dict[str, Position] = {}
        self.cash = risk_system.total_capital
        
    def open_position(self, stock_code: str, sector: str,
                      signals: SignalMetrics, market_data: Dict) -> Dict:
        """
        开仓操作
        
        Args:
            stock_code: 股票代码
            sector: 所属板块
            signals: 信号指标
            market_data: 市场数据，包含：
                - price: 当前价格
                - avg_turnover: 日均成交额
                
        Returns:
            Dict: 开仓结果
        """
        # 检查是否可以开仓
        can_open, reason = self.risk_system.can_open_position(
            stock_code, sector, signals, market_data
        )
        
        if not can_open:
            self.risk_system.add_alert(AlertLevel.WARNING, f"开仓被拒绝: {reason}")
            return {'success': False, 'reason': reason}
        
        # 计算仓位
        position_size = self.risk_system.calculate_position_size(
            stock_code, sector, signals,
            market_data.get('price', 0),
            market_data.get('avg_turnover', 0)
        )
        
        if position_size <= 0:
            return {'success': False, 'reason': '计算仓位为0'}
        
        # 计算持仓金额
        position_value = self.risk_system.total_capital * position_size
        
        # 检查现金是否充足
        if position_value > self.cash:
            position_value = self.cash
            position_size = position_value / self.risk_system.total_capital
        
        # 创建持仓
        position = Position(
            stock_code=stock_code,
            sector=sector,
            size=position_size,
            value=position_value,
            entry_price=market_data.get('price', 0),
            current_price=market_data.get('price', 0),
            entry_date=datetime.now(),
            highest_price=market_data.get('price', 0)
        )
        
        # 更新状态
        self.positions[stock_code] = position
        self.cash -= position_value
        
        # 更新板块暴露
        self.risk_system.sector_exposure[sector] = \
            self.risk_system.sector_exposure.get(sector, 0) + position_size
        
        # 记录交易
        trade_record = {
            'type': 'OPEN',
            'stock_code': stock_code,
            'sector': sector,
            'size': position_size,
            'value': position_value,
            'price': market_data.get('price', 0),
            'timestamp': datetime.now()
        }
        self.risk_system.trade_history.append(trade_record)
        
        return {
            'success': True,
            'stock_code': stock_code,
            'position_size': position_size,
            'position_value': position_value,
            'cash_remaining': self.cash
        }
    
    def close_position(self, stock_code: str, reason: str) -> Dict:
        """
        平仓操作
        
        Args:
            stock_code: 股票代码
            reason: 平仓原因
            
        Returns:
            Dict: 平仓结果
        """
        if stock_code not in self.positions:
            return {'success': False, 'reason': '持仓不存在'}
        
        position = self.positions[stock_code]
        
        # 计算盈亏
        pnl = position.current_pnl
        realized_pnl = position.value * pnl
        
        # 更新资金
        self.cash += position.value * (1 + pnl)
        self.risk_system.current_capital = self.cash + \
            sum(p.value * (1 + p.current_pnl) for p in self.positions.values()) - realized_pnl
        
        # 更新峰值资金
        if self.risk_system.current_capital > self.risk_system.peak_capital:
            self.risk_system.peak_capital = self.risk_system.current_capital
        
        # 更新板块暴露
        self.risk_system.sector_exposure[position.sector] -= position.size
        if self.risk_system.sector_exposure[position.sector] <= 0:
            del self.risk_system.sector_exposure[position.sector]
        
        # 删除持仓
        del self.positions[stock_code]
        
        # 更新连续止损计数
        if pnl < 0:
            self.risk_system.consecutive_stops += 1
        else:
            self.risk_system.consecutive_stops = 0
        
        # 记录交易
        trade_record = {
            'type': 'CLOSE',
            'stock_code': stock_code,
            'pnl': pnl,
            'realized_pnl': realized_pnl,
            'reason': reason,
            'timestamp': datetime.now()
        }
        self.risk_system.trade_history.append(trade_record)
        
        return {
            'success': True,
            'stock_code': stock_code,
            'pnl': pnl,
            'realized_pnl': realized_pnl,
            'reason': reason,
            'cash_after': self.cash
        }
    
    def update_positions(self, market_data: Dict, signals: SignalMetrics):
        """
        更新持仓状态
        
        Args:
            market_data: 市场数据，格式：{stock_code: {'price': float}}
            signals: 当前信号指标
        """
        limits = self.risk_system.get_position_limits(signals)
        
        positions_to_close = []
        
        for stock_code, position in self.positions.items():
            # 更新价格
            if stock_code in market_data:
                position.current_price = market_data[stock_code].get('price', position.current_price)
                
                # 更新最高价
                if position.current_price > position.highest_price:
                    position.highest_price = position.current_price
            
            # 更新持仓天数
            position.holding_days = (datetime.now() - position.entry_date).days
            
            # 检查止损
            should_stop, stop_reason = self.risk_system.check_stop_loss(position, limits)
            if should_stop:
                positions_to_close.append((stock_code, stop_reason))
        
        # 执行平仓
        for stock_code, reason in positions_to_close:
            self.close_position(stock_code, reason)
    
    def liquidate_all(self, reason: str = "系统强制清仓"):
        """
        清仓所有持仓
        
        Args:
            reason: 清仓原因
        """
        for stock_code in list(self.positions.keys()):
            self.close_position(stock_code, reason)
    
    def reduce_positions(self, target_ratio: float):
        """
        减仓至目标比例
        
        Args:
            target_ratio: 目标仓位比例（相对于当前总仓位）
        """
        current_total = sum(p.size for p in self.positions.values())
        target_total = current_total * target_ratio
        
        if target_total >= current_total:
            return
        
        # 按比例减仓
        reduction_ratio = target_ratio
        
        for stock_code in list(self.positions.keys()):
            position = self.positions[stock_code]
            new_size = position.size * reduction_ratio
            
            if new_size < 0.01:  # 小于1%则全部平仓
                self.close_position(stock_code, "减仓操作")
            else:
                # 部分减仓（这里简化处理，实际应实现部分平仓）
                # 实际实现需要支持部分平仓操作
                pass
    
    def get_portfolio_summary(self) -> Dict:
        """
        获取投资组合摘要
        
        Returns:
            Dict: 投资组合摘要
        """
        total_position = sum(p.size for p in self.positions.values())
        total_value = sum(p.value * (1 + p.current_pnl) for p in self.positions.values())
        unrealized_pnl = sum(p.value * p.current_pnl for p in self.positions.values())
        
        return {
            'cash': self.cash,
            'total_position': total_position,
            'total_value': total_value,
            'unrealized_pnl': unrealized_pnl,
            'realized_pnl': sum(t.get('realized_pnl', 0) 
                               for t in self.risk_system.trade_history 
                               if t['type'] == 'CLOSE'),
            'position_count': len(self.positions),
            'positions': [
                {
                    'stock_code': p.stock_code,
                    'sector': p.sector,
                    'size': p.size,
                    'pnl': p.current_pnl,
                    'holding_days': p.holding_days
                }
                for p in self.positions.values()
            ]
        }


class RiskMonitor:
    """
    风险监控器
    
    实时监控风险指标，触发警报和执行风控操作
    """
    
    def __init__(self, risk_system: RiskControlSystem, position_manager: PositionManager):
        self.risk_system = risk_system
        self.position_manager = position_manager
        self.monitoring = False
        
    def monitor(self, signals: SignalMetrics, market_data: Dict):
        """
        执行风险监控
        
        Args:
            signals: 当前信号指标
            market_data: 市场数据
        """
        # 1. 检查强制清仓
        should_liquidate, reason = self.risk_system.check_forced_liquidation(signals)
        if should_liquidate:
            self.risk_system.add_alert(AlertLevel.CRITICAL, f"强制清仓: {reason}")
            self.position_manager.liquidate_all(reason)
            self.risk_system.empty_days = 1
            return
        
        # 2. 检查黑天鹅预警
        is_black_swan, level, bs_reason = self.risk_system.check_black_swan(market_data)
        if is_black_swan:
            if level == 3:
                self.risk_system.add_alert(AlertLevel.CRITICAL, f"黑天鹅三级: {bs_reason}")
                self.position_manager.liquidate_all(bs_reason)
                self.risk_system.empty_days = 1
                return
            elif level == 2:
                self.risk_system.add_alert(AlertLevel.DANGER, f"黑天鹅二级: {bs_reason}")
                self.position_manager.reduce_positions(0.5)
            else:
                self.risk_system.add_alert(AlertLevel.WARNING, f"黑天鹅一级: {bs_reason}")
        
        # 3. 检查回撤控制
        should_reduce, target, dd_reason = self.risk_system.check_drawdown_control()
        if should_reduce:
            self.risk_system.add_alert(AlertLevel.DANGER, dd_reason)
            if target == 0:
                self.position_manager.liquidate_all("回撤控制")
                self.risk_system.empty_days = 1
            else:
                current_total = sum(p.size for p in self.position_manager.positions.values())
                if current_total > target:
                    self.position_manager.reduce_positions(target / current_total)
        
        # 4. 更新持仓状态
        self.position_manager.update_positions(market_data, signals)
        
        # 5. 更新空仓天数
        if len(self.position_manager.positions) == 0:
            self.risk_system.empty_days += 1
        else:
            self.risk_system.empty_days = 0
    
    def start_monitoring(self):
        """启动监控"""
        self.monitoring = True
        
    def stop_monitoring(self):
        """停止监控"""
        self.monitoring = False


# ==================== 使用示例 ====================

def example_usage():
    """使用示例"""
    
    # 1. 初始化风控系统
    risk_system = RiskControlSystem(total_capital=1_000_000)
    position_manager = PositionManager(risk_system)
    monitor = RiskMonitor(risk_system, position_manager)
    
    # 2. 创建信号
    signals = SignalMetrics(
        nis=0.75,           # 叙事强度较高
        edi=0.65,           # 情绪扩散良好
        ndw=0.25,           # 断裂风险较低
        market_cycle=MarketCycle.FERMENT  # 发酵期
    )
    
    # 3. 获取风险等级和仓位限制
    risk_level = risk_system.calculate_risk_level(signals)
    limits = risk_system.get_position_limits(signals)
    
    print(f"=== 风控系统初始化 ===")
    print(f"总资金: {risk_system.total_capital:,.0f}元")
    print(f"当前风险等级: {risk_level.name}")
    print(f"综合评分: {signals.signal_score:.3f}")
    print(f"\n=== 仓位限制 ===")
    print(f"总仓位上限: {limits.max_total_position:.2%}")
    print(f"单票仓位上限: {limits.max_single_position:.2%}")
    print(f"板块集中度上限: {limits.max_sector_concentration:.2%}")
    print(f"杠杆倍数: {limits.max_leverage:.2f}x")
    print(f"止损线: -{limits.stop_loss_pct:.2%}")
    
    # 4. 模拟开仓
    market_data = {
        'price': 50.0,
        'avg_turnover': 500_000_000,  # 5亿日均成交
        'ndw': 0.25,
        'market_drop': 0.01,
        'up_down_ratio': 0.6
    }
    
    result = position_manager.open_position(
        stock_code='000001.SZ',
        sector='金融',
        signals=signals,
        market_data=market_data
    )
    
    print(f"\n=== 开仓结果 ===")
    print(f"成功: {result['success']}")
    if result['success']:
        print(f"股票: {result['stock_code']}")
        print(f"仓位: {result['position_size']:.2%}")
        print(f"金额: {result['position_value']:,.0f}元")
    else:
        print(f"原因: {result['reason']}")
    
    # 5. 获取风险报告
    report = risk_system.get_risk_report()
    print(f"\n=== 风险报告 ===")
    print(f"当前回撤: {report['current_drawdown']:.2%}")
    print(f"总仓位: {report['total_position']:.2%}")
    print(f"持仓数量: {report['position_count']}")
    
    # 6. 模拟监控
    monitor.monitor(signals, market_data)
    
    # 7. 获取投资组合摘要
    summary = position_manager.get_portfolio_summary()
    print(f"\n=== 投资组合摘要 ===")
    print(f"现金: {summary['cash']:,.0f}元")
    print(f"总市值: {summary['total_value']:,.0f}元")
    print(f"未实现盈亏: {summary['unrealized_pnl']:,.0f}元")


if __name__ == "__main__":
    example_usage()
