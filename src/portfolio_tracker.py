# -*- coding: utf-8 -*-
"""
模拟账户持续跟踪模块
====================
基于 SQLite 持久化的模拟账户管理器，支持跨会话保存状态。

核心功能:
1. 持久化持仓管理 - 买入/卖出/加仓/减仓，所有操作写入 SQLite
2. 每日自动更新   - 从 akshare 获取最新价格，更新所有持仓市值
3. 风控检查引擎   - 硬止损7%/时间止损5天/NDW预警/移动止盈/阶段止损
4. 每日快照记录   - 自动保存每日账户状态，用于绩效追踪
5. 仓位管理矩阵   - 基于信号强度×市场周期×风险等级的动态仓位

数据持久化:
- portfolio_meta: 账户基本信息
- portfolio_positions: 当前持仓
- portfolio_trades: 交易历史
- portfolio_snapshots: 每日快照

依赖:
- data_cache.py (SQLite存储)
- akshare (实时行情)
- portfolio_simulator.py (风控参数)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# 加载网络配置
try:
    import network_config
except:
    pass

import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

import akshare as ak
import pandas as pd

from data_cache import get_cache, DataCache

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


# ==================== 常量 ====================

DEFAULT_ACCOUNT_ID = "sim_main"
DEFAULT_ACCOUNT_NAME = "叙事猎人模拟账户"
DEFAULT_INITIAL_CAPITAL = 1_000_000.0

# 风控参数 (Kimi白皮书)
STOP_LOSS_PCT = 0.07          # 硬止损 7%
TIME_STOP_DAYS = 5            # 时间止损 5天无盈利
SINGLE_STOCK_LIMIT = 0.30     # 单票上限 30%
SECTOR_LIMIT = 0.60           # 板块上限 60%
MAX_POSITION = 0.70           # 最大总仓位 70%
TRAILING_STOP_TRIGGER = 10.0  # 移动止盈启动阈值: 曾盈利>10%
TRAILING_STOP_RATIO = 0.50    # 移动止盈回撤比: 从最高回撤>50%

# 仓位管理矩阵 (信号强度 × 市场周期)
POSITION_MATRIX = {
    '启动期': {0.5: 0.40, 0.3: 0.35, 0.15: 0.20},
    '发酵期': {0.5: 0.60, 0.3: 0.50, 0.15: 0.30},
    '高潮期': {0.5: 0.30, 0.3: 0.20, 0.15: 0.10},
    '混沌期': {0.5: 0.20, 0.3: 0.10, 0.15: 0.05},
}

RISK_FACTORS = {'R1': 1.2, 'R2': 1.1, 'R3': 1.0, 'R4': 0.5, 'R5': 0.0}


# ==================== 持久化持仓跟踪器 ====================

class PortfolioTracker:
    """
    持久化模拟持仓跟踪器
    
    所有操作自动写入 SQLite，支持跨会话恢复。
    每次启动时从数据库加载上次保存的状态。
    """
    
    def __init__(self, account_id: str = DEFAULT_ACCOUNT_ID,
                 account_name: str = DEFAULT_ACCOUNT_NAME,
                 initial_capital: float = DEFAULT_INITIAL_CAPITAL):
        self.account_id = account_id
        self.account_name = account_name
        self.cache: DataCache = get_cache()
        
        # 尝试从数据库加载已有账户
        meta = self.cache.get_portfolio_meta(account_id)
        if meta:
            self.initial_capital = meta['initial_capital']
            self.cash = meta['cash']
            logger.info(f"从数据库恢复账户 [{account_name}]: "
                       f"初始资金={self.initial_capital:,.0f}, 当前现金={self.cash:,.2f}")
        else:
            self.initial_capital = initial_capital
            self.cash = initial_capital
            self._save_meta()
            logger.info(f"创建新账户 [{account_name}]: 初始资金={initial_capital:,.0f}")
        
        # 从数据库加载持仓
        self._positions: Dict[str, Dict] = {}
        self._load_positions()
        
        # 实时价格缓存
        self._price_cache: Dict[str, float] = {}
    
    # ==================== 持久化操作 ====================
    
    def _save_meta(self):
        """保存账户元数据到 DB"""
        self.cache.save_portfolio_meta(
            self.account_id, self.account_name,
            self.initial_capital, self.cash
        )
    
    def _load_positions(self):
        """从 DB 加载所有持仓"""
        positions = self.cache.get_positions(self.account_id)
        self._positions = {}
        for p in positions:
            self._positions[p['stock_code']] = p
        if self._positions:
            logger.info(f"  已加载 {len(self._positions)} 个持仓")
    
    def _save_position(self, pos: Dict):
        """保存单个持仓到 DB"""
        self.cache.save_position(self.account_id, pos)
    
    def _delete_position(self, stock_code: str):
        """从 DB 删除持仓"""
        self.cache.delete_position(self.account_id, stock_code)
    
    def _save_trade(self, trade: Dict):
        """保存交易记录到 DB"""
        self.cache.save_trade(self.account_id, trade)
    
    # ==================== 交易操作 ====================
    
    def buy(self, code: str, name: str, price: float, amount: float,
            narrative: str = "", reason: str = "",
            signal_score: float = 0, risk_level: str = "R3") -> bool:
        """
        买入操作 (自动持久化)
        
        Args:
            code: 股票代码 (6位)
            name: 股票名称
            price: 买入价格
            amount: 买入金额
            narrative: 所属叙事
            reason: 买入理由
            signal_score: 信号评分
            risk_level: 风险等级
            
        Returns:
            bool: 是否成功
        """
        # 1. 风控检查
        total_val = self.total_value
        
        # 仓位上限检查
        current_pos_ratio = (total_val - self.cash) / total_val if total_val > 0 else 0
        new_ratio = (total_val - self.cash + amount) / total_val if total_val > 0 else 0
        if new_ratio > MAX_POSITION:
            logger.warning(f"[风控] 超出最大仓位: {new_ratio*100:.1f}% > {MAX_POSITION*100:.0f}%")
            return False
        
        # 单票上限检查
        current_stock_val = 0
        if code in self._positions:
            p = self._positions[code]
            current_stock_val = p['shares'] * p['current_price']
        if total_val > 0 and (current_stock_val + amount) / total_val > SINGLE_STOCK_LIMIT:
            logger.warning(f"[风控] 超出单票上限: "
                         f"{(current_stock_val + amount)/total_val*100:.1f}% > {SINGLE_STOCK_LIMIT*100:.0f}%")
            return False
        
        # 板块上限检查
        if narrative:
            sector_val = sum(
                p['shares'] * p['current_price']
                for p in self._positions.values() if p['narrative'] == narrative
            )
            if total_val > 0 and (sector_val + amount) / total_val > SECTOR_LIMIT:
                logger.warning(f"[风控] 超出板块上限: "
                             f"{(sector_val + amount)/total_val*100:.1f}% > {SECTOR_LIMIT*100:.0f}%")
                return False
        
        # 2. 计算股数 (100股整数倍)
        shares = int(amount / price / 100) * 100
        if shares <= 0:
            logger.warning("[交易] 买入金额不足一手")
            return False
        
        actual_amount = shares * price
        if actual_amount > self.cash:
            logger.warning(f"[交易] 现金不足: 需要{actual_amount:,.2f}, 可用{self.cash:,.2f}")
            return False
        
        # 3. 执行买入
        self.cash -= actual_amount
        today = datetime.now().strftime('%Y-%m-%d')
        
        if code in self._positions:
            # 加仓
            pos = self._positions[code]
            old_shares = pos['shares']
            old_cost = pos['avg_cost'] * old_shares
            new_total_shares = old_shares + shares
            pos['avg_cost'] = (old_cost + actual_amount) / new_total_shares
            pos['shares'] = new_total_shares
            pos['current_price'] = price
            pos['last_update'] = today
            pos['batch_stage'] = pos.get('batch_stage', 1) + 1
            logger.info(f"[加仓] {name}({code}) +{shares}股 @ {price:.2f}, "
                       f"总{new_total_shares}股, 成本{pos['avg_cost']:.2f}")
        else:
            # 新建仓
            pos = {
                'stock_code': code, 'stock_name': name,
                'narrative': narrative, 'shares': shares,
                'avg_cost': price, 'current_price': price,
                'entry_date': today, 'last_update': today,
                'max_price': price, 'max_profit_pct': 0.0,
                'batch_stage': 1, 'notes': reason
            }
            self._positions[code] = pos
            logger.info(f"[建仓] {name}({code}) {shares}股 @ {price:.2f} = {actual_amount:,.2f}")
        
        # 4. 持久化
        self._save_position(pos)
        self._save_meta()
        self._save_trade({
            'trade_date': today, 'stock_code': code, 'stock_name': name,
            'action': '买入', 'shares': shares, 'price': price,
            'amount': actual_amount, 'narrative': narrative,
            'reason': reason, 'signal_score': signal_score, 'risk_level': risk_level
        })
        
        logger.info(f"  理由: {reason}")
        return True
    
    def sell(self, code: str, price: float, shares: int = None,
             reason: str = "") -> bool:
        """
        卖出操作 (自动持久化)
        
        Args:
            code: 股票代码
            price: 卖出价格
            shares: 卖出股数 (None=全部)
            reason: 卖出理由
            
        Returns:
            bool: 是否成功
        """
        if code not in self._positions:
            logger.warning(f"[交易] 无持仓: {code}")
            return False
        
        pos = self._positions[code]
        name = pos['stock_name']
        
        # 确定卖出股数
        is_clear = False
        if shares is None or shares >= pos['shares']:
            shares = pos['shares']
            is_clear = True
        
        amount = shares * price
        self.cash += amount
        today = datetime.now().strftime('%Y-%m-%d')
        
        # 记录盈亏
        cost_per_share = pos['avg_cost']
        pnl = (price - cost_per_share) * shares
        pnl_pct = (price / cost_per_share - 1) * 100 if cost_per_share > 0 else 0
        
        if is_clear:
            # 清仓
            del self._positions[code]
            self._delete_position(code)
            logger.info(f"[清仓] {name}({code}) {shares}股 @ {price:.2f} = {amount:,.2f}")
        else:
            # 减仓
            pos['shares'] -= shares
            pos['current_price'] = price
            pos['last_update'] = today
            self._save_position(pos)
            logger.info(f"[减仓] {name}({code}) -{shares}股 @ {price:.2f}, "
                       f"剩余{pos['shares']}股")
        
        # 持久化
        self._save_meta()
        self._save_trade({
            'trade_date': today, 'stock_code': code, 'stock_name': name,
            'action': '清仓' if is_clear else '减仓', 'shares': shares,
            'price': price, 'amount': amount,
            'narrative': pos.get('narrative', ''),
            'reason': f"{reason} | 盈亏: {pnl:+,.2f} ({pnl_pct:+.1f}%)"
        })
        
        logger.info(f"  盈亏: {pnl:+,.2f} ({pnl_pct:+.1f}%)")
        logger.info(f"  理由: {reason}")
        return True
    
    # ==================== 价格更新 ====================
    
    def fetch_realtime_prices(self) -> Dict[str, Dict]:
        """
        批量获取持仓股票的最新价格
        
        策略:
        1. 优先用 stock_zh_a_spot_em() 批量获取 (东财实时)
        2. 失败则逐只用 stock_zh_a_daily() 获取最新收盘价 (新浪)
        
        Returns:
            {code: {'price': float, 'change_pct': float, 'source': str}}
        """
        if not self._positions:
            return {}
        
        codes = list(self._positions.keys())
        result = {}
        
        # 方法1: 批量获取 (东财实时)
        try:
            logger.info("批量获取A股实时行情(东财)...")
            df = ak.stock_zh_a_spot_em()
            if df is not None and not df.empty:
                # 统一代码格式
                if '代码' in df.columns:
                    df['代码'] = df['代码'].astype(str).str.zfill(6)
                    for code in codes:
                        code_6 = code[-6:].zfill(6)
                        row = df[df['代码'] == code_6]
                        if not row.empty:
                            row = row.iloc[0]
                            result[code] = {
                                'price': float(row.get('最新价', 0)),
                                'change_pct': float(row.get('涨跌幅', 0)),
                                'volume': float(row.get('成交量', 0)),
                                'amount': float(row.get('成交额', 0)),
                                'source': '东财实时'
                            }
                logger.info(f"  东财实时: 获取到 {len(result)}/{len(codes)} 只股票价格")
        except Exception as e:
            logger.warning(f"  东财实时行情获取失败: {e}")
        
        # 方法2: 对缺失的股票用新浪日线补充
        missing = [c for c in codes if c not in result]
        if missing:
            logger.info(f"  用新浪日线补充 {len(missing)} 只股票...")
            for code in missing:
                try:
                    code_6 = code[-6:].zfill(6)
                    if code_6.startswith(('6', '9', '68')):
                        sina_sym = f"sh{code_6}"
                    else:
                        sina_sym = f"sz{code_6}"
                    
                    df_k = ak.stock_zh_a_daily(symbol=sina_sym, adjust="qfq")
                    if df_k is not None and not df_k.empty:
                        latest = df_k.iloc[-1]
                        prev_close = float(df_k.iloc[-2]['close']) if len(df_k) >= 2 else float(latest['close'])
                        close = float(latest['close'])
                        change_pct = (close / prev_close - 1) * 100 if prev_close > 0 else 0
                        result[code] = {
                            'price': close,
                            'change_pct': round(change_pct, 2),
                            'volume': float(latest.get('volume', 0)),
                            'amount': 0,
                            'source': '新浪日线'
                        }
                except Exception as e:
                    logger.warning(f"  新浪获取 {code} 失败: {e}")
        
        self._price_cache = result
        return result
    
    def update_positions_with_prices(self, prices: Dict[str, Dict] = None) -> int:
        """
        用最新价格更新所有持仓
        
        Args:
            prices: 价格字典 (None则自动获取)
            
        Returns:
            成功更新的持仓数量
        """
        if prices is None:
            prices = self.fetch_realtime_prices()
        
        today = datetime.now().strftime('%Y-%m-%d')
        updated = 0
        
        for code, pos in self._positions.items():
            if code in prices:
                new_price = prices[code]['price']
                if new_price <= 0:
                    continue
                
                pos['current_price'] = new_price
                pos['last_update'] = today
                
                # 更新最高价追踪 (用于移动止盈)
                if new_price > pos.get('max_price', 0):
                    pos['max_price'] = new_price
                
                # 更新最高盈利百分比
                pnl_pct = (new_price / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
                if pnl_pct > pos.get('max_profit_pct', 0):
                    pos['max_profit_pct'] = pnl_pct
                
                self._save_position(pos)
                updated += 1
        
        self._save_meta()
        logger.info(f"已更新 {updated}/{len(self._positions)} 个持仓的价格")
        return updated
    
    # ==================== 风控检查 ====================
    
    def check_risk_alerts(self, ndw_scores: Dict[str, float] = None,
                          narrative_stages: Dict[str, str] = None) -> List[Dict]:
        """
        全面风控检查 (五重保护)
        
        1. 硬止损: 亏损 >= 7%
        2. 时间止损: 持仓 >= 5天无盈利
        3. NDW预警: NDW > 0.6 减仓, > 0.8 清仓
        4. 移动止盈: 从最高回撤 > 50%
        5. 阶段止损: 叙事进入退潮/死亡期
        
        Returns:
            List[Dict]: 需要操作的预警列表
        """
        alerts = []
        ndw_scores = ndw_scores or {}
        narrative_stages = narrative_stages or {}
        today = datetime.now()
        
        for code, pos in self._positions.items():
            avg_cost = pos['avg_cost']
            cur_price = pos['current_price']
            if avg_cost <= 0 or cur_price <= 0:
                continue
            
            pnl_pct = (cur_price / avg_cost - 1) * 100
            
            # ===== 1. 硬止损 (7%) =====
            if pnl_pct <= -STOP_LOSS_PCT * 100:
                alerts.append({
                    'code': code, 'name': pos['stock_name'],
                    'type': 'hard_stop', 'action': 'SELL_ALL', 'priority': 1,
                    'reason': f'硬止损: 亏损{pnl_pct:.1f}% >= {STOP_LOSS_PCT*100:.0f}%',
                    'pnl_pct': round(pnl_pct, 1)
                })
                continue  # 硬止损优先级最高
            
            # ===== 2. 时间止损 =====
            try:
                entry = datetime.strptime(pos['entry_date'], '%Y-%m-%d')
                holding_days = (today - entry).days
                if holding_days >= TIME_STOP_DAYS and pnl_pct <= 0:
                    alerts.append({
                        'code': code, 'name': pos['stock_name'],
                        'type': 'time_stop', 'action': 'SELL_ALL', 'priority': 2,
                        'reason': f'时间止损: 持仓{holding_days}天未盈利({pnl_pct:+.1f}%)',
                        'pnl_pct': round(pnl_pct, 1)
                    })
                    continue
            except (ValueError, KeyError):
                pass
            
            # ===== 3. NDW预警 =====
            narrative = pos.get('narrative', '')
            ndw = ndw_scores.get(narrative, 0)
            if ndw > 0.8:
                alerts.append({
                    'code': code, 'name': pos['stock_name'],
                    'type': 'ndw_danger', 'action': 'SELL_ALL', 'priority': 1,
                    'reason': f'NDW红色预警: {ndw:.2f} > 0.8, 叙事[{narrative}]断裂',
                    'pnl_pct': round(pnl_pct, 1)
                })
                continue
            elif ndw > 0.6:
                alerts.append({
                    'code': code, 'name': pos['stock_name'],
                    'type': 'ndw_warning', 'action': 'REDUCE_50', 'priority': 3,
                    'reason': f'NDW橙色预警: {ndw:.2f} > 0.6, 叙事[{narrative}]减弱',
                    'pnl_pct': round(pnl_pct, 1)
                })
            
            # ===== 4. 移动止盈 =====
            max_profit = pos.get('max_profit_pct', 0)
            if max_profit > TRAILING_STOP_TRIGGER:
                drawdown = max_profit - pnl_pct
                if drawdown > max_profit * TRAILING_STOP_RATIO:
                    alerts.append({
                        'code': code, 'name': pos['stock_name'],
                        'type': 'trailing_stop', 'action': 'SELL_ALL', 'priority': 2,
                        'reason': f'移动止盈: 从最高{max_profit:.1f}%回撤至{pnl_pct:.1f}%',
                        'pnl_pct': round(pnl_pct, 1)
                    })
            
            # ===== 5. 阶段止损 =====
            stage = narrative_stages.get(narrative, '')
            if stage in ['退潮期', '死亡期', 'ebb', 'dead']:
                alerts.append({
                    'code': code, 'name': pos['stock_name'],
                    'type': 'stage_stop',
                    'action': 'REDUCE_50' if stage in ['退潮期', 'ebb'] else 'SELL_ALL',
                    'priority': 3,
                    'reason': f'阶段止损: 叙事[{narrative}]进入{stage}',
                    'pnl_pct': round(pnl_pct, 1)
                })
            
            # ===== 目标止盈 (20%) =====
            if pnl_pct >= 20:
                alerts.append({
                    'code': code, 'name': pos['stock_name'],
                    'type': 'target_profit', 'action': 'REDUCE_50', 'priority': 4,
                    'reason': f'目标止盈: 盈利{pnl_pct:.1f}% >= 20%',
                    'pnl_pct': round(pnl_pct, 1)
                })
        
        # 按优先级排序
        alerts.sort(key=lambda x: x.get('priority', 99))
        return alerts
    
    def execute_alerts(self, alerts: List[Dict], auto_execute: bool = False) -> List[Dict]:
        """
        执行风控预警 (或仅展示建议)
        
        Args:
            alerts: check_risk_alerts() 返回的预警列表
            auto_execute: True=自动执行, False=仅展示建议
            
        Returns:
            执行结果列表
        """
        results = []
        
        for alert in alerts:
            code = alert['code']
            if code not in self._positions:
                continue
            
            pos = self._positions[code]
            cur_price = pos['current_price']
            
            if not auto_execute:
                results.append({**alert, 'executed': False})
                continue
            
            if alert['action'] == 'SELL_ALL':
                success = self.sell(code, cur_price, reason=alert['reason'])
                results.append({**alert, 'executed': success})
            elif alert['action'] == 'REDUCE_50':
                sell_shares = (pos['shares'] // 200) * 100  # 卖一半，取整百
                if sell_shares > 0:
                    success = self.sell(code, cur_price, shares=sell_shares,
                                       reason=alert['reason'])
                    results.append({**alert, 'executed': success})
        
        return results
    
    # ==================== 仓位管理 ====================
    
    def calculate_position_size(self, signal_score: float, market_cycle: str,
                                risk_level: str = 'R3',
                                leader_score: float = 0) -> Dict:
        """
        仓位管理矩阵计算
        
        Args:
            signal_score: 信号强度 (0-1)
            market_cycle: 情绪周期 (启动期/发酵期/高潮期/混沌期)
            risk_level: R1-R5
            leader_score: 龙头评分 (0-100)
            
        Returns:
            建议仓位和分批计划
        """
        # 冰点期/退潮期不允许开仓
        if market_cycle in ['冰点期', '退潮期']:
            return {
                'position_pct': 0, 'position_amount': 0,
                'signal_label': '禁止开仓', 'market_cycle': market_cycle,
                'batch_plan': [],
                'reason': f'{market_cycle}不允许开仓'
            }
        
        # 查矩阵
        cycle_matrix = POSITION_MATRIX.get(market_cycle, POSITION_MATRIX['混沌期'])
        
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
        
        # 风险调整
        risk_factor = RISK_FACTORS.get(risk_level, 1.0)
        # 龙头加成
        leader_bonus = 0.10 if leader_score > 70 else 0
        
        final_pct = min(base_pct * risk_factor + leader_bonus, MAX_POSITION)
        
        # 分批建仓 50%-30%-20%
        batch_plan = []
        if final_pct > 0:
            batch_plan = [
                {'batch': 1, 'ratio': 0.50, 'amount_pct': round(final_pct * 0.50, 4),
                 'condition': '确认龙头，首次建仓'},
                {'batch': 2, 'ratio': 0.30, 'amount_pct': round(final_pct * 0.30, 4),
                 'condition': '缩量回调不破5日线，加仓'},
                {'batch': 3, 'ratio': 0.20, 'amount_pct': round(final_pct * 0.20, 4),
                 'condition': '放量突破前高，满仓'},
            ]
        
        return {
            'position_pct': round(final_pct, 4),
            'position_amount': round(self.total_value * final_pct, 2),
            'signal_label': signal_label,
            'risk_level': risk_level,
            'risk_factor': risk_factor,
            'leader_bonus': leader_bonus,
            'market_cycle': market_cycle,
            'batch_plan': batch_plan,
            'reason': f'{signal_label} x {market_cycle} = {base_pct*100:.0f}% '
                      f'x R{risk_level[-1]}风控 = {final_pct*100:.1f}%'
        }
    
    # ==================== 每日快照 ====================
    
    def take_daily_snapshot(self, alerts: List[Dict] = None) -> Dict:
        """
        拍摄每日快照并保存到 DB
        
        Returns:
            快照数据
        """
        today = datetime.now().strftime('%Y-%m-%d')
        position_value = sum(
            p['shares'] * p['current_price'] for p in self._positions.values()
        )
        total_value = self.cash + position_value
        total_pnl = total_value - self.initial_capital
        total_pnl_pct = (total_pnl / self.initial_capital) * 100 if self.initial_capital > 0 else 0
        position_ratio = position_value / total_value * 100 if total_value > 0 else 0
        
        # 持仓明细快照
        positions_detail = []
        for code, pos in self._positions.items():
            pnl = (pos['current_price'] - pos['avg_cost']) * pos['shares']
            pnl_pct = (pos['current_price'] / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
            positions_detail.append({
                'code': code, 'name': pos['stock_name'],
                'narrative': pos.get('narrative', ''),
                'shares': pos['shares'],
                'avg_cost': round(pos['avg_cost'], 2),
                'current_price': round(pos['current_price'], 2),
                'market_value': round(pos['shares'] * pos['current_price'], 2),
                'pnl': round(pnl, 2),
                'pnl_pct': round(pnl_pct, 2),
                'entry_date': pos['entry_date'],
                'holding_days': (datetime.now() - datetime.strptime(pos['entry_date'], '%Y-%m-%d')).days
            })
        
        snapshot = {
            'snapshot_date': today,
            'cash': round(self.cash, 2),
            'position_value': round(position_value, 2),
            'total_value': round(total_value, 2),
            'total_pnl': round(total_pnl, 2),
            'total_pnl_pct': round(total_pnl_pct, 2),
            'position_count': len(self._positions),
            'position_ratio': round(position_ratio, 1),
            'positions': positions_detail,
            'alerts': alerts or []
        }
        
        self.cache.save_snapshot(self.account_id, snapshot)
        logger.info(f"每日快照已保存: {today}")
        return snapshot
    
    # ==================== 每日更新流程 ====================
    
    def daily_update(self, ndw_scores: Dict[str, float] = None,
                     narrative_stages: Dict[str, str] = None,
                     auto_execute_alerts: bool = False) -> Dict:
        """
        每日更新完整流程
        
        步骤:
        1. 获取最新价格
        2. 更新持仓
        3. 风控检查
        4. 拍摄快照
        5. 输出报告
        
        Args:
            ndw_scores: {叙事: NDW分数}
            narrative_stages: {叙事: 阶段}
            auto_execute_alerts: 是否自动执行风控操作
            
        Returns:
            更新报告
        """
        print("\n" + "=" * 70)
        print(f"  模拟账户每日更新 - {self.account_name}")
        print(f"  日期: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)
        
        # 1. 获取最新价格
        print("\n[1/4] 获取最新价格...")
        prices = self.fetch_realtime_prices()
        
        # 2. 更新持仓
        print("\n[2/4] 更新持仓市值...")
        updated_count = self.update_positions_with_prices(prices)
        
        # 3. 风控检查
        print("\n[3/4] 风控检查...")
        alerts = self.check_risk_alerts(ndw_scores, narrative_stages)
        
        if alerts:
            print(f"\n  *** {len(alerts)} 条风控预警 ***")
            for a in alerts:
                icon = {'hard_stop': '🔴', 'time_stop': '⏰', 'ndw_danger': '🔴',
                        'ndw_warning': '🟠', 'trailing_stop': '📉',
                        'stage_stop': '⚠️', 'target_profit': '🎯'}.get(a['type'], '❓')
                print(f"  {icon} {a['name']}({a['code']}): {a['reason']}")
                print(f"      建议操作: {a['action']}")
            
            if auto_execute_alerts:
                print("\n  自动执行风控操作...")
                exec_results = self.execute_alerts(alerts, auto_execute=True)
                for r in exec_results:
                    status = "✅已执行" if r.get('executed') else "❌执行失败"
                    print(f"    {status}: {r['name']} - {r['action']}")
        else:
            print("  ✅ 无风控预警")
        
        # 4. 拍摄快照
        print("\n[4/4] 保存每日快照...")
        snapshot = self.take_daily_snapshot(alerts)
        
        # 5. 输出报告
        self.print_report(snapshot, prices)
        
        return {
            'snapshot': snapshot,
            'prices': prices,
            'alerts': alerts,
            'updated_count': updated_count
        }
    
    # ==================== 报告输出 ====================
    
    def print_report(self, snapshot: Dict = None, prices: Dict = None):
        """打印持仓报告"""
        if snapshot is None:
            # 重新生成
            snapshot = {
                'cash': self.cash,
                'position_value': sum(p['shares'] * p['current_price'] for p in self._positions.values()),
                'total_value': self.total_value,
                'total_pnl': self.total_value - self.initial_capital,
                'total_pnl_pct': (self.total_value / self.initial_capital - 1) * 100,
                'position_count': len(self._positions),
                'position_ratio': (self.total_value - self.cash) / self.total_value * 100 if self.total_value > 0 else 0
            }
        
        print("\n" + "=" * 70)
        print("  模拟账户汇总")
        print("=" * 70)
        print(f"  初始资金:   {self.initial_capital:>14,.2f}")
        print(f"  当前现金:   {snapshot['cash']:>14,.2f}")
        print(f"  持仓市值:   {snapshot['position_value']:>14,.2f}")
        print(f"  总资产:     {snapshot['total_value']:>14,.2f}")
        pnl = snapshot['total_pnl']
        pnl_pct = snapshot['total_pnl_pct']
        pnl_icon = "📈" if pnl >= 0 else "📉"
        print(f"  总盈亏:  {pnl_icon} {pnl:>+14,.2f} ({pnl_pct:+.2f}%)")
        print(f"  仓位比例:   {snapshot['position_ratio']:>13.1f}%")
        print(f"  持仓数量:   {snapshot['position_count']:>14d}")
        
        # 持仓明细
        if self._positions:
            print("\n  " + "-" * 66)
            print(f"  {'股票':　<10} {'叙事':　<8} {'股数':>6} {'成本':>8} {'现价':>8} {'盈亏%':>8} {'市值':>12}")
            print("  " + "-" * 66)
            
            for code, pos in self._positions.items():
                pnl_pct = (pos['current_price'] / pos['avg_cost'] - 1) * 100 if pos['avg_cost'] > 0 else 0
                mv = pos['shares'] * pos['current_price']
                pnl_str = f"{pnl_pct:+.1f}%"
                
                # 日内涨跌
                day_change = ""
                if prices and code in prices:
                    day_change = f" ({prices[code]['change_pct']:+.1f}%)"
                
                name_display = f"{pos['stock_name']}"[:8]
                narr_display = f"{pos.get('narrative', '')}"[:6]
                
                print(f"  {name_display:<10} {narr_display:<8} {pos['shares']:>6d} "
                      f"{pos['avg_cost']:>8.2f} {pos['current_price']:>8.2f}{day_change} "
                      f"{pnl_str:>8} {mv:>12,.2f}")
                
                # 持仓天数
                try:
                    hdays = (datetime.now() - datetime.strptime(pos['entry_date'], '%Y-%m-%d')).days
                    print(f"  {'':10} 建仓:{pos['entry_date']} ({hdays}天)  "
                          f"最高盈利:{pos.get('max_profit_pct', 0):.1f}%  "
                          f"阶段:{pos.get('batch_stage', 1)}")
                except:
                    pass
        else:
            print("\n  (空仓)")
        
        print("=" * 70)
    
    def print_trade_history(self, days: int = 7):
        """打印最近交易记录"""
        trades = self.cache.get_trades(self.account_id, days=days)
        
        print(f"\n最近{days}天交易记录 ({len(trades)}笔)")
        print("-" * 70)
        
        if not trades:
            print("  (无交易记录)")
            return
        
        for t in trades:
            icon = "🟢" if t['action'] == '买入' else "🔴"
            print(f"  {icon} {t['trade_date']} {t['action']} {t['stock_name']}({t['stock_code']})")
            print(f"     {t['shares']}股 @ {t['price']:.2f} = {t['amount']:,.2f}")
            if t['reason']:
                print(f"     理由: {t['reason']}")
            if t['narrative']:
                print(f"     叙事: {t['narrative']}")
    
    def print_performance_history(self, days: int = 30):
        """打印绩效历史"""
        snapshots = self.cache.get_snapshots(self.account_id, days=days)
        
        print(f"\n绩效历史 (最近{days}天, {len(snapshots)}个快照)")
        print("-" * 70)
        
        if not snapshots:
            print("  (无历史快照)")
            return
        
        print(f"  {'日期':<12} {'总资产':>14} {'盈亏':>12} {'盈亏%':>8} {'仓位':>6} {'持仓':>4}")
        print("  " + "-" * 60)
        
        for s in snapshots:
            pnl_icon = "+" if s['total_pnl'] >= 0 else ""
            print(f"  {s['snapshot_date']:<12} {s['total_value']:>14,.2f} "
                  f"{pnl_icon}{s['total_pnl']:>11,.2f} {s['total_pnl_pct']:>+7.2f}% "
                  f"{s['position_ratio']:>5.1f}% {s['position_count']:>4d}")
    
    # ==================== 属性 ====================
    
    @property
    def total_value(self) -> float:
        """总资产"""
        pos_val = sum(p['shares'] * p['current_price'] for p in self._positions.values())
        return self.cash + pos_val
    
    @property
    def position_ratio(self) -> float:
        """仓位比例"""
        tv = self.total_value
        return (tv - self.cash) / tv if tv > 0 else 0
    
    @property
    def position_count(self) -> int:
        """持仓数量"""
        return len(self._positions)
    
    @property
    def positions(self) -> Dict[str, Dict]:
        """当前持仓"""
        return dict(self._positions)


# ==================== 测试入口 ====================

def test_portfolio_tracker():
    """端到端测试持久化持仓跟踪"""
    
    print("\n" + "=" * 70)
    print("  模拟账户持续跟踪 - 端到端测试")
    print("=" * 70)
    
    # 1. 创建/恢复账户
    tracker = PortfolioTracker(
        account_id="test_demo",
        account_name="测试账户",
        initial_capital=1_000_000
    )
    
    # 检查是否有已有持仓 (跨会话恢复)
    if tracker.position_count > 0:
        print(f"\n已有持仓 {tracker.position_count} 个, 跳过建仓, 直接更新...")
    else:
        print("\n[TEST] 模拟建仓...")
        
        # 模拟建仓1: 商业航天
        tracker.buy(
            code='600118', name='中国卫星', price=28.50, amount=100_000,
            narrative='商业航天', reason='商业航天发酵期, SignalScore=0.42',
            signal_score=0.42, risk_level='R2'
        )
        
        # 模拟建仓2: AI算力
        tracker.buy(
            code='688256', name='寒武纪', price=180.00, amount=80_000,
            narrative='AI算力', reason='AI算力启动期, SignalScore=0.31',
            signal_score=0.31, risk_level='R3'
        )
        
        # 模拟建仓3: 人形机器人
        tracker.buy(
            code='300124', name='汇川技术', price=65.00, amount=60_000,
            narrative='人形机器人', reason='人形机器人第二波, 龙回头信号',
            signal_score=0.38, risk_level='R2'
        )
    
    # 2. 每日更新 (获取实时价格)
    print("\n[TEST] 执行每日更新...")
    result = tracker.daily_update(auto_execute_alerts=False)
    
    # 3. 交易历史
    tracker.print_trade_history(days=30)
    
    # 4. 绩效历史
    tracker.print_performance_history(days=30)
    
    # 5. 仓位计算测试
    print("\n[TEST] 仓位管理矩阵:")
    sizing = tracker.calculate_position_size(
        signal_score=0.45, market_cycle='发酵期',
        risk_level='R2', leader_score=80
    )
    print(f"  建议仓位: {sizing['position_pct']*100:.1f}% = {sizing['position_amount']:,.2f}")
    print(f"  计算逻辑: {sizing['reason']}")
    for batch in sizing.get('batch_plan', []):
        print(f"    第{batch['batch']}批 {batch['amount_pct']*100:.1f}%: {batch['condition']}")
    
    print("\n" + "=" * 70)
    print("  测试完成！数据已持久化到 SQLite")
    print("=" * 70)


if __name__ == "__main__":
    test_portfolio_tracker()
