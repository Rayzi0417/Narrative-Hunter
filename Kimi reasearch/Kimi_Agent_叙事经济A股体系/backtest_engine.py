"""
叙事经济学A股交易策略回测系统
Backtest System for Narrative Economics Trading Strategy

Author: Agent 5 (Backtest & Validation Expert)
Date: 2024
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any
from enum import Enum
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# 1. 数据结构与配置
# ============================================================================

class SignalStatus(Enum):
    """信号状态枚举"""
    NO_SIGNAL = 0
    ENTRY = 1
    ADD_POSITION = 2
    REDUCE_POSITION = 3
    EXIT = 4

class MarketCycle(Enum):
    """市场周期枚举"""
    ICE_POINT = 0      # 冰点
    START = 1          # 启动
    FERMENT = 2        # 发酵
    CLIMAX = 3         # 高潮
    EBB = 4            # 退潮
    CHAOS = 5          # 混沌

@dataclass
class Trade:
    """交易记录"""
    date: datetime
    symbol: str
    action: str                    # 'buy', 'sell'
    quantity: int
    price: float
    commission: float
    slippage: float
    reason: str
    
    def __post_init__(self):
        self.total_cost = self.price * self.quantity + self.commission

@dataclass
class Position:
    """持仓记录"""
    symbol: str
    quantity: int = 0
    avg_cost: float = 0.0
    entry_date: Optional[datetime] = None
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    max_price: float = 0.0         # 持仓期间最高价（用于移动止盈）
    
    def update_price(self, price: float):
        """更新价格"""
        self.current_price = price
        self.unrealized_pnl = (price - self.avg_cost) * self.quantity
        if price > self.max_price:
            self.max_price = price
    
    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price
    
    @property
    def total_pnl(self) -> float:
        return self.unrealized_pnl + self.realized_pnl

@dataclass
class Signal:
    """信号记录"""
    date: datetime
    symbol: str
    signal_score: float
    nis: float
    edi: float
    ndw: float
    market_cycle: MarketCycle
    status: SignalStatus
    
    def is_valid_entry(self, threshold: float = 0.15) -> bool:
        """检查是否为有效建仓信号"""
        return self.signal_score > threshold and self.status == SignalStatus.ENTRY

@dataclass
class BacktestConfig:
    """回测配置"""
    # 时间窗口
    start_date: str = '2020-01-01'
    end_date: str = '2024-12-31'
    
    # 交易成本
    commission_rate: float = 0.00025
    min_commission: float = 5.0
    stamp_duty: float = 0.001
    transfer_fee: float = 0.00002
    slippage: float = 0.001
    
    # 风控参数
    max_total_position: float = 0.75      # 最大总仓位75%
    max_single_position: float = 0.20     # 单票最大20%
    max_sector_position: float = 0.30     # 板块最大30%
    
    # 交易规则参数
    entry_threshold: float = 0.15         # 建仓阈值
    stop_loss_pct: float = 0.07           # 止损7%
    time_stop_days: int = 5               # 时间止损5日
    take_profit_1: float = 0.15           # 一级止盈15%
    take_profit_2: float = 0.20           # 二级止盈20%
    trailing_stop: float = 0.15           # 移动止盈回撤15%
    
    # 信号时滞
    signal_lag: int = 1                   # 信号延迟1日
    
    # 分批建仓
    entry_batches: int = 3                # 分3批建仓
    batch_size: float = 0.05              # 每批5%仓位
    
    # NDW退出
    ndw_exit_full: float = 0.8            # NDW>=0.8清仓
    ndw_exit_half: float = 0.6            # NDW>=0.6减仓50%

# ============================================================================
# 2. 数据管理模块
# ============================================================================

class DataManager:
    """数据管理器 - 负责加载和管理所有回测数据"""
    
    def __init__(self, config: BacktestConfig):
        self.config = config
        self.price_data: Dict[str, pd.DataFrame] = {}
        self.signal_data: Dict[str, pd.DataFrame] = {}
        self.market_data: pd.DataFrame = pd.DataFrame()
        self.trading_days: List[datetime] = []
        
    def load_data(self, symbols: List[str], 
                  price_data_path: str = None,
                  signal_data_path: str = None):
        """
        加载历史数据
        
        Args:
            symbols: 股票代码列表
            price_data_path: 价格数据路径
            signal_data_path: 信号数据路径
        """
        print(f"Loading data for {len(symbols)} symbols...")
        
        for symbol in symbols:
            # 加载价格数据（OHLCV）
            self.price_data[symbol] = self._load_price_data(symbol, price_data_path)
            
            # 加载信号数据（NIS, EDI, NDW）
            self.signal_data[symbol] = self._load_signal_data(symbol, signal_data_path)
        
        # 加载市场数据
        self.market_data = self._load_market_data()
        
        # 提取交易日历
        self._extract_trading_days()
        
        print(f"Data loaded. Trading days: {len(self.trading_days)}")
    
    def _load_price_data(self, symbol: str, data_path: str = None) -> pd.DataFrame:
        """
        加载价格数据
        
        数据列：date, open, high, low, close, volume, amount, 
                is_limit_up, is_limit_down, is_suspended
        """
        # 这里应该从实际数据源加载
        # 示例：从CSV文件加载
        if data_path:
            df = pd.read_csv(f"{data_path}/{symbol}.csv")
        else:
            # 生成模拟数据用于测试
            df = self._generate_mock_price_data(symbol)
        
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date')
        return df
    
    def _load_signal_data(self, symbol: str, data_path: str = None) -> pd.DataFrame:
        """
        加载信号数据
        
        数据列：date, nis, edi, ndw, signal_score, status
        """
        if data_path:
            df = pd.read_csv(f"{data_path}/{symbol}_signals.csv")
        else:
            # 生成模拟信号数据
            df = self._generate_mock_signal_data(symbol)
        
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date')
        return df
    
    def _load_market_data(self) -> pd.DataFrame:
        """加载市场数据"""
        # 加载市场指数、情绪周期等
        # 示例：沪深300指数
        df = pd.DataFrame({
            'date': pd.date_range(self.config.start_date, self.config.end_date, freq='B'),
            'index_close': 4000 + np.random.randn(1000).cumsum() * 100,
            'market_cycle': np.random.randint(0, 6, 1000)
        })
        return df
    
    def _generate_mock_price_data(self, symbol: str) -> pd.DataFrame:
        """生成模拟价格数据（用于测试）"""
        dates = pd.date_range(self.config.start_date, self.config.end_date, freq='B')
        n = len(dates)
        
        returns = np.random.randn(n) * 0.02
        prices = 10 * np.exp(np.cumsum(returns))
        
        df = pd.DataFrame({
            'date': dates,
            'open': prices * (1 + np.random.randn(n) * 0.005),
            'high': prices * (1 + np.abs(np.random.randn(n)) * 0.01),
            'low': prices * (1 - np.abs(np.random.randn(n)) * 0.01),
            'close': prices,
            'volume': np.random.randint(1000000, 10000000, n),
            'amount': np.random.randint(10000000, 100000000, n),
            'is_limit_up': np.random.random(n) < 0.01,
            'is_limit_down': np.random.random(n) < 0.01,
            'is_suspended': np.random.random(n) < 0.005,
        })
        return df
    
    def _generate_mock_signal_data(self, symbol: str) -> pd.DataFrame:
        """生成模拟信号数据（用于测试）"""
        dates = pd.date_range(self.config.start_date, self.config.end_date, freq='B')
        n = len(dates)
        
        df = pd.DataFrame({
            'date': dates,
            'nis': np.random.random(n),
            'edi': np.random.random(n),
            'ndw': np.random.random(n) * 0.5,
            'signal_score': np.random.random(n),
            'status': np.random.choice([0, 1], n, p=[0.9, 0.1]),
        })
        return df
    
    def _extract_trading_days(self):
        """提取交易日历"""
        if self.price_data:
            symbol = list(self.price_data.keys())[0]
            self.trading_days = self.price_data[symbol]['date'].tolist()
    
    def get_price(self, symbol: str, date: datetime, field: str = 'close') -> float:
        """获取指定日期的价格"""
        df = self.price_data[symbol]
        row = df[df['date'] == date]
        if len(row) == 0:
            return np.nan
        return row[field].values[0]
    
    def get_signal(self, symbol: str, date: datetime) -> Optional[Signal]:
        """获取指定日期的信号（考虑时滞）"""
        # 获取T-lag日的信号
        signal_date = date - timedelta(days=self.config.signal_lag)
        
        # 找到最近的交易日
        signal_date = self._get_nearest_trading_day(signal_date)
        
        df = self.signal_data[symbol]
        row = df[df['date'] == signal_date]
        
        if len(row) == 0:
            return None
        
        return Signal(
            date=signal_date,
            symbol=symbol,
            signal_score=row['signal_score'].values[0],
            nis=row['nis'].values[0],
            edi=row['edi'].values[0],
            ndw=row['ndw'].values[0],
            market_cycle=MarketCycle(row.get('market_cycle', 0)),
            status=SignalStatus(int(row['status'].values[0]))
        )
    
    def _get_nearest_trading_day(self, date: datetime) -> datetime:
        """获取最近的交易日"""
        for td in reversed(self.trading_days):
            if td <= date:
                return td
        return self.trading_days[0]
    
    def is_tradable(self, symbol: str, date: datetime, action: str) -> bool:
        """检查是否可以交易"""
        df = self.price_data[symbol]
        row = df[df['date'] == date]
        
        if len(row) == 0:
            return False
        
        # 检查停牌
        if row['is_suspended'].values[0]:
            return False
        
        # 检查涨跌停
        if action == 'buy' and row['is_limit_up'].values[0]:
            return False
        if action == 'sell' and row['is_limit_down'].values[0]:
            return False
        
        return True
    
    def get_market_cycle(self, date: datetime) -> MarketCycle:
        """获取市场周期"""
        row = self.market_data[self.market_data['date'] == date]
        if len(row) == 0:
            return MarketCycle.CHAOS
        return MarketCycle(int(row['market_cycle'].values[0]))

# ============================================================================
# 3. 组合管理模块
# ============================================================================

class Portfolio:
    """投资组合 - 管理持仓和资金"""
    
    def __init__(self, initial_capital: float = 1000000):
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.daily_values: List[Dict] = []
        self.current_date: Optional[datetime] = None
    
    def update_position(self, trade: Trade):
        """更新持仓"""
        if trade.symbol not in self.positions:
            self.positions[trade.symbol] = Position(
                symbol=trade.symbol,
                entry_date=trade.date
            )
        
        position = self.positions[trade.symbol]
        
        if trade.action == 'buy':
            # 更新平均成本
            total_cost = position.avg_cost * position.quantity + trade.price * trade.quantity
            position.quantity += trade.quantity
            if position.quantity > 0:
                position.avg_cost = total_cost / position.quantity
            self.cash -= trade.price * trade.quantity + trade.commission
        else:
            # 计算实现盈亏
            realized_pnl = (trade.price - position.avg_cost) * trade.quantity
            position.realized_pnl += realized_pnl
            position.quantity -= trade.quantity
            self.cash += trade.price * trade.quantity - trade.commission
            
            # 清仓则删除持仓
            if position.quantity == 0:
                del self.positions[trade.symbol]
        
        self.trades.append(trade)
    
    def update_prices(self, date: datetime, data_manager: DataManager):
        """更新持仓价格"""
        self.current_date = date
        for symbol, position in self.positions.items():
            price = data_manager.get_price(symbol, date, 'close')
            if not np.isnan(price):
                position.update_price(price)
    
    def get_total_value(self) -> float:
        """获取总资产"""
        position_value = sum(pos.market_value for pos in self.positions.values())
        return self.cash + position_value
    
    def get_total_position_ratio(self) -> float:
        """获取总仓位比例"""
        total_value = self.get_total_value()
        if total_value == 0:
            return 0
        position_value = sum(pos.market_value for pos in self.positions.values())
        return position_value / total_value
    
    def get_position_ratio(self, symbol: str) -> float:
        """获取单票仓位比例"""
        if symbol not in self.positions:
            return 0
        total_value = self.get_total_value()
        if total_value == 0:
            return 0
        return self.positions[symbol].market_value / total_value
    
    def record_daily_value(self, date: datetime):
        """记录每日净值"""
        self.daily_values.append({
            'date': date,
            'total_value': self.get_total_value(),
            'cash': self.cash,
            'position_value': self.get_total_value() - self.cash,
            'position_count': len(self.positions),
            'positions': {s: p.quantity for s, p in self.positions.items()}
        })
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """获取持仓"""
        return self.positions.get(symbol)

# ============================================================================
# 4. 风控模块
# ============================================================================

class RiskManager:
    """风险管理器 - 检查各种风控条件"""
    
    def __init__(self, config: BacktestConfig):
        self.config = config
    
    def check_position_limits(self, portfolio: Portfolio, symbol: str, 
                               action: str, quantity: int, price: float) -> Tuple[bool, str]:
        """检查仓位限制"""
        
        # 检查总仓位
        total_position = portfolio.get_total_position_ratio()
        if action == 'buy':
            new_position = total_position + (quantity * price / portfolio.get_total_value())
            if new_position > self.config.max_total_position:
                return False, f"总仓位超限: {new_position:.2%} > {self.config.max_total_position:.2%}"
        
        # 检查单票仓位
        single_position = portfolio.get_position_ratio(symbol)
        if action == 'buy':
            new_single = single_position + (quantity * price / portfolio.get_total_value())
            if new_single > self.config.max_single_position:
                return False, f"单票仓位超限: {new_single:.2%} > {self.config.max_single_position:.2%}"
        
        return True, "OK"
    
    def check_stop_loss(self, position: Position, current_price: float) -> bool:
        """检查是否触发止损"""
        if position.avg_cost == 0:
            return False
        loss_pct = (current_price - position.avg_cost) / position.avg_cost
        return loss_pct <= -self.config.stop_loss_pct
    
    def check_time_stop(self, position: Position, current_date: datetime) -> bool:
        """检查是否触发时间止损"""
        if position.entry_date is None:
            return False
        holding_days = (current_date - position.entry_date).days
        return holding_days >= self.config.time_stop_days
    
    def check_take_profit(self, position: Position, current_price: float) -> Tuple[bool, str]:
        """检查是否触发止盈"""
        if position.avg_cost == 0:
            return False, ""
        
        profit_pct = (current_price - position.avg_cost) / position.avg_cost
        
        # 一级止盈
        if profit_pct >= self.config.take_profit_2:
            return True, "二级止盈"
        
        if profit_pct >= self.config.take_profit_1:
            return True, "一级止盈"
        
        # 移动止盈
        if position.max_price > position.avg_cost * (1 + self.config.take_profit_1):
            trailing_stop_price = position.max_price * (1 - self.config.trailing_stop)
            if current_price <= trailing_stop_price:
                return True, "移动止盈"
        
        return False, ""
    
    def check_ndw_exit(self, signal: Signal) -> Tuple[bool, str]:
        """检查NDW退出信号"""
        if signal.ndw >= self.config.ndw_exit_full:
            return True, "NDW清仓"
        elif signal.ndw >= self.config.ndw_exit_half:
            return True, "NDW减仓50%"
        return False, ""

# ============================================================================
# 5. 执行模块
# ============================================================================

class ExecutionEngine:
    """执行引擎 - 处理订单执行"""
    
    def __init__(self, config: BacktestConfig, data_manager: DataManager):
        self.config = config
        self.data_manager = data_manager
    
    def execute_order(self, date: datetime, symbol: str, 
                      action: str, target_value: float) -> Optional[Trade]:
        """
        执行订单
        
        Args:
            date: 交易日期
            symbol: 股票代码
            action: 'buy' 或 'sell'
            target_value: 目标交易金额
        
        Returns:
            Trade对象或None（如果无法执行）
        """
        
        # 检查可交易性
        if not self.data_manager.is_tradable(symbol, date, action):
            return None
        
        # 获取价格（使用开盘价）
        price = self.data_manager.get_price(symbol, date, 'open')
        if np.isnan(price):
            return None
        
        # 应用滑点
        if action == 'buy':
            executed_price = price * (1 + self.config.slippage)
        else:
            executed_price = price * (1 - self.config.slippage)
        
        # 计算数量（100股为单位）
        quantity = int(target_value / executed_price / 100) * 100
        
        if quantity == 0:
            return None
        
        # 计算交易成本
        trade_value = quantity * executed_price
        commission = max(trade_value * self.config.commission_rate, 
                        self.config.min_commission)
        slippage_cost = trade_value * self.config.slippage
        
        if action == 'sell':
            stamp_duty = trade_value * self.config.stamp_duty
            commission += stamp_duty
        
        return Trade(
            date=date,
            symbol=symbol,
            action=action,
            quantity=quantity,
            price=executed_price,
            commission=commission,
            slippage=slippage_cost,
            reason=""
        )
    
    def execute_batch_entry(self, date: datetime, symbol: str, 
                           total_value: float, batch_num: int) -> List[Trade]:
        """分批建仓"""
        trades = []
        batch_value = total_value / self.config.entry_batches
        
        for i in range(batch_num):
            trade = self.execute_order(date, symbol, 'buy', batch_value)
            if trade:
                trade.reason = f"分批建仓第{i+1}批"
                trades.append(trade)
        
        return trades

# ============================================================================
# 6. 回测引擎主类
# ============================================================================

class BacktestEngine:
    """回测引擎 - 主控制类"""
    
    def __init__(self, config: BacktestConfig):
        self.config = config
        self.data_manager = DataManager(config)
        self.risk_manager = RiskManager(config)
        self.execution_engine: Optional[ExecutionEngine] = None
        self.portfolio: Optional[Portfolio] = None
        self.results: Dict = {}
        
        # 跟踪状态
        self.entry_batches_done: Dict[str, int] = {}  # 已完成的建仓批次数
    
    def initialize(self, symbols: List[str], initial_capital: float = 1000000,
                   price_data_path: str = None, signal_data_path: str = None):
        """初始化回测"""
        print("Initializing backtest engine...")
        
        # 加载数据
        self.data_manager.load_data(symbols, price_data_path, signal_data_path)
        
        # 初始化执行引擎
        self.execution_engine = ExecutionEngine(self.config, self.data_manager)
        
        # 初始化组合
        self.portfolio = Portfolio(initial_capital)
        
        print(f"Initial capital: {initial_capital:,.0f}")
        print(f"Symbols: {len(symbols)}")
    
    def run(self) -> Dict:
        """运行回测"""
        print("\nRunning backtest...")
        
        trading_days = self.data_manager.trading_days
        
        for i, date in enumerate(trading_days):
            if i % 63 == 0:  # 每季度输出进度
                print(f"  Progress: {date.strftime('%Y-%m-%d')} ({i}/{len(trading_days)})")
            
            # 1. 更新持仓价格
            self.portfolio.update_prices(date, self.data_manager)
            
            # 2. 检查退出信号（止损、止盈、NDW）
            self._check_exits(date)
            
            # 3. 检查建仓信号
            self._check_entries(date)
            
            # 4. 记录每日净值
            self.portfolio.record_daily_value(date)
        
        # 计算回测结果
        self.results = self._calculate_results()
        
        print("\nBacktest completed!")
        self._print_summary()
        
        return self.results
    
    def _check_entries(self, date: datetime):
        """检查建仓信号"""
        for symbol in self.data_manager.price_data.keys():
            # 获取信号
            signal = self.data_manager.get_signal(symbol, date)
            
            if signal is None:
                continue
            
            # 检查是否为有效建仓信号
            if not signal.is_valid_entry(self.config.entry_threshold):
                continue
            
            # 检查是否已有持仓
            if symbol in self.portfolio.positions:
                continue
            
            # 检查风控
            batch_value = self.portfolio.get_total_value() * self.config.batch_size
            can_trade, reason = self.risk_manager.check_position_limits(
                self.portfolio, symbol, 'buy', 
                int(batch_value / 10000),  # 估算数量
                self.data_manager.get_price(symbol, date, 'close')
            )
            
            if not can_trade:
                continue
            
            # 执行分批建仓
            total_value = batch_value * self.config.entry_batches
            trades = self.execution_engine.execute_batch_entry(
                date, symbol, total_value, self.config.entry_batches
            )
            
            for trade in trades:
                if trade:
                    trade.reason = f"SignalScore={signal.signal_score:.3f}"
                    self.portfolio.update_position(trade)
    
    def _check_exits(self, date: datetime):
        """检查退出信号"""
        positions_to_exit = []
        
        for symbol, position in self.portfolio.positions.items():
            signal = self.data_manager.get_signal(symbol, date)
            current_price = position.current_price
            
            # 检查止损
            if self.risk_manager.check_stop_loss(position, current_price):
                positions_to_exit.append((symbol, '止损', 1.0))
                continue
            
            # 检查时间止损
            if self.risk_manager.check_time_stop(position, date):
                positions_to_exit.append((symbol, '时间止损', 1.0))
                continue
            
            # 检查止盈
            should_exit, reason = self.risk_manager.check_take_profit(
                position, current_price
            )
            if should_exit:
                positions_to_exit.append((symbol, reason, 1.0))
                continue
            
            # 检查NDW信号
            if signal:
                should_exit, reason = self.risk_manager.check_ndw_exit(signal)
                if should_exit:
                    if '清仓' in reason:
                        positions_to_exit.append((symbol, reason, 1.0))
                    else:
                        positions_to_exit.append((symbol, reason, 0.5))
        
        # 执行退出
        for symbol, reason, ratio in positions_to_exit:
            position = self.portfolio.positions[symbol]
            exit_value = position.market_value * ratio
            
            trade = self.execution_engine.execute_order(
                date, symbol, 'sell', exit_value
            )
            if trade:
                trade.reason = reason
                self.portfolio.update_position(trade)
    
    def _calculate_results(self) -> Dict:
        """计算回测结果"""
        daily_values = pd.DataFrame(self.portfolio.daily_values)
        daily_values['return'] = daily_values['total_value'].pct_change()
        
        # 计算各项指标
        results = {
            # 基本收益指标
            'initial_capital': self.portfolio.initial_capital,
            'final_value': daily_values['total_value'].iloc[-1],
            'total_return': (daily_values['total_value'].iloc[-1] / 
                           daily_values['total_value'].iloc[0] - 1),
            'annual_return': self._calculate_annual_return(daily_values),
            
            # 风险指标
            'volatility': daily_values['return'].std() * np.sqrt(252),
            'max_drawdown': self._calculate_max_drawdown(daily_values),
            'sharpe_ratio': self._calculate_sharpe_ratio(daily_values),
            'sortino_ratio': self._calculate_sortino_ratio(daily_values),
            'calmar_ratio': self._calculate_calmar_ratio(daily_values),
            
            # 交易指标
            'total_trades': len(self.portfolio.trades),
            'winning_trades': self._count_winning_trades(),
            'win_rate': self._calculate_win_rate(),
            'profit_factor': self._calculate_profit_factor(),
            
            # 时间序列
            'equity_curve': daily_values.to_dict('records'),
        }
        
        return results
    
    def _calculate_annual_return(self, df: pd.DataFrame) -> float:
        """计算年化收益率"""
        n_days = len(df)
        n_years = n_days / 252
        total_return = df['total_value'].iloc[-1] / df['total_value'].iloc[0]
        return total_return ** (1/n_years) - 1
    
    def _calculate_max_drawdown(self, df: pd.DataFrame) -> float:
        """计算最大回撤"""
        cummax = df['total_value'].cummax()
        drawdown = (df['total_value'] - cummax) / cummax
        return drawdown.min()
    
    def _calculate_sharpe_ratio(self, df: pd.DataFrame, risk_free: float = 0.03) -> float:
        """计算夏普比率"""
        excess_return = df['return'].mean() * 252 - risk_free
        volatility = df['return'].std() * np.sqrt(252)
        return excess_return / volatility if volatility > 0 else 0
    
    def _calculate_sortino_ratio(self, df: pd.DataFrame, risk_free: float = 0.03) -> float:
        """计算索提诺比率"""
        excess_return = df['return'].mean() * 252 - risk_free
        downside_returns = df[df['return'] < 0]['return']
        downside_std = downside_returns.std() * np.sqrt(252) if len(downside_returns) > 0 else 0
        return excess_return / downside_std if downside_std > 0 else 0
    
    def _calculate_calmar_ratio(self, df: pd.DataFrame) -> float:
        """计算卡玛比率"""
        annual_return = self._calculate_annual_return(df)
        max_dd = abs(self._calculate_max_drawdown(df))
        return annual_return / max_dd if max_dd > 0 else 0
    
    def _count_winning_trades(self) -> int:
        """统计盈利交易次数"""
        winning = 0
        for trade in self.portfolio.trades:
            if trade.action == 'sell':
                # 找到对应的买入交易
                buy_trades = [t for t in self.portfolio.trades 
                             if t.symbol == trade.symbol and t.action == 'buy']
                if buy_trades:
                    avg_buy_price = np.mean([t.price for t in buy_trades])
                    if trade.price > avg_buy_price:
                        winning += 1
        return winning
    
    def _calculate_win_rate(self) -> float:
        """计算胜率"""
        sell_trades = [t for t in self.portfolio.trades if t.action == 'sell']
        if not sell_trades:
            return 0
        return self._count_winning_trades() / len(sell_trades)
    
    def _calculate_profit_factor(self) -> float:
        """计算盈亏比"""
        profits = []
        losses = []
        
        for trade in self.portfolio.trades:
            if trade.action == 'sell':
                buy_trades = [t for t in self.portfolio.trades 
                             if t.symbol == trade.symbol and t.action == 'buy']
                if buy_trades:
                    avg_buy_price = np.mean([t.price for t in buy_trades])
                    pnl = (trade.price - avg_buy_price) * trade.quantity
                    if pnl > 0:
                        profits.append(pnl)
                    else:
                        losses.append(abs(pnl))
        
        if not losses:
            return float('inf') if profits else 0
        return sum(profits) / sum(losses)
    
    def _print_summary(self):
        """打印回测摘要"""
        r = self.results
        print("\n" + "="*60)
        print("回测结果摘要")
        print("="*60)
        print(f"初始资金:     {r['initial_capital']:>15,.0f}")
        print(f"最终资金:     {r['final_value']:>15,.0f}")
        print(f"总收益率:     {r['total_return']:>15.2%}")
        print(f"年化收益率:   {r['annual_return']:>15.2%}")
        print(f"波动率:       {r['volatility']:>15.2%}")
        print(f"最大回撤:     {r['max_drawdown']:>15.2%}")
        print(f"夏普比率:     {r['sharpe_ratio']:>15.2f}")
        print(f"索提诺比率:   {r['sortino_ratio']:>15.2f}")
        print(f"卡玛比率:     {r['calmar_ratio']:>15.2f}")
        print(f"总交易次数:   {r['total_trades']:>15,}")
        print(f"盈利次数:     {r['winning_trades']:>15,}")
        print(f"胜率:         {r['win_rate']:>15.2%}")
        print(f"盈亏比:       {r['profit_factor']:>15.2f}")
        print("="*60)

# ============================================================================
# 7. 过拟合检测模块
# ============================================================================

class OverfittingDetector:
    """过拟合检测器"""
    
    @staticmethod
    def calculate_pbo(returns_matrix: np.ndarray, n_splits: int = 4) -> Tuple[float, np.ndarray]:
        """
        计算概率过拟合 (Probability of Backtest Overfitting)
        
        基于CSCV (Combinatorially Symmetric Cross-Validation) 方法
        参考: Bailey et al. (2017) "The Probability of Backtest Overfitting"
        
        Args:
            returns_matrix: shape (n_periods, n_strategies)
            n_splits: 数据分割数
        
        Returns:
            pbo: 过拟合概率 [0, 1]
            logits: 逻辑值分布
        """
        n_periods, n_strategies = returns_matrix.shape
        
        # 分割数据
        splits = np.array_split(returns_matrix, 2 * n_splits)
        
        # 生成所有组合
        from itertools import combinations
        combos = list(combinations(range(2 * n_splits), n_splits))
        
        logits = []
        for combo in combos:
            # 训练集和测试集
            train_idx = list(combo)
            test_idx = [i for i in range(2 * n_splits) if i not in combo]
            
            train_returns = np.vstack([splits[i] for i in train_idx])
            test_returns = np.vstack([splits[i] for i in test_idx])
            
            # 计算夏普比率
            train_sharpe = (np.mean(train_returns, axis=0) / 
                           (np.std(train_returns, axis=0) + 1e-10))
            test_sharpe = (np.mean(test_returns, axis=0) / 
                          (np.std(test_returns, axis=0) + 1e-10))
            
            # 找训练集最优策略
            best_train_idx = np.argmax(train_sharpe)
            
            # 计算测试集排名
            test_ranks = np.argsort(np.argsort(test_sharpe))
            rank = test_ranks[best_train_idx]
            
            # 计算logit
            if rank == 0:
                logit = -np.inf
            elif rank == n_strategies - 1:
                logit = np.inf
            else:
                logit = np.log(rank / (n_strategies - 1 - rank))
            
            logits.append(logit)
        
        logits = np.array(logits)
        pbo = np.sum(logits > 0) / len(logits)
        
        return pbo, logits
    
    @staticmethod
    def calculate_deflated_sharpe(returns: np.ndarray, 
                                   trials: int = 100,
                                   skewness: float = None, 
                                   kurtosis: float = None) -> float:
        """
        计算Deflated Sharpe Ratio
        
        参考: Bailey & Lopez de Prado (2014)
        
        Args:
            returns: 策略收益率序列
            trials: 尝试的策略数量
            skewness: 收益率偏度
            kurtosis: 收益率峰度
        
        Returns:
            dsr: Deflated Sharpe Ratio
        """
        sr = np.mean(returns) / (np.std(returns) + 1e-10) * np.sqrt(252)
        
        if skewness is None:
            skewness = pd.Series(returns).skew()
        if kurtosis is None:
            kurtosis = pd.Series(returns).kurtosis()
        
        # 简化DSR计算
        dsr = sr * np.sqrt(1 - skewness * sr + (kurtosis - 1) / 4 * sr**2)
        
        return dsr
    
    @staticmethod
    def is_oos_ratio(sharpe_is: float, sharpe_oos: float) -> float:
        """计算样本内/样本外夏普比率"""
        if sharpe_is == 0:
            return 0
        return sharpe_oos / sharpe_is

# ============================================================================
# 8. 使用示例
# ============================================================================

def run_backtest_example():
    """回测示例"""
    # 配置
    config = BacktestConfig(
        start_date='2020-01-01',
        end_date='2024-12-31',
        commission_rate=0.00025,
        slippage=0.001,
        entry_threshold=0.15,
        stop_loss_pct=0.07,
        time_stop_days=5,
    )
    
    # 初始化引擎
    engine = BacktestEngine(config)
    
    # 股票池（示例）
    symbols = ['000001.SZ', '000002.SZ', '600000.SH', '600519.SH', '000858.SZ']
    
    # 初始化
    engine.initialize(symbols, initial_capital=1000000)
    
    # 运行回测
    results = engine.run()
    
    return results

if __name__ == '__main__':
    results = run_backtest_example()
