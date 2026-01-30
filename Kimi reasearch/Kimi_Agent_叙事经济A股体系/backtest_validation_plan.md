# 叙事经济学A股交易策略回测与验证方案

## 目录
1. 思维链（CoT）
2. 回测框架设计
3. 样本外验证方案
4. 人工vs量化执行对比
5. 策略有效性评估指标
6. 回测陷阱识别与规避
7. Python伪代码框架
8. 回测局限性声明

---

## 一、思维链（CoT）——回测设计推理过程

### 1.1 策略本质理解

叙事经济学交易策略的核心特征：
- 依赖文本数据（新闻、社交媒体、公告）生成信号
- 信号具有时滞性（数据收集→处理→生成信号需要时间）
- 概念炒作周期15-30天，属于中短期策略
- 情绪驱动明显，波动较大

### 1.2 回测设计的特殊挑战

- **文本数据的历史获取困难**：历史新闻、社交媒体数据获取成本高
- **信号生成的时间点必须真实可复现**：避免未来函数
- **情绪指标的"未来函数"风险极高**：当日情绪指标是否可用？
- **A股涨跌停限制对执行的影响**：涨停买入/跌停卖出的执行问题

### 1.3 回测时间窗口的确定

**推理过程：**
- A股概念炒作周期15-30天 → 至少需要覆盖10-15个完整周期
- 情绪周期六阶段需要足够样本 → 每个阶段至少20-30次观测
- 考虑不同市场环境（牛市、熊市、震荡市）→ 至少包含一个完整牛熊周期

**结论：**
- 最小回测窗口：2年（约500交易日）
- 推荐回测窗口：3-5年（覆盖完整市场周期）
- 样本外测试窗口：至少6个月

### 1.4 数据需求与来源的确定

**信号系统需要：**
- NIS（叙事强度指标）：文本数据 + 价格/成交量
- EDI（情绪扩散指标）：社交媒体数据 + 传播网络
- NDW（叙事断裂预警）：动量衰减检测

**交易规则需要：**
- 价格数据（OHLCV）
- 涨跌停状态
- 停牌信息

**风控需要：**
- 个股基本面数据
- 行业分类

---

## 二、回测框架设计

### 2.1 数据需求与来源

#### 2.1.1 必需数据清单

| 数据类型 | 具体内容 | 频率 | 来源建议 | 优先级 |
|---------|---------|------|---------|-------|
| 行情数据 | OHLCV、涨跌停、停牌 | 日频/分钟 | Tushare/Akshare | 必需 |
| 文本数据 | 新闻标题/摘要 | 日频 | 自建数据库/第三方 | 必需 |
| 社交媒体 | 雪球、东方财富评论 | 日频 | 爬虫/第三方 | 推荐 |
| 公告数据 | 公司公告、研报 | 事件驱动 | Tushare | 推荐 |
| 行业数据 | 行业分类、成分股 | 静态 | Tushare | 必需 |
| 宏观数据 | 市场情绪指数 | 日频 | 自建 | 可选 |

#### 2.1.2 数据质量要求

数据完整性检查：
- 价格数据缺失率 < 0.1%
- 停牌处理：停牌期间不交易
- 涨跌停处理：涨停不可买入，跌停不可卖出
- 复权处理：使用前复权价格

### 2.2 回测时间窗口设定

#### 2.2.1 主回测窗口

```
训练期(In-Sample)        |  验证期(Out-of-Sample)
(参数优化)               |  (策略验证)
───────────────────────  |  ─────────────────────
2020-01-01 ~ 2023-06-30  |  2023-07-01 ~ 2024-12-31
(约850交易日)            |  (约360交易日)
```

#### 2.2.2 滚动回测窗口（推荐）

滚动回测设计（Walk-Forward Analysis）：

周期1: [训练: 2020-2021] → [测试: 2022-H1]
周期2: [训练: 2020-H2~2022-H1] → [测试: 2022-H2]
周期3: [训练: 2021~2022-H2] → [测试: 2023-H1]
周期4: [训练: 2021-H2~2023-H1] → [测试: 2023-H2]
周期5: [训练: 2022~2023-H2] → [测试: 2024-H1]
周期6: [训练: 2022-H2~2024-H1] → [测试: 2024-H2]

滚动步长：6个月
训练窗口：18-24个月
测试窗口：6个月

### 2.3 滑点与手续费设定

#### 2.3.1 交易成本结构

```python
# A股交易成本参数（实盘标准）
TRADING_COSTS = {
    # 手续费
    'commission_rate': 0.00025,      # 佣金：万分之2.5（双向）
    'min_commission': 5,              # 最低佣金5元
    
    # 印花税
    'stamp_duty': 0.001,              # 印花税：千分之一（卖出单向）
    
    # 过户费
    'transfer_fee': 0.00002,          # 过户费：万分之0.2（双向）
    
    # 滑点
    'slippage': {
        'normal': 0.001,               # 正常市场：千分之一
        'high_volatility': 0.002,      # 高波动：千分之二
        'limit_up_down': 0.005,        # 涨跌停附近：千分之五
    },
    
    # 冲击成本（大资金）
    'impact_cost': 0.001,              # 冲击成本：千分之一
}

# 总交易成本估算（单边）
# 买入成本 = 佣金(0.025%) + 过户费(0.002%) + 滑点(0.1%) ≈ 0.127%
# 卖出成本 = 佣金(0.025%) + 过户费(0.002%) + 印花税(0.1%) + 滑点(0.1%) ≈ 0.227%
# 双边总成本 ≈ 0.354%
```

#### 2.3.2 滑点设定原则

| 市场条件 | 滑点设定 | 适用场景 |
|---------|---------|---------|
| 正常交易 | 0.1% | 流动性充足、波动正常 |
| 高波动 | 0.2% | 单日涨跌>5% |
| 涨跌停 | 0.5% | 接近涨跌停价格 |
| 小市值 | 0.3% | 流通市值<50亿 |

### 2.4 复权处理方式

```python
# 复权处理方案
ADJUSTMENT_METHOD = {
    'type': 'forward',           # 使用前复权
    'adjust_dividend': True,      # 调整分红
    'adjust_split': True,         # 调整拆股
    'adjust_rights': True,        # 调整配股
}

# 注意事项：
# 1. 使用前复权价格计算收益率
# 2. 实际交易使用真实价格
# 3. 仓位计算使用复权后的市值
```

### 2.5 信号生成时滞设定

```python
# 信号时滞设定（关键！避免未来函数）
SIGNAL_LAG = {
    # 文本数据收集截止时间
    'data_collection_end': '20:00',  # 晚上8点数据截止
    
    # 信号生成时间
    'signal_generation': '21:00',    # 晚上9点生成信号
    
    # 信号生效时间
    'signal_effective': 'next_open', # 次日开盘生效
    
    # 总时滞
    'total_lag': '1_day',            # 至少1天延迟
}

# 关键规则：
# - 当日信号不可用于当日交易
# - 信号基于T日收盘后数据，T+1日开盘执行
```

---

## 三、样本外验证方案

### 3.1 滚动回测设计

```python
# Walk-Forward Analysis 参数
WFA_PARAMS = {
    'training_window': 252 * 2,      # 训练窗口：2年（约500交易日）
    'testing_window': 126,            # 测试窗口：6个月（约126交易日）
    'step_size': 63,                  # 滚动步长：3个月
    'min_training_periods': 252,      # 最小训练期：1年
}
```

### 3.2 样本外测试方法

#### 3.2.1 三种验证方式

1. **Level 1: 时间序列交叉验证**
   - 滚动窗口回测
   - 避免参数过拟合
   - 验证策略稳健性

2. **Level 2: 蒙特卡洛模拟**
   - 随机打乱收益率序列
   - 生成1000+模拟路径
   - 计算策略表现的置信区间

3. **Level 3: 压力测试**
   - 极端市场环境模拟
   - 2020疫情、2015股灾等
   - 验证策略抗风险能力

#### 3.2.2 蒙特卡洛模拟设计

```python
MONTE_CARLO_PARAMS = {
    'n_simulations': 1000,            # 模拟次数
    'methods': ['bootstrap', 'permutation', 'block_bootstrap'],
    'confidence_levels': [0.9, 0.95, 0.99],
    'test_statistics': ['sharpe', 'max_dd', 'win_rate', 'profit_factor'],
}

# 蒙特卡洛测试流程
# 1. 保留原始信号生成逻辑
# 2. 随机打乱价格序列（保持自相关性）
# 3. 运行策略1000次
# 4. 计算实际策略表现 vs 随机策略的百分位
```

### 3.3 过拟合检测方案

#### 3.3.1 过拟合检测指标

```python
# 过拟合检测指标体系
OVERFITTING_DETECTION = {
    # 1. 样本内vs样本外表现差异
    'is_oos_ratio': {
        'description': '样本外夏普 / 样本内夏普',
        'threshold': 0.6,              # <0.6表示过拟合
        'formula': 'sharpe_oos / sharpe_is',
    },
    
    # 2. 参数敏感性
    'parameter_stability': {
        'description': '参数微小变化对结果的影响',
        'threshold': 0.2,              # 变化<20%为稳定
        'test_method': 'grid_perturbation',
    },
    
    # 3. 概率过拟合检测（PBO）
    'pbo': {
        'description': 'Probability of Backtest Overfitting',
        'threshold': 0.5,              # <0.5可接受
        'method': 'CSCV (Combinatorially Symmetric Cross-Validation)',
    },
    
    # 4. 策略数量修正（Deflated Sharpe）
    'deflated_sharpe': {
        'description': '考虑尝试策略数量后的修正夏普',
        'formula': 'DSR = SR * sqrt(1 - skew*SR + (kurt-1)/4*SR^2)',
    },
}
```

#### 3.3.2 CSCV过拟合检测实现

```python
"""
Combinatorially Symmetric Cross-Validation (CSCV)
参考论文: "The Probability of Backtest Overfitting" (Bailey et al., 2017)
"""

def cscv_pbo_analysis(returns_matrix, n_splits=4):
    """
    计算概率过拟合(PBO)
    
    Args:
        returns_matrix: (n_periods, n_strategies) 各策略在各期的收益率
        n_splits: 数据分割数
    
    Returns:
        pbo: 过拟合概率
        logits: 逻辑值分布
    """
    n_periods, n_strategies = returns_matrix.shape
    
    # 1. 将数据分成2n个子集
    splits = np.array_split(returns_matrix, 2 * n_splits)
    
    # 2. 生成所有组合（选择n个子集作为训练集）
    from itertools import combinations
    combinations_list = list(combinations(range(2 * n_splits), n_splits))
    
    # 3. 对每个组合计算IS和OOS表现
    logits = []
    for combo in combinations_list:
        train_idx = list(combo)
        test_idx = [i for i in range(2 * n_splits) if i not in combo]
        
        # 计算训练集和测试集表现
        train_returns = np.vstack([splits[i] for i in train_idx])
        test_returns = np.vstack([splits[i] for i in test_idx])
        
        # 计算夏普比率
        train_sharpe = np.mean(train_returns, axis=0) / np.std(train_returns, axis=0)
        test_sharpe = np.mean(test_returns, axis=0) / np.std(test_returns, axis=0)
        
        # 找最优策略
        best_train_idx = np.argmax(train_sharpe)
        
        # 计算排名对数几率
        test_rank = np.argsort(np.argsort(test_sharpe))[best_train_idx]
        logit = np.log(test_rank / (n_strategies - test_rank))
        logits.append(logit)
    
    # 4. 计算PBO
    logits = np.array(logits)
    pbo = np.sum(logits > 0) / len(logits)
    
    return pbo, logits
```

---

## 四、人工执行 vs 量化执行对比

### 4.1 两种执行方式的差异分析

| 维度 | 人工执行 | 量化执行 |
|-----|---------|---------|
| 执行速度 | 慢（分钟级） | 快（毫秒级） |
| 情绪干扰 | 高（恐惧/贪婪） | 无 |
| 纪律性 | 低（容易违反规则） | 高（严格执行） |
| 信号解读 | 灵活（可调整） | 固定（按规则） |
| 滑点控制 | 差（手动下单） | 好（算法优化） |
| 多标的同时处理 | 差（最多3-5只） | 好（可同时处理50+） |
| 成本 | 低（无系统成本） | 高（系统开发维护） |
| 可扩展性 | 差（受限于个人精力） | 好（可复制） |

### 4.2 执行差异对策略表现的影响

```python
# 执行差异量化估计
EXECUTION_IMPACT = {
    'entry_delay': {
        'manual': 300,           # 人工：平均延迟5分钟
        'automated': 1,          # 量化：平均延迟1秒
        'impact_on_return': 0.001,  # 对收益率影响约0.1%
    },
    
    'slippage': {
        'manual': 0.002,         # 人工滑点：0.2%
        'automated': 0.001,      # 量化滑点：0.1%
        'difference': 0.001,     # 差异：0.1%
    },
    
    'missed_signals': {
        'manual': 0.15,          # 人工漏单率：15%
        'automated': 0.02,       # 量化漏单率：2%
        'impact': 'significant', # 对策略影响显著
    },
    
    'emotional_deviation': {
        'manual': 0.20,          # 人工偏离规则概率：20%
        'automated': 0,          # 量化偏离：0
        'typical_deviations': ['止损不执行', '过早止盈', '逆势加仓'],
    },
}

# 综合影响估算
# 人工执行相对量化执行的预期收益衰减：15-25%
```

### 4.3 人工执行的优化建议

```python
# 人工执行优化方案
MANUAL_EXECUTION_OPTIMIZATION = {
    # 1. 信号提示系统
    'signal_alert': {
        'method': ['app_push', 'wechat', 'sms'],
        'advance_time': '5_minutes',  # 提前5分钟提醒
        'content': '明确指令：买入/卖出/加仓/减仓 + 价格区间 + 仓位',
    },
    
    # 2. 预置订单
    'pre_set_orders': {
        'stop_loss': '开盘前设置止损单',
        'take_profit': '达到目标价位触发',
        'batch_entry': '分批建仓订单预设',
    },
    
    # 3. 交易检查清单
    'trading_checklist': {
        'before_entry': [
            '□ 信号分数是否>0.15?',
            '□ 当前仓位是否<75%?',
            '□ 单票仓位是否<20%?',
            '□ 是否处于可交易状态（非停牌/涨跌停）?',
        ],
        'before_exit': [
            '□ NDW是否≥0.6?',
            '□ 是否触及止损线?',
            '□ 是否达到止盈目标?',
        ],
    },
    
    # 4. 情绪管理规则
    'emotion_management': {
        'daily_loss_limit': 0.03,     # 单日最大亏损3%停止交易
        'consecutive_losses': 3,       # 连续3次亏损休息1天
        'position_size_reduction': 0.5, # 情绪不稳时仓位减半
    },
}
```

### 4.4 混合执行方案

```python
# 混合执行方案（推荐）
HYBRID_EXECUTION = {
    'description': '结合人工判断与量化执行的优势',
    
    'fully_automated': {
        'scenarios': [
            '止损执行（必须自动化）',
            'NDW≥0.8清仓（必须自动化）',
            '时间止损（第5日自动执行）',
        ],
        'reason': '避免情绪干扰的关键操作',
    },
    
    'semi_automated': {
        'scenarios': [
            '建仓信号（系统提示+人工确认）',
            '加仓信号（系统提示+人工确认）',
            '减仓50%（系统提示+人工确认）',
        ],
        'reason': '保留人工对信号质量的判断',
    },
    
    'manual_only': {
        'scenarios': [
            '极端市场环境下的策略暂停',
            '重大突发事件处理',
            '策略参数调整',
        ],
        'reason': '需要人类判断的复杂场景',
    },
}
```

---

## 五、策略有效性评估指标

### 5.1 收益指标体系

```python
# 收益指标计算
RETURN_METRICS = {
    # 1. 年化收益率
    'annual_return': {
        'formula': '(1 + total_return)^(252/n_days) - 1',
        'benchmark': 0.10,           # 目标：年化10%+
        'minimum': 0.05,             # 最低要求：5%
    },
    
    # 2. 超额收益率（相对沪深300）
    'excess_return': {
        'formula': 'strategy_return - benchmark_return',
        'benchmark_index': '000300.SH',
        'target': 0.05,              # 目标：超额5%+
    },
    
    # 3.  alpha（ Jensen\'s Alpha）
    'alpha': {
        'formula': 'Rp - [Rf + β(Rm - Rf)]',
        'target': 0.03,              # 目标：Alpha 3%+
    },
    
    # 4. 盈亏比
    'profit_loss_ratio': {
        'formula': 'avg_profit / avg_loss',
        'target': 1.5,               # 目标：1.5+
        'minimum': 1.2,              # 最低：1.2
    },
    
    # 5. 胜率
    'win_rate': {
        'formula': 'winning_trades / total_trades',
        'target': 0.45,              # 目标：45%+
        'acceptable_range': [0.40, 0.60],
    },
}
```

### 5.2 风险指标体系

```python
# 风险指标计算
RISK_METRICS = {
    # 1. 最大回撤
    'max_drawdown': {
        'formula': 'max(peak - trough) / peak',
        'target': 0.20,              # 目标：<20%
        'maximum': 0.30,             # 上限：<30%
        'calculation': '滚动计算，取最大值',
    },
    
    # 2. 夏普比率
    'sharpe_ratio': {
        'formula': '(Rp - Rf) / σp',
        'risk_free_rate': 0.03,       # 无风险利率3%
        'target': 1.0,                # 目标：>1.0
        'excellent': 1.5,             # 优秀：>1.5
    },
    
    # 3. 索提诺比率
    'sortino_ratio': {
        'formula': '(Rp - Rf) / σd',
        'note': '只考虑下行波动',
        'target': 1.5,
    },
    
    # 4. 卡玛比率
    'calmar_ratio': {
        'formula': 'annual_return / max_drawdown',
        'target': 1.0,                # 目标：>1.0
        'excellent': 2.0,             # 优秀：>2.0
    },
    
    # 5. 波动率
    'volatility': {
        'formula': 'σ(returns) * sqrt(252)',
        'target': 0.25,               # 目标：<25%
        'comparison': 'vs 沪深300波动率',
    },
    
    # 6. 下行波动率
    'downside_volatility': {
        'formula': 'sqrt(mean(min(0, return)^2)) * sqrt(252)',
        'target': 0.15,
    },
    
    # 7. VaR (Value at Risk)
    'var_95': {
        'formula': 'percentile(returns, 5%)',
        'interpretation': '95%置信度下的最大单日亏损',
    },
    
    # 8. CVaR (Conditional VaR)
    'cvar_95': {
        'formula': 'mean(returns[returns < VaR_95])',
        'interpretation': '超过VaR时的平均亏损',
    },
}
```

### 5.3 叙事特异性指标

```python
# 叙事经济学策略特有指标
NARRATIVE_SPECIFIC_METRICS = {
    # 1. 信号准确率
    'signal_accuracy': {
        'formula': 'correct_signals / total_signals',
        'definition': 'SignalScore>0.15后5日内上涨概率',
        'target': 0.60,
    },
    
    # 2. 叙事周期匹配度
    'cycle_alignment': {
        'formula': 'correct_cycle_predictions / total_predictions',
        'definition': '情绪周期阶段判断准确率',
        'target': 0.65,
    },
    
    # 3. 情绪拐点捕捉率
    'sentiment_turning_point': {
        'formula': 'captured_turning_points / total_turning_points',
        'definition': '成功捕捉情绪拐点（启动/退潮）的比例',
        'target': 0.50,
    },
    
    # 4. NDW预警有效性
    'ndw_effectiveness': {
        'formula': 'true_warnings / total_warnings',
        'definition': 'NDW≥0.6后5日内下跌概率',
        'target': 0.70,
    },
    
    # 5. 叙事持续时间预测
    'narrative_duration_accuracy': {
        'formula': 'predicted_duration / actual_duration',
        'target_range': [0.7, 1.3],
    },
    
    # 6. 概念轮动捕捉率
    'concept_rotation_capture': {
        'formula': 'captured_rotations / total_rotations',
        'definition': '成功参与的概念炒作比例',
        'target': 0.40,
    },
}
```

### 5.4 综合评估框架

```python
# 综合评分卡
STRATEGY_SCORECARD = {
    # 收益能力 (30%)
    'return_capability': {
        'weight': 0.30,
        'metrics': {
            'annual_return': 0.10,
            'excess_return': 0.10,
            'alpha': 0.10,
        },
    },
    
    # 风险控制 (30%)
    'risk_control': {
        'weight': 0.30,
        'metrics': {
            'max_drawdown': 0.10,
            'sharpe_ratio': 0.10,
            'calmar_ratio': 0.10,
        },
    },
    
    # 叙事有效性 (25%)
    'narrative_effectiveness': {
        'weight': 0.25,
        'metrics': {
            'signal_accuracy': 0.08,
            'ndw_effectiveness': 0.08,
            'sentiment_turning_point': 0.09,
        },
    },
    
    # 稳健性 (15%)
    'robustness': {
        'weight': 0.15,
        'metrics': {
            'is_oos_ratio': 0.05,
            'parameter_stability': 0.05,
            'pbo': 0.05,
        },
    },
}

# 评分标准
def calculate_scorecard(metrics):
    """
    计算策略综合评分
    """
    score = 0
    
    # 收益能力评分
    return_score = (
        min(metrics['annual_return'] / 0.10, 1.0) * 0.10 +
        min(metrics['excess_return'] / 0.05, 1.0) * 0.10 +
        min(metrics['alpha'] / 0.03, 1.0) * 0.10
    )
    score += return_score * 0.30
    
    # 风险控制评分
    risk_score = (
        max(0, 1 - metrics['max_drawdown'] / 0.30) * 0.10 +
        min(metrics['sharpe_ratio'] / 1.5, 1.0) * 0.10 +
        min(metrics['calmar_ratio'] / 2.0, 1.0) * 0.10
    )
    score += risk_score * 0.30
    
    # 叙事有效性评分
    narrative_score = (
        metrics['signal_accuracy'] * 0.08 +
        metrics['ndw_effectiveness'] * 0.08 +
        metrics['sentiment_turning_point'] * 0.09
    )
    score += narrative_score * 0.25
    
    # 稳健性评分
    robustness_score = (
        metrics['is_oos_ratio'] * 0.05 +
        metrics['parameter_stability'] * 0.05 +
        max(0, 1 - metrics['pbo']) * 0.05
    )
    score += robustness_score * 0.15
    
    return score

# 评分等级
def get_grade(score):
    if score >= 0.80:
        return 'A+', '优秀，可实盘'
    elif score >= 0.70:
        return 'A', '良好，可实盘（小资金）'
    elif score >= 0.60:
        return 'B', '合格，需优化'
    elif score >= 0.50:
        return 'C', '不合格，需大幅改进'
    else:
        return 'D', '不可接受'
```

---

## 六、回测陷阱识别与规避

### 6.1 常见回测偏差

| 偏差类型 | 描述 | 规避方法 |
|---------|------|---------|
| 1. 未来函数偏差 | 使用未来数据生成信号 | 严格时滞设定，信号T日生成T+1执行 |
| 2. 幸存者偏差 | 只使用现存股票数据 | 包含已退市股票，使用历史成分股 |
| 3. 前视偏差 | 使用回测期后才知道的信息 | 使用时点可用数据，严格数据可用性检查 |
| 4. 过度优化偏差 | 参数过度拟合历史数据 | 样本外验证，参数敏感性测试 |
| 5. 交易成本低估 | 未充分考虑滑点和手续费 | 保守的成本假设，使用实盘成本数据 |
| 6. 流动性偏差 | 假设可以按收盘价成交 | 考虑成交量限制，使用VWAP或TWAP |
| 7. 数据挖掘偏差 | 测试过多策略后偶然发现好结果 | 多重检验修正，降低显著性阈值 |

### 6.2 未来函数风险详细检查清单

```python
# 未来函数风险检查清单
FUTURE_FUNCTION_CHECKLIST = {
    'signal_generation': {
        'check_1': '信号是否使用T日收盘后才能获得的数据？',
        'check_2': '文本数据的时间戳是否准确？',
        'check_3': '情绪指标计算是否包含T日收盘后的数据？',
        'check_4': 'NDW指标是否使用T+1的数据？',
        'mitigation': '所有信号必须延迟至少1个交易日',
    },
    
    'data_availability': {
        'check_1': '财务数据是否使用发布前的数据？',
        'check_2': '公告数据是否使用公告前的内容？',
        'check_3': '新闻数据的时间戳是否准确？',
        'check_4': '社交媒体数据是否实时可得？',
        'mitigation': '建立数据可用性时间戳表',
    },
    
    'execution_logic': {
        'check_1': '是否假设可以按开盘价成交？',
        'check_2': '是否考虑涨跌停限制？',
        'check_3': '是否考虑停牌影响？',
        'check_4': '是否考虑最小价格变动单位？',
        'mitigation': '使用更保守的执行假设',
    },
}

# 数据可用性时间戳示例
DATA_AVAILABILITY = {
    'daily_ohlcv': 'T日 15:00:00',           # 当日收盘后可得
    'news_data': 'T日 20:00:00',              # 晚上8点后可得
    'social_media': 'T日 23:59:59',           # 当日结束后汇总
    'financial_report': 'announcement_date',  # 公告发布日
    'index_component': 'adjustment_date',     # 指数调整日
}
```

### 6.3 幸存者偏差规避

```python
# 幸存者偏差规避方案
SURVIVORSHIP_BIAS_MITIGATION = {
    # 1. 股票池构建
    'universe_construction': {
        'method': 'historical_constituents',
        'description': '使用历史成分股，而非当前成分股',
        'data_source': '指数成分股调整历史',
    },
    
    # 2. 退市股票处理
    'delisted_stocks': {
        'include': True,
        'data_source': '退市股票历史数据',
        'handling': '包含在回测中，按实际退市处理',
    },
    
    # 3. ST股票处理
    'st_stocks': {
        'include': True,
        'restriction': '考虑ST后的交易限制',
        'handling': 'ST期间可能无法买入',
    },
    
    # 4. 新股处理
    'ipo_stocks': {
        'waiting_period': 60,        # 上市后60日再纳入
        'reason': '避免新股效应',
    },
}
```

### 6.4 数据挖掘偏差规避

```python
# 数据挖掘偏差规避方案
DATA_MINING_BIAS_MITIGATION = {
    # 1. 多重检验修正
    'multiple_testing_correction': {
        'method': 'Bonferroni correction',
        'formula': 'α_adjusted = α / n_tests',
        'example': '测试100个策略，显著性水平从0.05调整为0.0005',
    },
    
    # 2. 降低显著性阈值
    'significance_threshold': {
        'sharpe_ratio': 2.0,          # 而非传统的1.0
        't_statistic': 3.0,           # 而非传统的2.0
        'p_value': 0.001,             # 而非传统的0.05
    },
    
    # 3. 样本外验证要求
    'out_of_sample_requirement': {
        'minimum_oos_period': 126,    # 至少6个月
        'is_oos_ratio_threshold': 0.6, # IS/OOS比率>0.6
    },
    
    # 4. 经济逻辑检验
    'economic_sense_check': {
        'requirement': '策略必须有合理的经济解释',
        'avoid': '纯数据拟合、无逻辑支撑的模式',
    },
}
```

---

## 七、Python伪代码框架

### 7.1 回测系统核心架构

见下方完整代码文件...

### 7.2 过拟合检测实现

见下方完整代码文件...

---

## 八、回测局限性声明

### 8.1 回测局限性 vs 实盘有效性

【回测局限性】

1. 文本数据获取困难
   - 历史新闻、社交媒体数据获取成本高
   - 数据质量难以保证
   ⚠️ 回测中使用模拟数据，实盘效果可能差异显著

2. 信号时滞假设
   - 假设信号T日生成T+1日可执行
   - 实际中数据处理可能需要更长时间
   ⚠️ 实盘信号延迟可能更大

3. 执行假设过于理想
   - 假设可以按设定价格成交
   - 未充分考虑大额订单冲击
   ⚠️ 实盘滑点可能更大，特别是小市值股票

4. 市场环境变化
   - 历史回测无法预测未来市场结构变化
   - 监管政策、投资者结构变化
   ⚠️ 策略可能在未来失效

5. 幸存者偏差
   - 即使处理了退市股票，数据质量仍可能有问题
   ⚠️ 历史表现可能高估

【需实盘验证部分】

✓ 信号生成的实时性
✓ 文本数据处理的时间延迟
✓ 实际执行滑点
✓ 情绪指标的准确性
✓ 策略在不同市场环境下的表现
✓ 大规模资金的可扩展性

### 8.2 实盘验证建议

```python
# 实盘验证路线图
LIVE_VALIDATION_ROADMAP = {
    'phase_1': {
        'name': '模拟盘验证',
        'duration': '3个月',
        'capital': '0（模拟资金）',
        'objectives': [
            '验证信号生成的及时性',
            '验证数据源的稳定性',
            '验证交易规则的可执行性',
        ],
        'success_criteria': [
            '信号生成延迟<30分钟',
            '数据源可用性>99%',
            '模拟收益与回测差异<10%',
        ],
    },
    
    'phase_2': {
        'name': '小资金实盘',
        'duration': '6个月',
        'capital': '10-50万',
        'objectives': [
            '验证实际执行效果',
            '测量真实滑点',
            '验证风控机制',
        ],
        'success_criteria': [
            '实际收益与回测差异<20%',
            '滑点控制在预期范围内',
            '最大回撤<回测值*1.2',
        ],
    },
    
    'phase_3': {
        'name': '逐步加仓',
        'duration': '6-12个月',
        'capital': '50-200万',
        'objectives': [
            '验证策略可扩展性',
            '优化执行算法',
            '积累实盘数据',
        ],
        'success_criteria': [
            '收益与资金规模无明显衰减',
            '夏普比率维持>1.0',
            '策略持续有效',
        ],
    },
    
    'phase_4': {
        'name': '规模化运行',
        'duration': '长期',
        'capital': '200万+',
        'objectives': [
            '稳定运行策略',
            '持续监控和优化',
            '风险管理',
        ],
        'monitoring': [
            '每日收益监控',
            '每周指标回顾',
            '每月策略评估',
            '每季度参数调优',
        ],
    },
}
```

---

## 九、总结

### 9.1 回测方案核心要点

1. **数据质量是基础**
   - 使用可靠的数据源
   - 严格处理停牌、涨跌停
   - 正确处理复权

2. **避免未来函数**
   - 信号必须延迟至少1日
   - 使用时点可用数据
   - 建立数据可用性检查

3. **保守的成本假设**
   - 滑点0.1-0.5%
   - 包含所有交易成本
   - 考虑冲击成本

4. **全面的验证方法**
   - 滚动回测
   - 蒙特卡洛模拟
   - 过拟合检测（PBO）

5. **分阶段实盘验证**
   - 模拟盘 → 小资金 → 逐步加仓 → 规模化

### 9.2 关键参数汇总

| 参数类别 | 参数名称 | 推荐值 | 说明 |
|---------|---------|-------|------|
| 回测窗口 | 训练期 | 2-3年 | 参数优化 |
| 回测窗口 | 测试期 | 6个月+ | 样本外验证 |
| 交易成本 | 佣金 | 0.025% | 双向 |
| 交易成本 | 印花税 | 0.1% | 卖出单向 |
| 交易成本 | 滑点 | 0.1% | 正常市场 |
| 风控 | 最大总仓位 | 75% | 硬性限制 |
| 风控 | 单票上限 | 20% | 分散风险 |
| 风控 | 止损 | 7% | 成本止损 |
| 风控 | 时间止损 | 5日 | 强制退出 |

---

*文档生成时间：2024年*
*版本：v1.0*
