# 叙事经济学A股交易风控与仓位管理系统设计

## 一、思维链（CoT）设计推理

### 1.1 设计哲学与核心原则

**核心设计原则：生存优先，收益次之**

在A股这个散户占比99.76%、情绪化交易显著的市场中，风控设计必须遵循以下哲学：

1. **本金保护原则**：任何单笔交易的最大亏损不得超过总资金的2%
2. **渐进式暴露原则**：随着信号确认度提高，逐步增加仓位暴露
3. **快速止损原则**：错误信号必须在最短时间内被证伪并止损
4. **流动性优先原则**：确保在极端行情下能够快速退出

### 1.2 分仓策略设计推理

**为什么需要分仓？**
- A股概念炒作周期15-30天，单个叙事存在突然断裂风险
- 散户情绪化交易导致个股波动剧烈
- 政策驱动特征明显，单一政策可能影响整个板块

**分仓策略设计逻辑：**
```
总仓位 = f(信号强度, 市场情绪周期, 风险等级)
单票仓位 = min(信号强度对应仓位, 板块集中度限制, 流动性约束)
```

### 1.3 杠杆规则设计推理

**A股杠杆的特殊性：**
- 融资融券有标的限制
- 杠杆会放大情绪化交易的波动
- 在叙事断裂时，杠杆会加速亏损

**设计决策：保守使用杠杆**
- 仅在信号极强且市场处于启动/发酵期时考虑杠杆
- 杠杆倍数严格限制
- 设置杠杆熔断机制

### 1.4 空仓机制设计推理

**空仓的本质是主动风险管理**

在以下情况必须空仓：
1. 叙事断裂预警NDW≥0.8（红色预警）
2. 市场进入退潮期
3. 系统性风险事件
4. 连续止损达到阈值

### 1.5 黑天鹅应对设计推理

**A股黑天鹅特征：**
- 政策突变（如教培行业政策）
- 流动性危机（如2015年股灾）
- 外围市场冲击

**应对策略：多层防御**
- 第一层：信号系统预警
- 第二层：仓位自动削减
- 第三层：强制清仓
- 第四层：流动性储备

---

## 二、分仓策略详细设计

### 2.1 单票仓位上限规则

| 风险等级 | 单票最大仓位 | 触发条件 | 硬性/弹性 |
|---------|-------------|---------|----------|
| 低风险 | 25% | SignalScore>0.5，启动/发酵期 | 硬性 |
| 中风险 | 15% | SignalScore 0.3-0.5 | 硬性 |
| 高风险 | 8% | SignalScore<0.3或混沌期 | 硬性 |
| 极端风险 | 0% | NDW≥0.8或退潮期 | 硬性 |

**【硬性规则】单票仓位绝对上限：30%**
- 无论信号多强，单票仓位不得超过30%
- 目的：防止单一叙事断裂导致重大亏损

**【弹性规则】单票仓位可根据流动性调整**
- 日均成交额<1亿的股票，单票仓位上限降至10%
- 日均成交额1-5亿的股票，单票仓位上限降至20%

### 2.2 板块集中度规则

| 集中度等级 | 单一板块仓位上限 | 触发条件 |
|-----------|-----------------|---------|
| 正常 | 50% | 市场处于启动/发酵期 |
| 限制 | 35% | 市场处于高潮期或混沌期 |
| 严格 | 20% | NDW>0.6或退潮期信号 |
| 禁止 | 0% | NDW≥0.8 |

**【硬性规则】板块集中度绝对上限：60%**
- 单一板块（如AI、新能源）总仓位不得超过60%
- 目的：防止板块系统性风险

**【弹性规则】相关性调整**
- 若两个板块相关系数>0.8，视为同一板块计算集中度
- 相关系数计算周期：20个交易日

### 2.3 总仓位控制规则

基于前置研究的仓位矩阵，进行风险强化：

| 信号等级 | 冰点期 | 启动期 | 发酵期 | 高潮期 | 退潮期 | 混沌期 |
|---------|-------|-------|-------|-------|-------|-------|
| 一级(>0.5) | 25% | 55% | 65% | 25% | 0% | 15% |
| 二级(0.3-0.5) | 15% | 35% | 45% | 15% | 0% | 8% |
| 三级(0.15-0.3) | 8% | 18% | 28% | 8% | 0% | 4% |
| 四级(<0.15) | 0% | 5% | 10% | 0% | 0% | 0% |

**【硬性规则】总仓位绝对上限：70%**
- 即使信号最强、市场最优，总仓位不得超过70%
- 保留30%现金作为流动性储备和风险缓冲

**【硬性规则】退潮期强制空仓**
- 市场进入退潮期，总仓位必须降至0%
- 不允许任何理由保留仓位

---

## 三、杠杆使用规则与限制

### 3.1 杠杆使用基本原则

**【硬性规则】默认不使用杠杆**
- 基础策略为现金交易
- 仅在特定条件下才考虑使用杠杆

### 3.2 杠杆启用条件

| 条件维度 | 具体要求 | 权重 |
|---------|---------|-----|
| 信号强度 | SignalScore>0.6 | 必须 |
| 市场周期 | 启动期或发酵期 | 必须 |
| 情绪指标 | NIS>0.7, EDI>0.6 | 必须 |
| 风险预警 | NDW<0.4 | 必须 |
| 历史验证 | 该信号类型近3个月胜率>60% | 参考 |

**【硬性规则】全部必须条件满足方可启用杠杆**
- 任一必须条件不满足，禁止使用杠杆

### 3.3 杠杆倍数限制

| 风险等级 | 最大杠杆倍数 | 维持担保比例要求 |
|---------|-------------|-----------------|
| 低风险 | 1.3倍 | ≥200% |
| 中低风险 | 1.2倍 | ≥220% |
| 中风险 | 1.1倍 | ≥250% |
| 高风险 | 禁止 | - |

**【硬性规则】杠杆倍数绝对上限：1.3倍**
- 无论条件多优，杠杆倍数不得超过1.3倍
- 目的：控制极端情况下的亏损幅度

### 3.4 杠杆熔断机制

| 熔断级别 | 触发条件 | 执行动作 |
|---------|---------|---------|
| 一级预警 | 维持担保比例<250% | 禁止新增杠杆仓位 |
| 二级预警 | 维持担保比例<200% | 强制减仓50% |
| 三级熔断 | 维持担保比例<150% | 强制清仓所有杠杆仓位 |
| 紧急熔断 | 单票亏损>10% | 立即清仓该票杠杆部分 |

**【硬性规则】熔断触发必须立即执行**
- 不允许人工干预延迟
- 系统自动执行

### 3.5 杠杆仓位时间限制

**【弹性规则】杠杆仓位最长持有时间：5个交易日**
- 超过5个交易日必须降低杠杆倍数或清仓
- 目的：防止长期杠杆暴露于不可控风险

---

## 四、空仓机制与避险条件

### 4.1 强制空仓条件

| 空仓类型 | 触发条件 | 执行动作 | 恢复条件 |
|---------|---------|---------|---------|
| 叙事断裂空仓 | NDW≥0.8 | 清仓所有相关叙事仓位 | NDW<0.5持续2日 |
| 退潮期空仓 | 市场周期判定为退潮期 | 清仓所有仓位 | 进入冰点期或启动期 |
| 系统性空仓 | 大盘跌幅>5%或 VIX>30 | 减仓至30%以下 | 大盘企稳3日 |
| 连续止损空仓 | 连续3笔交易止损 | 强制空仓3日 | 3日后重新评估 |
| 政策风险空仓 | 重大政策不确定性 | 减仓至20%以下 | 政策明朗化 |

**【硬性规则】强制空仓必须100%执行**
- 不允许任何理由保留仓位
- 包括"再等等看"、"可能会反弹"等主观判断

### 4.2 空仓期管理规则

**空仓期间操作规范：**

| 空仓天数 | 允许操作 | 禁止操作 |
|---------|---------|---------|
| 第1-2日 | 信号监控、研究分析 | 任何建仓操作 |
| 第3-5日 | 小仓位试盘（≤5%） | 超过10%仓位 |
| 第6日+ | 逐步恢复正常 | 满仓操作 |

**【硬性规则】空仓期每日强制复盘**
- 分析触发空仓的原因
- 评估市场状态变化
- 制定重新入场计划

### 4.3 重新入场条件

| 入场级别 | 条件要求 | 最大仓位 |
|---------|---------|---------|
| 试探性入场 | NDW<0.5，市场周期好转信号 | 15% |
| 确认性入场 | SignalScore>0.4，NIS>0.6 | 35% |
| 正常入场 | 全部信号恢复正常 | 按仓位矩阵执行 |

**【弹性规则】重新入场采用分批策略**
- 第一批：试探仓位（30%）
- 第二批：确认加仓（40%）
- 第三批：完整仓位（30%）
- 每批间隔至少1个交易日

---

## 五、黑天鹅事件应对预案

### 5.1 极端行情识别指标

| 指标类型 | 具体指标 | 预警阈值 | 危险阈值 |
|---------|---------|---------|---------|
| 波动率 | 个股日波动 | >10% | >15% |
| 波动率 | 大盘日波动 | >3% | >5% |
| 流动性 | 个股成交额萎缩 | <50%均值 | <30%均值 |
| 流动性 | 板块成交额萎缩 | <40%均值 | <25%均值 |
| 情绪 | 涨跌家数比 | <1:4 | <1:9 |
| 情绪 | 涨停家数 | <10家 | <5家 |
| 系统性 | 融资余额变化 | 单日-5% | 单日-10% |

### 5.2 分级应对策略

#### 一级预警（黄色预警）
**触发条件：**
- 任一指标达到预警阈值
- NDW 0.6-0.7

**执行动作：**
- 减仓20%
- 暂停新增仓位
- 加强监控频率（每30分钟）

**【弹性规则】可根据具体情况调整减仓幅度**

#### 二级预警（橙色预警）
**触发条件：**
- 任一指标达到危险阈值
- NDW 0.7-0.8
- 或两个以上指标达到预警阈值

**执行动作：**
- 减仓50%
- 所有持仓设置 tighter 止损（-5%）
- 准备清仓预案

**【硬性规则】减仓50%必须执行**

#### 三级预警（红色预警）
**触发条件：**
- NDW≥0.8
- 或系统性风险事件
- 或三个以上指标达到危险阈值

**执行动作：**
- 清仓所有仓位
- 进入空仓状态
- 启动流动性保护

**【硬性规则】清仓必须立即执行，不得犹豫**

### 5.3 流动性风险管理

| 流动性等级 | 判定标准 | 应对措施 |
|-----------|---------|---------|
| 正常 | 日均成交额>5亿 | 正常交易 |
| 关注 | 日均成交额2-5亿 | 仓位上限降至70% |
| 紧张 | 日均成交额0.5-2亿 | 仓位上限降至40%，单次交易≤5%仓位 |
| 危机 | 日均成交额<0.5亿 | 禁止新开仓，逐步减仓 |

**【硬性规则】流动性危机时禁止一切买入操作**

### 5.4 熔断应对预案

**A股熔断机制背景：**
- 大盘跌幅≥5%：暂停交易15分钟
- 大盘跌幅≥7%：当日停止交易

**应对策略：**

| 熔断情况 | 持仓状态 | 次日操作 |
|---------|---------|---------|
| 触发5%熔断 | 减仓至50%以下 | 开盘减仓至30%以下 |
| 触发7%熔断 | 减仓至30%以下 | 开盘减仓至空仓或10% |
| 连续熔断 | 清仓 | 空仓观望至少3日 |

**【硬性规则】熔断次日必须执行减仓计划**

---

## 六、风险等级分类标准

### 6.1 风险等级评估矩阵

| 风险等级 | 综合评分 | 市场周期 | NDW | 特征描述 |
|---------|---------|---------|-----|---------|
| R1-极低 | >0.6 | 启动/发酵期 | <0.3 | 信号强，情绪健康，风险可控 |
| R2-较低 | 0.45-0.6 | 启动/发酵期 | 0.3-0.5 | 信号较强，需关注风险 |
| R3-中等 | 0.3-0.45 | 高潮/冰点期 | 0.5-0.6 | 信号一般，市场不确定 |
| R4-较高 | 0.15-0.3 | 高潮/混沌期 | 0.6-0.7 | 信号弱，风险上升 |
| R5-极高 | <0.15 | 退潮期 | >0.7 | 信号极弱，风险极高 |

### 6.2 各风险等级应对策略

#### R1-极低风险
**【弹性规则】**
- 可按仓位矩阵上限配置
- 可考虑适度杠杆（≤1.2倍）
- 止损线可放宽至-8%
- 允许持股时间延长至7日

#### R2-较低风险
**【弹性规则】**
- 仓位按矩阵执行
- 禁止杠杆
- 止损线-7%
- 持股时间不超过5日

#### R3-中等风险
**【硬性规则】**
- 仓位降至矩阵的80%
- 禁止杠杆
- 止损线收紧至-5%
- 持股时间不超过3日
- 单票仓位不超过15%

#### R4-较高风险
**【硬性规则】**
- 仓位降至矩阵的50%
- 总仓位不超过25%
- 止损线收紧至-4%
- 持股时间不超过2日
- 单票仓位不超过8%
- 每日强制复盘

#### R5-极高风险
**【硬性规则】**
- 强制空仓或仓位≤5%
- 禁止任何新开仓
- 清仓所有高风险持仓
- 进入避险模式
- 每日评估市场状态

---

## 七、整体风险控制框架

### 7.1 多层级风控体系架构

```
┌─────────────────────────────────────────────────────────────┐
│                    第一层：信号层风控                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │  NIS    │  │  EDI    │  │  NDW    │  │ 周期识别 │        │
│  │ 监控    │  │ 监控    │  │ 监控    │  │  监控   │        │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘        │
└───────┼────────────┼────────────┼────────────┼──────────────┘
        │            │            │            │
        └────────────┴──────┬─────┴────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    第二层：仓位层风控                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │ 总仓位  │  │ 单票仓位│  │板块集中度│  │ 杠杆控制 │        │
│  │ 控制    │  │ 控制    │  │  控制   │  │  控制   │        │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘        │
└───────┼────────────┼────────────┼────────────┼──────────────┘
        │            │            │            │
        └────────────┴──────┬─────┴────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    第三层：交易层风控                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │ 止损    │  │ 时间    │  │ 流动性  │  │ 熔断    │        │
│  │ 控制    │  │ 控制    │  │  控制   │  │  控制   │        │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘        │
└───────┼────────────┼────────────┼────────────┼──────────────┘
        │            │            │            │
        └────────────┴──────┬─────┴────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    第四层：系统层风控                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │ 黑天鹅  │  │ 空仓    │  │ 风险等级│  │ 回撤    │        │
│  │ 应对    │  │ 机制    │  │  管理   │  │  控制   │        │
│  └─────────┘  └─────────┘  └─────────┘  └─────────┘        │
└─────────────────────────────────────────────────────────────┘
```

### 7.2 硬性规则汇总

| 规则编号 | 规则内容 | 违反后果 |
|---------|---------|---------|
| H-001 | 单票仓位绝对上限30% | 强制减仓 |
| H-002 | 板块集中度绝对上限60% | 强制减仓 |
| H-003 | 总仓位绝对上限70% | 强制减仓 |
| H-004 | 退潮期强制空仓 | 违规处罚 |
| H-005 | NDW≥0.8强制清仓 | 立即执行 |
| H-006 | 杠杆倍数绝对上限1.3倍 | 禁止超杠杆 |
| H-007 | 维持担保比例<150%强制清仓 | 立即执行 |
| H-008 | 熔断次日必须减仓 | 强制执行 |
| H-009 | 流动性危机禁止买入 | 系统拦截 |
| H-010 | R5风险等级强制空仓 | 强制执行 |
| H-011 | 连续3笔止损强制空仓3日 | 强制执行 |
| H-012 | 成本亏损≥7%必须清仓 | 立即执行 |

### 7.3 弹性规则汇总

| 规则编号 | 规则内容 | 调整空间 |
|---------|---------|---------|
| E-001 | 单票仓位可根据流动性调整 | 10%-30% |
| E-002 | 重新入场采用分批策略 | 2-4批 |
| E-003 | R1风险等级可考虑适度杠杆 | 1-1.2倍 |
| E-004 | R1风险等级止损线可放宽 | -7%至-8% |
| E-005 | 一级预警减仓幅度 | 10%-30% |
| E-006 | 空仓期试盘仓位 | 3%-8% |
| E-007 | 杠杆仓位持有时间 | 3-7日 |

### 7.4 回撤控制规则

| 回撤幅度 | 应对措施 | 规则类型 |
|---------|---------|---------|
| 回撤5% | 减仓20%，收紧止损 | 弹性 |
| 回撤10% | 减仓40%，禁止杠杆 | 硬性 |
| 回撤15% | 减仓60%，单票仓位≤10% | 硬性 |
| 回撤20% | 强制空仓，暂停交易1周 | 硬性 |
| 回撤30% | 强制空仓，全面复盘，暂停交易1月 | 硬性 |

**【硬性规则】回撤控制优先于信号系统**
- 即使信号再强，回撤达到阈值必须执行减仓

---

## 八、Python伪代码框架

### 8.1 核心风控类设计

```python
"""
叙事经济学A股交易风控与仓位管理系统
Risk Control and Position Management System
"""

from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np


class RiskLevel(Enum):
    """风险等级枚举"""
    R1_EXTREMELY_LOW = 1  # 极低风险
    R2_LOW = 2            # 较低风险
    R3_MEDIUM = 3         # 中等风险
    R4_HIGH = 4           # 较高风险
    R5_EXTREMELY_HIGH = 5 # 极高风险


class MarketCycle(Enum):
    """市场周期枚举"""
    ICE = "冰点期"
    START = "启动期"
    FERMENT = "发酵期"
    PEAK = "高潮期"
    DECLINE = "退潮期"
    CHAOS = "混沌期"


@dataclass
class SignalMetrics:
    """信号指标数据类"""
    nis: float  # 叙事强度指标
    edi: float  # 情绪扩散指标
    ndw: float  # 叙事断裂预警
    market_cycle: MarketCycle
    
    @property
    def signal_score(self) -> float:
        """计算综合评分"""
        # M_cycle为周期乘数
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


@dataclass
class PositionLimits:
    """仓位限制数据类"""
    max_single_position: float  # 单票最大仓位
    max_sector_concentration: float  # 板块最大集中度
    max_total_position: float  # 总仓位上限
    max_leverage: float  # 最大杠杆倍数


class RiskControlSystem:
    """
    风控系统核心类
    """
    
    # 硬性规则常量
    HARD_LIMITS = {
        'max_single_position': 0.30,      # H-001
        'max_sector_concentration': 0.60,  # H-002
        'max_total_position': 0.70,        # H-003
        'max_leverage': 1.30,              # H-006
        'stop_loss_pct': 0.07,             # H-012
        'ndw_liquidation': 0.80,           # H-005
        'margin_call_ratio': 1.50,         # H-007
    }
    
    # 仓位矩阵（基于信号等级和市场周期）
    POSITION_MATRIX = {
        # 信号等级 -> 市场周期 -> 仓位比例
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
    
    def __init__(self, total_capital: float):
        """
        初始化风控系统
        
        Args:
            total_capital: 总资金
        """
        self.total_capital = total_capital
        self.current_positions = {}  # 当前持仓
        self.sector_exposure = {}    # 板块暴露
        self.risk_level = RiskLevel.R3_MEDIUM
        self.consecutive_stops = 0   # 连续止损次数
        self.current_drawdown = 0.0  # 当前回撤
        self.peak_capital = total_capital  # 峰值资金
        
    def calculate_risk_level(self, signals: SignalMetrics) -> RiskLevel:
        """
        计算当前风险等级
        
        Args:
            signals: 信号指标
            
        Returns:
            RiskLevel: 风险等级
        """
        score = signals.signal_score
        ndw = signals.ndw
        cycle = signals.market_cycle
        
        # R5: 极高风险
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
        获取仓位限制
        
        Args:
            signals: 信号指标
            
        Returns:
            PositionLimits: 仓位限制
        """
        risk_level = self.calculate_risk_level(signals)
        score = signals.signal_score
        
        # 确定信号等级
        if score > 0.5:
            signal_level = 'level_1'
        elif score > 0.3:
            signal_level = 'level_2'
        elif score > 0.15:
            signal_level = 'level_3'
        else:
            signal_level = 'level_4'
        
        # 基础仓位
        base_position = self.POSITION_MATRIX[signal_level][signals.market_cycle]
        
        # 根据风险等级调整
        risk_adjustment = {
            RiskLevel.R1_EXTREMELY_LOW: 1.0,
            RiskLevel.R2_LOW: 1.0,
            RiskLevel.R3_MEDIUM: 0.8,
            RiskLevel.R4_HIGH: 0.5,
            RiskLevel.R5_EXTREMELY_HIGH: 0.05,
        }
        
        adjusted_position = base_position * risk_adjustment[risk_level]
        
        # 应用硬性限制
        max_total = min(adjusted_position, self.HARD_LIMITS['max_total_position'])
        
        # 单票仓位限制
        single_limits = {
            RiskLevel.R1_EXTREMELY_LOW: 0.25,
            RiskLevel.R2_LOW: 0.15,
            RiskLevel.R3_MEDIUM: 0.15,
            RiskLevel.R4_HIGH: 0.08,
            RiskLevel.R5_EXTREMELY_HIGH: 0.00,
        }
        max_single = min(single_limits[risk_level], self.HARD_LIMITS['max_single_position'])
        
        # 板块集中度限制
        sector_limits = {
            RiskLevel.R1_EXTREMELY_LOW: 0.50,
            RiskLevel.R2_LOW: 0.50,
            RiskLevel.R3_MEDIUM: 0.35,
            RiskLevel.R4_HIGH: 0.20,
            RiskLevel.R5_EXTREMELY_HIGH: 0.00,
        }
        max_sector = min(sector_limits[risk_level], self.HARD_LIMITS['max_sector_concentration'])
        
        # 杠杆限制
        leverage = self._calculate_leverage(signals, risk_level)
        
        return PositionLimits(
            max_single_position=max_single,
            max_sector_concentration=max_sector,
            max_total_position=max_total,
            max_leverage=leverage
        )
    
    def _calculate_leverage(self, signals: SignalMetrics, risk_level: RiskLevel) -> float:
        """
        计算允许的杠杆倍数
        
        Args:
            signals: 信号指标
            risk_level: 风险等级
            
        Returns:
            float: 杠杆倍数
        """
        # 默认无杠杆
        leverage = 1.0
        
        # 仅R1和R2风险等级可考虑杠杆
        if risk_level not in [RiskLevel.R1_EXTREMELY_LOW, RiskLevel.R2_LOW]:
            return leverage
        
        # 杠杆启用条件检查
        if signals.signal_score <= 0.6:
            return leverage
        if signals.market_cycle not in [MarketCycle.START, MarketCycle.FERMENT]:
            return leverage
        if signals.nis <= 0.7 or signals.edi <= 0.6:
            return leverage
        if signals.ndw >= 0.4:
            return leverage
        
        # 根据风险等级确定杠杆倍数
        if risk_level == RiskLevel.R1_EXTREMELY_LOW:
            leverage = 1.2  # 弹性规则E-003
        elif risk_level == RiskLevel.R2_LOW:
            leverage = 1.1
        
        # 应用硬性限制
        return min(leverage, self.HARD_LIMITS['max_leverage'])
    
    def check_stop_loss(self, position: Dict) -> bool:
        """
        检查是否触发止损
        
        Args:
            position: 持仓信息
            
        Returns:
            bool: 是否触发止损
        """
        # 成本止损
        current_loss = (position['current_price'] - position['cost_price']) / position['cost_price']
        if current_loss <= -self.HARD_LIMITS['stop_loss_pct']:
            return True
        
        # 时间止损
        if position['holding_days'] >= 5 and current_loss < 0:
            return True
        
        return False
    
    def check_forced_liquidation(self, signals: SignalMetrics) -> Tuple[bool, str]:
        """
        检查是否触发强制清仓
        
        Args:
            signals: 信号指标
            
        Returns:
            Tuple[bool, str]: (是否清仓, 原因)
        """
        # H-005: NDW≥0.8强制清仓
        if signals.ndw >= self.HARD_LIMITS['ndw_liquidation']:
            return True, f"NDW预警触发: {signals.ndw:.2f} >= 0.8"
        
        # H-003: 退潮期强制空仓
        if signals.market_cycle == MarketCycle.DECLINE:
            return True, "市场进入退潮期"
        
        # H-011: 连续3笔止损强制空仓
        if self.consecutive_stops >= 3:
            return True, f"连续止损{self.consecutive_stops}次"
        
        # H-010: R5风险等级强制空仓
        risk_level = self.calculate_risk_level(signals)
        if risk_level == RiskLevel.R5_EXTREMELY_HIGH:
            return True, "风险等级R5-极高"
        
        return False, ""
    
    def check_drawdown_control(self) -> Tuple[bool, float]:
        """
        检查回撤控制
        
        Returns:
            Tuple[bool, float]: (是否触发, 目标仓位)
        """
        # 计算当前回撤
        self.current_drawdown = (self.peak_capital - self.total_capital) / self.peak_capital
        
        dd = self.current_drawdown
        
        # 回撤10%：减仓40%
        if dd >= 0.10:
            return True, 0.30  # 目标仓位30%
        
        # 回撤15%：减仓60%
        if dd >= 0.15:
            return True, 0.20  # 目标仓位20%
        
        # 回撤20%：强制空仓
        if dd >= 0.20:
            return True, 0.00  # 空仓
        
        # 回撤5%：减仓20%
        if dd >= 0.05:
            return True, 0.50  # 目标仓位50%
        
        return False, 1.0
    
    def check_black_swan(self, market_data: Dict) -> Tuple[bool, int, str]:
        """
        检查黑天鹅事件
        
        Args:
            market_data: 市场数据
            
        Returns:
            Tuple[bool, int, str]: (是否触发, 预警级别, 原因)
        """
        # 三级预警（红色）
        if market_data.get('ndw', 0) >= 0.8:
            return True, 3, "NDW红色预警"
        
        if market_data.get('market_drop', 0) >= 0.07:
            return True, 3, "大盘跌幅≥7%"
        
        # 二级预警（橙色）
        if market_data.get('ndw', 0) >= 0.7:
            return True, 2, "NDW橙色预警"
        
        if market_data.get('market_drop', 0) >= 0.05:
            return True, 2, "大盘跌幅≥5%"
        
        if market_data.get('up_down_ratio', 1) <= 0.25:
            return True, 2, "涨跌家数比<1:4"
        
        # 一级预警（黄色）
        if market_data.get('ndw', 0) >= 0.6:
            return True, 1, "NDW黄色预警"
        
        if market_data.get('market_drop', 0) >= 0.03:
            return True, 1, "大盘跌幅≥3%"
        
        return False, 0, ""
    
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
            return False, f"强制清仓状态: {reason}"
        
        # 检查黑天鹅预警
        is_black_swan, level, bs_reason = self.check_black_swan(market_data)
        if is_black_swan and level >= 2:
            return False, f"黑天鹅预警级别{level}: {bs_reason}"
        
        # 检查回撤控制
        should_reduce, target = self.check_drawdown_control()
        if should_reduce and target == 0:
            return False, "回撤控制-强制空仓"
        
        # 检查流动性
        if market_data.get('avg_turnover', float('inf')) < 50_000_000:
            return False, "流动性不足，禁止开仓"
        
        # 获取仓位限制
        limits = self.get_position_limits(signals)
        
        # 检查总仓位
        current_total = sum(self.current_positions.values())
        if current_total >= limits.max_total_position:
            return False, f"总仓位已达上限: {current_total:.2%} >= {limits.max_total_position:.2%}"
        
        # 检查板块集中度
        current_sector = self.sector_exposure.get(sector, 0)
        if current_sector >= limits.max_sector_concentration:
            return False, f"板块集中度已达上限: {current_sector:.2%} >= {limits.max_sector_concentration:.2%}"
        
        return True, "可以开仓"
    
    def calculate_position_size(self, stock_code: str, sector: str,
                                signals: SignalMetrics, stock_price: float,
                                avg_turnover: float) -> float:
        """
        计算开仓仓位
        
        Args:
            stock_code: 股票代码
            sector: 所属板块
            signals: 信号指标
            stock_price: 当前股价
            avg_turnover: 日均成交额
            
        Returns:
            float: 建议仓位比例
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
        current_total = sum(self.current_positions.values())
        available_total = limits.max_total_position - current_total
        position = min(position, available_total)
        
        return max(0, position)  # 确保非负


class PositionManager:
    """
    仓位管理器
    """
    
    def __init__(self, risk_system: RiskControlSystem):
        self.risk_system = risk_system
        self.positions = {}
        self.cash = risk_system.total_capital
        
    def open_position(self, stock_code: str, sector: str, 
                      signals: SignalMetrics, market_data: Dict) -> Dict:
        """
        开仓操作
        
        Args:
            stock_code: 股票代码
            sector: 所属板块
            signals: 信号指标
            market_data: 市场数据
            
        Returns:
            Dict: 开仓结果
        """
        # 检查是否可以开仓
        can_open, reason = self.risk_system.can_open_position(
            stock_code, sector, signals, market_data
        )
        
        if not can_open:
            return {'success': False, 'reason': reason}
        
        # 计算仓位
        position_size = self.risk_system.calculate_position_size(
            stock_code, sector, signals,
            market_data.get('price', 0),
            market_data.get('avg_turnover', 0)
        )
        
        if position_size <= 0:
            return {'success': False, 'reason': '计算仓位为0'}
        
        # 执行开仓
        position_value = self.risk_system.total_capital * position_size
        
        # 更新持仓
        self.positions[stock_code] = {
            'sector': sector,
            'size': position_size,
            'value': position_value,
            'entry_price': market_data.get('price', 0),
            'current_price': market_data.get('price', 0),
            'entry_date': market_data.get('date'),
            'holding_days': 0,
        }
        
        self.cash -= position_value
        
        return {
            'success': True,
            'stock_code': stock_code,
            'position_size': position_size,
            'position_value': position_value,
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
        pnl = (position['current_price'] - position['entry_price']) / position['entry_price']
        
        # 更新资金
        self.cash += position['value'] * (1 + pnl)
        
        # 删除持仓
        del self.positions[stock_code]
        
        # 更新连续止损计数
        if pnl < 0:
            self.risk_system.consecutive_stops += 1
        else:
            self.risk_system.consecutive_stops = 0
        
        return {
            'success': True,
            'stock_code': stock_code,
            'pnl': pnl,
            'reason': reason,
        }
    
    def update_positions(self, market_data: Dict):
        """
        更新持仓状态
        
        Args:
            market_data: 市场数据
        """
        for stock_code, position in self.positions.items():
            # 更新价格
            if stock_code in market_data:
                position['current_price'] = market_data[stock_code].get('price', position['current_price'])
            
            # 更新持仓天数
            position['holding_days'] += 1
            
            # 检查止损
            if self.risk_system.check_stop_loss(position):
                self.close_position(stock_code, '止损触发')


# 使用示例
if __name__ == "__main__":
    # 初始化风控系统
    risk_system = RiskControlSystem(total_capital=1_000_000)
    
    # 创建信号
    signals = SignalMetrics(
        nis=0.75,
        edi=0.65,
        ndw=0.25,
        market_cycle=MarketCycle.FERMENT
    )
    
    # 获取仓位限制
    limits = risk_system.get_position_limits(signals)
    print(f"当前风险等级: {risk_system.calculate_risk_level(signals)}")
    print(f"总仓位上限: {limits.max_total_position:.2%}")
    print(f"单票仓位上限: {limits.max_single_position:.2%}")
    print(f"板块集中度上限: {limits.max_sector_concentration:.2%}")
    print(f"杠杆倍数: {limits.max_leverage:.2f}x")
```

### 8.2 风控监控模块

```python
class RiskMonitor:
    """
    实时监控模块
    """
    
    def __init__(self, risk_system: RiskControlSystem, position_manager: PositionManager):
        self.risk_system = risk_system
        self.position_manager = position_manager
        self.alerts = []
        
    def monitor(self, signals: SignalMetrics, market_data: Dict):
        """
        执行监控
        """
        # 检查强制清仓
        should_liquidate, reason = self.risk_system.check_forced_liquidation(signals)
        if should_liquidate:
            self._trigger_alert('CRITICAL', f'强制清仓: {reason}')
            self._liquidate_all()
            return
        
        # 检查黑天鹅
        is_black_swan, level, bs_reason = self.risk_system.check_black_swan(market_data)
        if is_black_swan:
            self._trigger_alert('WARNING', f'黑天鹅预警{level}级: {bs_reason}')
            if level >= 2:
                self._reduce_positions(0.5 if level == 2 else 1.0)
        
        # 检查回撤
        should_reduce, target = self.risk_system.check_drawdown_control()
        if should_reduce:
            self._trigger_alert('WARNING', f'回撤控制: 目标仓位{target:.2%}')
            self._reduce_to_target(target)
        
        # 更新持仓
        self.position_manager.update_positions(market_data)
        
    def _trigger_alert(self, level: str, message: str):
        """触发警报"""
        alert = {'level': level, 'message': message, 'timestamp': datetime.now()}
        self.alerts.append(alert)
        print(f"[{level}] {message}")
        
    def _liquidate_all(self):
        """清仓所有持仓"""
        for stock_code in list(self.position_manager.positions.keys()):
            self.position_manager.close_position(stock_code, '系统强制清仓')
            
    def _reduce_positions(self, ratio: float):
        """减仓"""
        # 按比例减仓
        pass
        
    def _reduce_to_target(self, target: float):
        """减仓至目标仓位"""
        current = sum(p['size'] for p in self.position_manager.positions.values())
        if current > target:
            # 减仓逻辑
            pass
```

---

## 九、总结

### 9.1 核心设计要点

1. **四层风控体系**：信号层、仓位层、交易层、系统层，层层递进
2. **12条硬性规则**：不可突破的底线，确保资金安全
3. **7条弹性规则**：根据具体情况灵活调整
4. **5级风险分类**：从R1到R5，精准匹配应对策略
5. **多维度止损**：成本止损、时间止损、信号止损

### 9.2 关键参数汇总

| 参数类别 | 参数名称 | 数值 | 规则类型 |
|---------|---------|-----|---------|
| 单票仓位 | 绝对上限 | 30% | 硬性 |
| 板块集中度 | 绝对上限 | 60% | 硬性 |
| 总仓位 | 绝对上限 | 70% | 硬性 |
| 杠杆倍数 | 绝对上限 | 1.3倍 | 硬性 |
| 止损线 | 成本止损 | -7% | 硬性 |
| NDW预警 | 强制清仓 | ≥0.8 | 硬性 |
| 连续止损 | 强制空仓 | 3次 | 硬性 |
| 回撤控制 | 强制空仓 | 20% | 硬性 |

### 9.3 实施建议

1. **系统优先**：所有规则必须程序化执行，避免人为干预
2. **定期回测**：每月对风控规则进行回测验证
3. **持续优化**：根据市场变化调整弹性规则参数
4. **压力测试**：定期进行极端行情压力测试
5. **日志记录**：所有风控操作必须详细记录，便于复盘分析

---

*文档版本：v1.0*
*设计日期：2025年*
*适用范围：叙事经济学A股交易策略*
