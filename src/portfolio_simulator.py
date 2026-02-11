# -*- coding: utf-8 -*-
"""
模拟持仓模块
============
模拟交易，追踪持仓和收益

功能:
1. 模拟建仓/加仓/减仓/清仓
2. 追踪持仓状态和浮动盈亏
3. 记录交易历史
4. 应用止损/止盈规则
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
from enum import Enum
import json
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class TradeAction(Enum):
    """交易动作"""
    BUY = "买入"
    SELL = "卖出"
    HOLD = "持有"


@dataclass
class Position:
    """持仓"""
    code: str
    name: str
    narrative: str           # 所属叙事
    shares: int = 0          # 持仓股数
    avg_cost: float = 0.0    # 平均成本
    current_price: float = 0.0
    entry_date: str = ""     # 建仓日期
    last_update: str = ""
    
    @property
    def market_value(self) -> float:
        """市值"""
        return self.shares * self.current_price
    
    @property
    def cost_value(self) -> float:
        """成本"""
        return self.shares * self.avg_cost
    
    @property
    def profit_loss(self) -> float:
        """浮动盈亏"""
        return self.market_value - self.cost_value
    
    @property
    def profit_loss_pct(self) -> float:
        """盈亏比例"""
        if self.cost_value == 0:
            return 0
        return (self.profit_loss / self.cost_value) * 100


@dataclass
class Trade:
    """交易记录"""
    code: str
    name: str
    action: TradeAction
    shares: int
    price: float
    amount: float
    reason: str
    narrative: str
    timestamp: str = field(default_factory=lambda: datetime.now().strftime('%Y-%m-%d %H:%M:%S'))


class PortfolioSimulator:
    """
    模拟持仓管理器
    
    使用 Kimi 风控参数:
    - 单票上限: 30%
    - 板块上限: 60%
    - 止损线: 7%
    - 时间止损: 5天
    """
    
    def __init__(self, initial_capital: float = 1000000):
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Position] = {}
        self.trades: List[Trade] = []
        self.history: List[Dict] = []
        
        # 风控参数（Kimi）
        self.stop_loss_pct = 0.07        # 止损7%
        self.time_stop_days = 5          # 时间止损5天
        self.single_stock_limit = 0.30   # 单票上限30%
        self.sector_limit = 0.60         # 板块上限60%
        self.max_position = 0.70         # 最大仓位70%
    
    # ==================== 交易操作 ====================
    
    def buy(self, code: str, name: str, price: float, 
            amount: float, narrative: str, reason: str = "") -> bool:
        """
        买入
        
        参数:
        - code: 股票代码
        - name: 股票名称
        - price: 买入价格
        - amount: 买入金额
        - narrative: 所属叙事
        - reason: 买入理由
        """
        # 风控检查
        if not self._check_buy_limits(code, amount, narrative):
            return False
        
        # 计算股数（100股整数倍）
        shares = int(amount / price / 100) * 100
        if shares <= 0:
            logger.warning(f"买入金额不足一手")
            return False
        
        actual_amount = shares * price
        
        # 检查现金
        if actual_amount > self.cash:
            logger.warning(f"现金不足: 需要{actual_amount:.2f}, 可用{self.cash:.2f}")
            return False
        
        # 执行买入
        self.cash -= actual_amount
        
        if code in self.positions:
            # 加仓
            pos = self.positions[code]
            total_shares = pos.shares + shares
            pos.avg_cost = (pos.cost_value + actual_amount) / total_shares
            pos.shares = total_shares
            pos.current_price = price
            pos.last_update = datetime.now().strftime('%Y-%m-%d')
        else:
            # 新建仓
            self.positions[code] = Position(
                code=code,
                name=name,
                narrative=narrative,
                shares=shares,
                avg_cost=price,
                current_price=price,
                entry_date=datetime.now().strftime('%Y-%m-%d'),
                last_update=datetime.now().strftime('%Y-%m-%d')
            )
        
        # 记录交易
        trade = Trade(
            code=code,
            name=name,
            action=TradeAction.BUY,
            shares=shares,
            price=price,
            amount=actual_amount,
            reason=reason,
            narrative=narrative
        )
        self.trades.append(trade)
        
        logger.info(f"[BUY] {name}({code}) {shares}股 @ {price:.2f} = {actual_amount:.2f}")
        logger.info(f"      理由: {reason}")
        
        return True
    
    def sell(self, code: str, price: float, 
             shares: int = None, reason: str = "") -> bool:
        """
        卖出
        
        参数:
        - code: 股票代码
        - price: 卖出价格
        - shares: 卖出股数（None表示全部卖出）
        - reason: 卖出理由
        """
        if code not in self.positions:
            logger.warning(f"无持仓: {code}")
            return False
        
        pos = self.positions[code]
        
        # 确定卖出股数
        if shares is None or shares >= pos.shares:
            shares = pos.shares
            is_clear = True
        else:
            is_clear = False
        
        # 执行卖出
        amount = shares * price
        self.cash += amount
        
        # 记录交易
        trade = Trade(
            code=code,
            name=pos.name,
            action=TradeAction.SELL,
            shares=shares,
            price=price,
            amount=amount,
            reason=reason,
            narrative=pos.narrative
        )
        self.trades.append(trade)
        
        # 更新持仓
        if is_clear:
            del self.positions[code]
            logger.info(f"[SELL] 清仓 {pos.name}({code}) {shares}股 @ {price:.2f} = {amount:.2f}")
        else:
            pos.shares -= shares
            pos.current_price = price
            pos.last_update = datetime.now().strftime('%Y-%m-%d')
            logger.info(f"[SELL] 减仓 {pos.name}({code}) {shares}股 @ {price:.2f} = {amount:.2f}")
        
        logger.info(f"      理由: {reason}")
        
        return True
    
    # ==================== 风控检查 ====================
    
    def _check_buy_limits(self, code: str, amount: float, narrative: str) -> bool:
        """检查买入限制"""
        total_value = self.total_value
        
        # 1. 总仓位检查
        current_position_ratio = (total_value - self.cash) / total_value
        new_ratio = (total_value - self.cash + amount) / total_value
        
        if new_ratio > self.max_position:
            logger.warning(f"超出最大仓位限制: {new_ratio*100:.1f}% > {self.max_position*100:.0f}%")
            return False
        
        # 2. 单票限制检查
        current_stock_value = 0
        if code in self.positions:
            current_stock_value = self.positions[code].market_value
        
        if (current_stock_value + amount) / total_value > self.single_stock_limit:
            logger.warning(f"超出单票上限: {(current_stock_value + amount)/total_value*100:.1f}% > {self.single_stock_limit*100:.0f}%")
            return False
        
        # 3. 板块限制检查
        sector_value = sum(
            p.market_value for p in self.positions.values() 
            if p.narrative == narrative
        )
        
        if (sector_value + amount) / total_value > self.sector_limit:
            logger.warning(f"超出板块上限: {(sector_value + amount)/total_value*100:.1f}% > {self.sector_limit*100:.0f}%")
            return False
        
        return True
    
    def check_stop_loss(self, ndw_scores: Dict[str, float] = None,
                        narrative_stages: Dict[str, str] = None) -> List[Dict]:
        """
        全面止损止盈检查引擎
        
        五重保护机制:
        1. 硬止损: 亏损 ≥ 7% 立即清仓
        2. 时间止损: 持仓 ≥ 5天无盈利则清仓
        3. NDW预警止损: NDW > 0.6 减仓50%, > 0.8 清仓
        4. 移动止盈: 从最高点回撤 > 50% 则卖出
        5. 阶段止损: 叙事进入退潮/死亡期则减仓
        
        Args:
            ndw_scores: {叙事名: NDW分数}
            narrative_stages: {叙事名: 阶段名}
            
        Returns:
            需要操作的持仓列表
        """
        stop_loss_list = []
        ndw_scores = ndw_scores or {}
        narrative_stages = narrative_stages or {}
        
        today = datetime.now()
        
        for code, pos in self.positions.items():
            # ======= 1. 硬止损 (7%) =======
            if pos.profit_loss_pct <= -self.stop_loss_pct * 100:
                stop_loss_list.append({
                    'code': code,
                    'name': pos.name,
                    'reason': f'🔴 硬止损: 亏损{pos.profit_loss_pct:.1f}% > {self.stop_loss_pct*100:.0f}%',
                    'type': 'hard_stop',
                    'action': 'SELL_ALL',
                    'priority': 1
                })
                continue  # 硬止损优先级最高，不再检查其他条件
            
            # ======= 2. 时间止损 (5天) =======
            if pos.entry_date:
                try:
                    entry = datetime.strptime(pos.entry_date, '%Y-%m-%d')
                    holding_days = (today - entry).days
                    if holding_days >= self.time_stop_days and pos.profit_loss_pct <= 0:
                        stop_loss_list.append({
                            'code': code,
                            'name': pos.name,
                            'reason': f'⏰ 时间止损: 持仓{holding_days}天未盈利',
                            'type': 'time_stop',
                            'action': 'SELL_ALL',
                            'priority': 2
                        })
                        continue
                except:
                    pass
            
            # ======= 3. NDW预警止损 =======
            ndw = ndw_scores.get(pos.narrative, 0)
            if ndw > 0.8:
                stop_loss_list.append({
                    'code': code,
                    'name': pos.name,
                    'reason': f'🔴 NDW红色预警: {ndw:.2f} > 0.8，叙事断裂',
                    'type': 'ndw_danger',
                    'action': 'SELL_ALL',
                    'priority': 1
                })
                continue
            elif ndw > 0.6:
                stop_loss_list.append({
                    'code': code,
                    'name': pos.name,
                    'reason': f'🟠 NDW橙色预警: {ndw:.2f} > 0.6，减仓50%',
                    'type': 'ndw_warning',
                    'action': 'REDUCE_50',
                    'priority': 3
                })
            
            # ======= 4. 移动止盈（从最高盈利回撤>50%）=======
            # 追踪最高价（通过 max_price 字段）
            max_profit_pct = getattr(pos, '_max_profit_pct', pos.profit_loss_pct)
            if pos.profit_loss_pct > max_profit_pct:
                pos._max_profit_pct = pos.profit_loss_pct
                max_profit_pct = pos.profit_loss_pct
            
            if max_profit_pct > 10:  # 曾经盈利>10%才启动移动止盈
                drawdown_from_peak = max_profit_pct - pos.profit_loss_pct
                if drawdown_from_peak > max_profit_pct * 0.5:  # 从最高点回撤>50%
                    stop_loss_list.append({
                        'code': code,
                        'name': pos.name,
                        'reason': f'📉 移动止盈: 从最高{max_profit_pct:.1f}%回撤至{pos.profit_loss_pct:.1f}%',
                        'type': 'trailing_stop',
                        'action': 'SELL_ALL',
                        'priority': 2
                    })
            
            # ======= 5. 阶段止损 =======
            stage = narrative_stages.get(pos.narrative, '')
            if stage in ['退潮期', '死亡期']:
                stop_loss_list.append({
                    'code': code,
                    'name': pos.name,
                    'reason': f'⚠️ 阶段止损: {pos.narrative}已进入{stage}',
                    'type': 'stage_stop',
                    'action': 'REDUCE_50' if stage == '退潮期' else 'SELL_ALL',
                    'priority': 3
                })
            
            # ======= 目标止盈 (20%) =======
            if pos.profit_loss_pct >= 20:
                stop_loss_list.append({
                    'code': code,
                    'name': pos.name,
                    'reason': f'🎯 目标止盈: 盈利{pos.profit_loss_pct:.1f}% ≥ 20%',
                    'type': 'target_profit',
                    'action': 'REDUCE_50',
                    'priority': 4
                })
        
        # 按优先级排序
        stop_loss_list.sort(key=lambda x: x.get('priority', 99))
        
        return stop_loss_list
    
    # ==================== 仓位管理矩阵 (R1-R5) ====================
    
    def calculate_position_size(self, signal_score: float, market_cycle: str,
                                 risk_level: str = 'R3', 
                                 leader_score: float = 0) -> Dict:
        """
        仓位管理矩阵 - 综合计算建议仓位
        
        输入:
        - signal_score: 信号强度 (0-1)
        - market_cycle: 情绪周期 (冰点期/启动期/发酵期/高潮期/退潮期/混沌期)
        - risk_level: 风险等级 (R1-R5)
        - leader_score: 龙头评分 (0-100)
        
        输出:
        - 建议仓位百分比和分批计划
        
        仓位矩阵:
        Signal/Cycle | 启动期 | 发酵期 | 高潮期 | 混沌期
        强(>0.5)     |  40%   |  60%   |  30%   |  20%
        标准(>0.3)   |  35%   |  50%   |  20%   |  10%
        参考(>0.15)  |  20%   |  30%   |  10%   |   5%
        弱(<0.15)    |   0%   |   0%   |   0%   |   0%
        
        风险调整因子:
        R1(低风险): ×1.2
        R2(中低): ×1.1
        R3(中): ×1.0
        R4(高): ×0.5
        R5(极端): ×0 (禁止开仓)
        """
        # 周期不允许开仓
        if market_cycle in ['冰点期', '退潮期']:
            return {
                'position_pct': 0,
                'position_amount': 0,
                'base_pct': 0,
                'signal_label': '无信号',
                'risk_level': risk_level,
                'risk_factor': 0,
                'leader_bonus': 0,
                'market_cycle': market_cycle,
                'batch_plan': [],
                'reason': f'{market_cycle}不允许开仓',
                'risk_adjusted': True
            }
        
        # 查询仓位矩阵
        matrix = {
            '启动期': {0.5: 0.40, 0.3: 0.35, 0.15: 0.20},
            '发酵期': {0.5: 0.60, 0.3: 0.50, 0.15: 0.30},
            '高潮期': {0.5: 0.30, 0.3: 0.20, 0.15: 0.10},
            '混沌期': {0.5: 0.20, 0.3: 0.10, 0.15: 0.05},
        }
        
        cycle_matrix = matrix.get(market_cycle, matrix['混沌期'])
        
        # 确定基础仓位
        base_pct = 0
        signal_label = '无信号'
        if signal_score >= 0.5:
            base_pct = cycle_matrix[0.5]
            signal_label = '强信号'
        elif signal_score >= 0.3:
            base_pct = cycle_matrix[0.3]
            signal_label = '标准信号'
        elif signal_score >= 0.15:
            base_pct = cycle_matrix[0.15]
            signal_label = '参考信号'
        
        # 风险调整因子
        risk_factors = {
            'R1': 1.2, 'R2': 1.1, 'R3': 1.0, 'R4': 0.5, 'R5': 0
        }
        risk_factor = risk_factors.get(risk_level, 1.0)
        
        # 龙头加成 (龙头评分>70可加成10%)
        leader_bonus = 0.10 if leader_score > 70 else 0
        
        # 最终仓位
        final_pct = min(base_pct * risk_factor + leader_bonus, self.max_position)
        
        # 分批建仓计划 (50% - 30% - 20%)
        batch_plan = []
        if final_pct > 0:
            batch_plan = [
                {'batch': 1, 'ratio': 0.50, 'amount_pct': final_pct * 0.50, 
                 'condition': '确认龙头，首次建仓'},
                {'batch': 2, 'ratio': 0.30, 'amount_pct': final_pct * 0.30,
                 'condition': '缩量回调不破5日线，加仓'},
                {'batch': 3, 'ratio': 0.20, 'amount_pct': final_pct * 0.20,
                 'condition': '放量突破前高，满仓'}
            ]
        
        return {
            'position_pct': round(final_pct, 4),
            'position_amount': round(self.total_value * final_pct, 2),
            'base_pct': base_pct,
            'signal_label': signal_label,
            'risk_level': risk_level,
            'risk_factor': risk_factor,
            'leader_bonus': leader_bonus,
            'market_cycle': market_cycle,
            'batch_plan': batch_plan,
            'reason': f'{signal_label}×{market_cycle}={base_pct*100:.0f}% ×R{risk_level[-1]}风控={final_pct*100:.1f}%'
        }
    
    # ==================== 状态查询 ====================
    
    @property
    def total_value(self) -> float:
        """总资产"""
        position_value = sum(p.market_value for p in self.positions.values())
        return self.cash + position_value
    
    @property
    def total_profit_loss(self) -> float:
        """总盈亏"""
        return self.total_value - self.initial_capital
    
    @property
    def total_profit_loss_pct(self) -> float:
        """总收益率"""
        return (self.total_profit_loss / self.initial_capital) * 100
    
    @property
    def position_ratio(self) -> float:
        """仓位比例"""
        return (self.total_value - self.cash) / self.total_value
    
    def update_prices(self, prices: Dict[str, float]):
        """更新持仓价格"""
        for code, price in prices.items():
            if code in self.positions:
                self.positions[code].current_price = price
                self.positions[code].last_update = datetime.now().strftime('%Y-%m-%d')
    
    def get_summary(self) -> Dict:
        """获取持仓汇总"""
        return {
            'initial_capital': self.initial_capital,
            'cash': round(self.cash, 2),
            'total_value': round(self.total_value, 2),
            'position_value': round(self.total_value - self.cash, 2),
            'total_profit_loss': round(self.total_profit_loss, 2),
            'total_profit_loss_pct': round(self.total_profit_loss_pct, 2),
            'position_ratio': round(self.position_ratio * 100, 1),
            'position_count': len(self.positions),
            'trade_count': len(self.trades)
        }
    
    def get_positions_detail(self) -> List[Dict]:
        """获取持仓明细"""
        details = []
        for code, pos in self.positions.items():
            details.append({
                'code': pos.code,
                'name': pos.name,
                'narrative': pos.narrative,
                'shares': pos.shares,
                'avg_cost': round(pos.avg_cost, 2),
                'current_price': round(pos.current_price, 2),
                'market_value': round(pos.market_value, 2),
                'profit_loss': round(pos.profit_loss, 2),
                'profit_loss_pct': round(pos.profit_loss_pct, 2),
                'entry_date': pos.entry_date
            })
        return details
    
    def print_summary(self):
        """打印持仓汇总"""
        summary = self.get_summary()
        
        print("\n" + "=" * 60)
        print("模拟持仓汇总")
        print("=" * 60)
        print(f"初始资金: {summary['initial_capital']:,.2f}")
        print(f"当前现金: {summary['cash']:,.2f}")
        print(f"持仓市值: {summary['position_value']:,.2f}")
        print(f"总资产:   {summary['total_value']:,.2f}")
        print(f"总盈亏:   {summary['total_profit_loss']:+,.2f} ({summary['total_profit_loss_pct']:+.2f}%)")
        print(f"仓位比例: {summary['position_ratio']:.1f}%")
        print(f"持仓数量: {summary['position_count']}")
        print(f"交易次数: {summary['trade_count']}")
        
        if self.positions:
            print("\n持仓明细:")
            print("-" * 60)
            for detail in self.get_positions_detail():
                pnl_str = f"{detail['profit_loss']:+,.2f} ({detail['profit_loss_pct']:+.1f}%)"
                print(f"  {detail['name']}({detail['code']})")
                print(f"    叙事: {detail['narrative']}")
                print(f"    持仓: {detail['shares']}股 @ {detail['avg_cost']:.2f}")
                print(f"    现价: {detail['current_price']:.2f} | 盈亏: {pnl_str}")
        
        print("=" * 60)
    
    def save_state(self, filepath: str):
        """保存状态到文件"""
        state = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'summary': self.get_summary(),
            'positions': self.get_positions_detail(),
            'trades': [
                {
                    'code': t.code,
                    'name': t.name,
                    'action': t.action.value,
                    'shares': t.shares,
                    'price': t.price,
                    'amount': t.amount,
                    'reason': t.reason,
                    'narrative': t.narrative,
                    'timestamp': t.timestamp
                }
                for t in self.trades
            ]
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        
        logger.info(f"持仓状态已保存: {filepath}")


def test_simulator():
    """测试模拟器"""
    print("\n" + "=" * 60)
    print("测试模拟持仓")
    print("=" * 60)
    
    sim = PortfolioSimulator(initial_capital=1000000)
    
    # 模拟建仓
    sim.buy(
        code='600118',
        name='中国卫星',
        price=28.50,
        amount=100000,
        narrative='商业航天',
        reason='商业航天发酵期，SignalScore=0.42'
    )
    
    sim.buy(
        code='688256',
        name='寒武纪',
        price=180.00,
        amount=80000,
        narrative='AI算力',
        reason='AI算力启动期，SignalScore=0.31'
    )
    
    # 模拟价格变动
    sim.update_prices({
        '600118': 30.20,  # 涨6%
        '688256': 175.00  # 跌2.8%
    })
    
    # 打印汇总
    sim.print_summary()
    
    # 检查止损
    stop_list = sim.check_stop_loss()
    if stop_list:
        print("\n止损预警:")
        for s in stop_list:
            print(f"  {s['name']}: {s['reason']}")


if __name__ == "__main__":
    test_simulator()
