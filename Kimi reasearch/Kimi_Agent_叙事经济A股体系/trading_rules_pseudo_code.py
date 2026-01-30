
"""
叙事经济学A股交易系统 - Python伪代码框架
Narrative Trading System for A-Share Market
"""

class NarrativeTradingSystem:
    """叙事经济学A股交易系统主类"""

    def __init__(self):
        # 持仓状态
        self.position = 0.0  # 当前仓位比例 (0-1)
        self.cost_price = 0.0  # 建仓成本
        self.highest_price = 0.0  # 持仓期间最高价
        self.holding_days = 0  # 持仓天数
        self.entry_date = None  # 建仓日期

        # 信号状态
        self.initial_signal_score = 0.0  # 建仓时信号评分
        self.peak_signal_score = 0.0  # 信号评分峰值
        self.current_signal = None  # 当前信号等级

        # 配置参数
        self.config = {
            # 仓位管理
            'MAX_POSITION': 0.75,           # 最大仓位上限 75%
            'MAX_SINGLE_POSITION': 0.30,    # 单标的仓位上限 30%

            # 止损参数
            'STOP_LOSS_PCT': 0.07,          # 成本止损线 7%
            'TIME_STOP_DAYS': 5,            # 时间止损天数

            # 移动止盈参数
            'TRAILING_10_PCT': 0.02,        # 盈利10%后保护2%
            'TRAILING_20_PCT': 0.10,        # 盈利20%后保护10%
            'TRAILING_30_PCT': 0.15,        # 盈利30%后回撤15%

            # 建仓参数
            'ENTRY_BATCH_RATIOS': [0.5, 0.3, 0.2],  # 分批比例
            'ENTRY_PRICE_OFFSETS': [0.01, 0.005, 0],  # 价格偏移

            # 止盈参数
            'PROFIT_TARGET_TIER1': 0.20,    # 一级强信号目标 20%
            'PROFIT_TARGET_TIER2': 0.15,    # 一级信号目标 15%
            'PROFIT_TARGET_TIER3': 0.10,    # 二级信号目标 10%

            # 风控参数
            'BAN_RATE_LIMIT': 0.50,         # 炸板率上限 50%
            'LHASA_RATIO_LIMIT': 0.40,      # 拉萨系占比上限 40%
            'MIN_DAILY_VOLUME': 100000000,  # 最小日成交额 1亿
        }

    # ============================================================
    # 信号处理模块
    # ============================================================

    def calculate_signal_score(self, nis, edi, ndw, m_cycle):
        """
        计算综合信号评分
        SignalScore = NIS x EDI x (1 - NDW) x M_cycle

        Args:
            nis: 叙事强度指标 (0-1)
            edi: 情绪扩散指标 (0-1)
            ndw: 叙事断裂预警 (0-1)
            m_cycle: 情绪周期系数 (0-1)

        Returns:
            float: 信号评分 (0-1)
        """
        signal_score = nis * edi * (1 - ndw) * m_cycle
        return round(signal_score, 4)

    def classify_signal(self, signal_score):
        """
        信号分级

        Args:
            signal_score: 信号评分

        Returns:
            str: 信号等级
        """
        if signal_score > 0.5:
            return '一级强信号'
        elif signal_score > 0.3:
            return '一级信号'
        elif signal_score > 0.15:
            return '二级信号'
        else:
            return '无信号'

    def get_cycle_multiplier(self, market_cycle):
        """
        获取情绪周期系数

        Args:
            market_cycle: 情绪周期阶段

        Returns:
            float: 周期系数
        """
        cycle_multipliers = {
            '冰点期': 0.0,    # 禁止建仓
            '启动期': 1.0,    # 正常参与
            '发酵期': 1.2,    # 积极参与
            '高潮期': 0.6,    # 谨慎参与
            '退潮期': 0.0,    # 禁止建仓
            '混沌期': 0.5,    # 轻仓试探
        }
        return cycle_multipliers.get(market_cycle, 0.0)

    # ============================================================
    # 建仓规则模块
    # ============================================================

    def check_entry_conditions(self, signal_score, market_cycle, 
                               ban_rate, lhasa_ratio, daily_volume):
        """
        检查建仓条件

        Args:
            signal_score: 信号评分
            market_cycle: 情绪周期
            ban_rate: 炸板率
            lhasa_ratio: 拉萨系占比
            daily_volume: 日成交额

        Returns:
            tuple: (是否可建仓, 条件详情)
        """
        conditions = {
            'signal_ok': signal_score > 0.15,
            'cycle_ok': market_cycle not in ['冰点期', '退潮期'],
            'ban_rate_ok': ban_rate < self.config['BAN_RATE_LIMIT'],
            'lhasa_ok': lhasa_ratio < self.config['LHASA_RATIO_LIMIT'],
            'volume_ok': daily_volume >= self.config['MIN_DAILY_VOLUME']
        }

        can_enter = all(conditions.values())
        return can_enter, conditions

    def calculate_target_position(self, signal_level, market_cycle):
        """
        计算目标仓位 - 查表法

        Args:
            signal_level: 信号等级
            market_cycle: 情绪周期

        Returns:
            float: 目标仓位比例
        """
        position_matrix = {
            ('一级强信号', '启动期'): 0.40,
            ('一级强信号', '发酵期'): 0.60,
            ('一级强信号', '高潮期'): 0.30,
            ('一级强信号', '混沌期'): 0.20,
            ('一级信号', '启动期'): 0.35,
            ('一级信号', '发酵期'): 0.50,
            ('一级信号', '高潮期'): 0.25,
            ('一级信号', '混沌期'): 0.15,
            ('二级信号', '启动期'): 0.20,
            ('二级信号', '发酵期'): 0.30,
            ('二级信号', '高潮期'): 0.15,
            ('二级信号', '混沌期'): 0.10,
        }

        return position_matrix.get((signal_level, market_cycle), 0.0)

    def generate_entry_orders(self, target_position, current_price):
        """
        生成建仓订单（分批策略）

        Args:
            target_position: 目标仓位
            current_price: 当前价格

        Returns:
            list: 订单列表
        """
        orders = []
        batch_ratios = self.config['ENTRY_BATCH_RATIOS']
        price_offsets = self.config['ENTRY_PRICE_OFFSETS']
        timings = ['开盘30分钟内', '首次成交后2小时', '收盘前15分钟']

        for i, (ratio, offset, timing) in enumerate(zip(batch_ratios, price_offsets, timings)):
            order = {
                'batch': i + 1,
                'type': '限价单',
                'price': round(current_price * (1 + offset), 2),
                'position_ratio': target_position * ratio,
                'timing': timing,
                'status': 'pending'
            }
            orders.append(order)

        return orders

    def execute_entry(self, signal_data, market_data):
        """
        执行建仓流程

        Args:
            signal_data: 信号数据 {NIS, EDI, NDW, M_cycle}
            market_data: 市场数据 {cycle, ban_rate, lhasa_ratio, daily_volume, price}

        Returns:
            dict: 建仓决策结果
        """
        # 1. 计算信号评分
        signal_score = self.calculate_signal_score(
            signal_data['NIS'], 
            signal_data['EDI'],
            signal_data['NDW'],
            signal_data['M_cycle']
        )
        signal_level = self.classify_signal(signal_score)

        # 2. 检查建仓条件
        can_enter, conditions = self.check_entry_conditions(
            signal_score,
            market_data['cycle'],
            market_data['ban_rate'],
            market_data['lhasa_ratio'],
            market_data['daily_volume']
        )

        if not can_enter:
            return {
                'action': '放弃建仓',
                'reason': conditions,
                'signal_score': signal_score,
                'signal_level': signal_level
            }

        # 3. 确定目标仓位
        target_position = self.calculate_target_position(
            signal_level, 
            market_data['cycle']
        )

        if target_position == 0:
            return {
                'action': '放弃建仓',
                'reason': '目标仓位为0',
                'signal_score': signal_score,
                'signal_level': signal_level
            }

        # 4. 生成建仓订单
        orders = self.generate_entry_orders(
            target_position, 
            market_data['price']
        )

        # 5. 更新状态
        self.initial_signal_score = signal_score
        self.peak_signal_score = signal_score

        return {
            'action': '建仓',
            'signal_score': signal_score,
            'signal_level': signal_level,
            'target_position': target_position,
            'orders': orders,
            'conditions': conditions
        }

    # ============================================================
    # 加仓规则模块
    # ============================================================

    def check_add_conditions(self, current_signal_score, nis, edi, market_cycle,
                            is_limit_up, sector_limit_up_count, ban_rate):
        """
        检查加仓条件

        Args:
            current_signal_score: 当前信号评分
            nis: 叙事强度指标
            edi: 情绪扩散指标
            market_cycle: 情绪周期
            is_limit_up: 是否涨停
            sector_limit_up_count: 板块涨停家数
            ban_rate: 炸板率

        Returns:
            dict: 各条件满足情况
        """
        # 信号强化条件
        signal_strengthen = (current_signal_score - self.initial_signal_score) / max(self.initial_signal_score, 0.001) > 0.2
        nis_strong = nis > 0.6
        edi_rising = edi > 0.5

        # 走势确认条件
        trend_confirm = is_limit_up and ban_rate < 0.3 and sector_limit_up_count >= 3

        # 周期升级条件
        cycle_upgrade = market_cycle == '发酵期'  # 假设之前是启动期

        return {
            'signal_strengthen': signal_strengthen and nis_strong and edi_rising,
            'trend_confirm': trend_confirm,
            'cycle_upgrade': cycle_upgrade,
            'any_met': signal_strengthen or trend_confirm or cycle_upgrade
        }

    def calculate_add_size(self, current_position):
        """
        计算加仓规模

        Args:
            current_position: 当前仓位

        Returns:
            float: 加仓比例
        """
        add_limits = [
            ((0, 0.2), 0.15),
            ((0.2, 0.4), 0.15),
            ((0.4, 0.6), 0.10),
            ((0.6, 1.0), 0.05)
        ]

        for (low, high), limit in add_limits:
            if low <= current_position < high:
                # 加仓不超过当前仓位的50%，且不超过单次上限
                add_size = min(current_position * 0.5, limit)
                # 确保不超过最大仓位
                max_add = self.config['MAX_POSITION'] - current_position
                return min(add_size, max_add)

        return 0.0

    # ============================================================
    # 减仓规则模块
    # ============================================================

    def check_reduce_conditions(self, current_signal_score, ndw, market_cycle):
        """
        检查减仓条件

        Args:
            current_signal_score: 当前信号评分
            ndw: 叙事断裂预警
            market_cycle: 情绪周期

        Returns:
            dict: 各条件满足情况
        """
        signal_weaken = (self.peak_signal_score - current_signal_score) / max(self.peak_signal_score, 0.001) > 0.3
        ndw_warning = ndw >= 0.6
        ndw_critical = ndw >= 0.8
        cycle_decline = market_cycle == '退潮期'

        return {
            'signal_weaken': signal_weaken,
            'ndw_warning': ndw_warning,
            'ndw_critical': ndw_critical,
            'cycle_decline': cycle_decline,
            'should_reduce': signal_weaken or ndw_warning or cycle_decline or ndw_critical
        }

    def execute_reduce(self, conditions, current_position):
        """
        执行减仓决策

        Args:
            conditions: 减仓条件
            current_position: 当前仓位

        Returns:
            dict: 减仓决策
        """
        if conditions['ndw_critical']:
            return {
                'action': '减仓',
                'ratio': 1.0,  # 清仓
                'method': '市价单',
                'urgency': '立即',
                'reason': 'NDW红色预警'
            }
        elif conditions['ndw_warning']:
            return {
                'action': '减仓',
                'ratio': 0.5,
                'method': '市价单',
                'urgency': '2小时内',
                'reason': 'NDW橙色预警'
            }
        elif conditions['cycle_decline']:
            return {
                'action': '减仓',
                'ratio': 0.7,
                'method': '市价单',
                'urgency': '当日',
                'reason': '周期退潮'
            }
        elif conditions['signal_weaken']:
            return {
                'action': '减仓',
                'ratio': 0.3,
                'method': '分批',
                'urgency': '当日',
                'reason': '信号弱化'
            }

        return None

    # ============================================================
    # 止盈规则模块
    # ============================================================

    def check_take_profit(self, current_price, signal_level):
        """
        检查止盈条件

        Args:
            current_price: 当前价格
            signal_level: 信号等级

        Returns:
            dict: 止盈检查情况
        """
        profit_pct = (current_price - self.cost_price) / max(self.cost_price, 0.001)

        # 获取目标收益
        target_map = {
            '一级强信号': self.config['PROFIT_TARGET_TIER1'],
            '一级信号': self.config['PROFIT_TARGET_TIER2'],
            '二级信号': self.config['PROFIT_TARGET_TIER3']
        }
        target_profit = target_map.get(signal_level, 0.10)

        # 检查目标止盈
        target_hit = profit_pct >= target_profit

        # 检查移动止盈
        trailing_triggered = self.check_trailing_stop(current_price, profit_pct)

        # 检查时间止盈
        time_triggered = self.holding_days >= 14

        return {
            'target_hit': target_hit,
            'trailing_triggered': trailing_triggered,
            'time_triggered': time_triggered,
            'profit_pct': profit_pct,
            'target_profit': target_profit
        }

    def check_trailing_stop(self, current_price, profit_pct):
        """
        检查移动止盈

        Args:
            current_price: 当前价格
            profit_pct: 盈利百分比

        Returns:
            bool: 是否触发移动止盈
        """
        if profit_pct >= 0.30:
            # 盈利30%以上，回撤15%止盈
            trailing_line = self.highest_price * (1 - self.config['TRAILING_30_PCT'])
        elif profit_pct >= 0.20:
            # 盈利20%以上，保护10%利润
            trailing_line = self.cost_price * (1 + self.config['TRAILING_20_PCT'])
        elif profit_pct >= 0.10:
            # 盈利10%以上，保护2%利润
            trailing_line = self.cost_price * (1 + self.config['TRAILING_10_PCT'])
        else:
            return False

        return current_price <= trailing_line

    # ============================================================
    # 止损规则模块（量化自动，不可覆盖）
    # ============================================================

    def check_stop_loss(self, current_price, ndw):
        """
        检查止损条件 - 最高优先级

        Args:
            current_price: 当前价格
            ndw: 叙事断裂预警

        Returns:
            dict: 止损检查情况
        """
        loss_pct = (current_price - self.cost_price) / max(self.cost_price, 0.001)

        # 成本止损
        cost_stop = loss_pct <= -self.config['STOP_LOSS_PCT']

        # 时间止损
        time_stop = self.holding_days >= self.config['TIME_STOP_DAYS'] and loss_pct <= 0

        # 信号止损
        signal_stop = ndw >= 0.8

        return {
            'cost_stop': cost_stop,
            'time_stop': time_stop,
            'signal_stop': signal_stop,
            'should_stop': cost_stop or time_stop or signal_stop,
            'loss_pct': loss_pct
        }

    def execute_stop_loss(self, stop_type):
        """
        执行止损 - 刚性执行，不可人工覆盖

        Args:
            stop_type: 止损类型

        Returns:
            dict: 止损执行指令
        """
        return {
            'action': '止损',
            'ratio': 1.0,  # 清仓
            'method': '市价单',
            'urgency': '立即',
            'type': stop_type,
            'overridable': False,  # 不可人工覆盖
            'note': '量化自动执行，禁止人工干预'
        }

    # ============================================================
    # 主交易循环
    # ============================================================

    def daily_trading_loop(self, signal_data, market_data):
        """
        每日交易主循环

        Args:
            signal_data: 信号数据
            market_data: 市场数据

        Returns:
            dict: 交易决策
        """
        # 更新信号峰值
        current_score = self.calculate_signal_score(
            signal_data['NIS'],
            signal_data['EDI'],
            signal_data['NDW'],
            signal_data['M_cycle']
        )
        self.peak_signal_score = max(self.peak_signal_score, current_score)

        # 判断持仓状态
        if self.position > 0:
            # 持仓管理流程
            return self.manage_position(current_score, signal_data, market_data)
        else:
            # 建仓流程
            return self.execute_entry(signal_data, market_data)

    def manage_position(self, current_score, signal_data, market_data):
        """
        持仓管理流程 - 按优先级处理

        Args:
            current_score: 当前信号评分
            signal_data: 信号数据
            market_data: 市场数据

        Returns:
            dict: 交易决策
        """
        current_price = market_data['price']

        # ========== 优先级1: 止损检查（最高优先级）==========
        stop_check = self.check_stop_loss(current_price, signal_data['NDW'])

        if stop_check['should_stop']:
            if stop_check['cost_stop']:
                return self.execute_stop_loss('成本止损')
            elif stop_check['time_stop']:
                return self.execute_stop_loss('时间止损')
            elif stop_check['signal_stop']:
                return self.execute_stop_loss('信号止损')

        # ========== 优先级2: 减仓检查 ==========
        reduce_conditions = self.check_reduce_conditions(
            current_score,
            signal_data['NDW'],
            market_data['cycle']
        )

        if reduce_conditions['should_reduce']:
            reduce_decision = self.execute_reduce(reduce_conditions, self.position)
            if reduce_decision:
                return reduce_decision

        # ========== 优先级3: 止盈检查 ==========
        signal_level = self.classify_signal(current_score)
        profit_check = self.check_take_profit(current_price, signal_level)

        if profit_check['trailing_triggered']:
            return {
                'action': '移动止盈',
                'ratio': 0.7,
                'method': '市价单',
                'reason': '利润回撤触发移动止盈'
            }

        if profit_check['time_triggered']:
            return {
                'action': '时间止盈',
                'ratio': 0.5,
                'method': '市价单',
                'reason': '持仓超过14日'
            }

        if profit_check['target_hit']:
            return {
                'action': '目标止盈',
                'ratio': 0.5,
                'method': '限价单',
                'reason': f'达到目标收益 {profit_check["target_profit"]:.1%}',
                'overridable': True,  # 可人工覆盖
                'note': '系统建议，人工可调整'
            }

        # ========== 优先级4: 加仓检查 ==========
        add_conditions = self.check_add_conditions(
            current_score,
            signal_data['NIS'],
            signal_data['EDI'],
            market_data['cycle'],
            market_data.get('is_limit_up', False),
            market_data.get('sector_limit_up_count', 0),
            market_data['ban_rate']
        )

        if add_conditions['any_met']:
            add_size = self.calculate_add_size(self.position)
            if add_size > 0:
                return {
                    'action': '加仓',
                    'ratio': add_size,
                    'method': '分批',
                    'reason': '信号强化/走势确认/周期升级'
                }

        # 无操作
        return {
            'action': '持有',
            'position': self.position,
            'profit_pct': profit_check['profit_pct'],
            'note': '无操作信号，继续持有'
        }


# ============================================================
# 配置参数常量
# ============================================================

TRADING_CONFIG = {
    # 仓位管理
    'MAX_POSITION': 0.75,
    'MAX_SINGLE_POSITION': 0.30,

    # 止损参数
    'STOP_LOSS_PCT': 0.07,
    'TIME_STOP_DAYS': 5,

    # 移动止盈参数
    'TRAILING_10_PCT': 0.02,
    'TRAILING_20_PCT': 0.10,
    'TRAILING_30_PCT': 0.15,

    # 建仓参数
    'ENTRY_BATCH_RATIOS': [0.5, 0.3, 0.2],
    'ENTRY_PRICE_OFFSETS': [0.01, 0.005, 0],

    # 止盈参数
    'PROFIT_TARGET_TIER1': 0.20,
    'PROFIT_TARGET_TIER2': 0.15,
    'PROFIT_TARGET_TIER3': 0.10,

    # 风控参数
    'BAN_RATE_LIMIT': 0.50,
    'LHASA_RATIO_LIMIT': 0.40,
    'MIN_DAILY_VOLUME': 100000000,
}


# ============================================================
# 使用示例
# ============================================================

def example_usage():
    """使用示例"""

    # 初始化交易系统
    system = NarrativeTradingSystem()

    # 模拟信号数据
    signal_data = {
        'NIS': 0.75,      # 叙事强度
        'EDI': 0.65,      # 情绪扩散
        'NDW': 0.20,      # 断裂预警
        'M_cycle': 1.0    # 周期系数
    }

    # 模拟市场数据
    market_data = {
        'cycle': '发酵期',
        'ban_rate': 0.25,
        'lhasa_ratio': 0.30,
        'daily_volume': 500000000,
        'price': 15.50,
        'is_limit_up': True,
        'sector_limit_up_count': 5
    }

    # 执行交易循环
    decision = system.daily_trading_loop(signal_data, market_data)

    print("交易决策:", decision)

    return decision


if __name__ == '__main__':
    example_usage()
