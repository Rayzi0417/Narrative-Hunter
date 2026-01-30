"""
Module D: The Trader (风控与执行模块)
仓位管理、止损计算、交易计划生成

Based on Master Plan 4.4: Module D - Smart Money Guard
- Position Sizing based on Narrative Tier
- Stop-Loss calculation with Hard Stop + Tech Stop
- Trade Plan generation

Author: Narrative Hunter System
Version: 1.0
"""

import sys
import io
import os
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import json

# 安全设置 UTF-8 编码（避免重复包装）
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except:
            pass
    elif sys.stdout and not sys.stdout.closed and hasattr(sys.stdout, 'buffer'):
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
        except:
            pass

_safe_utf8_stdout()


# ==================== 配置参数 ====================

# 默认资金配置
DEFAULT_CAPITAL = 1_000_000  # 默认总资金 100万

# 仓位配置
POSITION_CONFIG = {
    'S_TIER': {
        'max_position_pct': 0.25,    # S级叙事最大仓位 25%
        'narrative_threshold': 80,    # S级叙事分阈值
        'quant_threshold': 70,        # S级量化分阈值
    },
    'A_TIER': {
        'max_position_pct': 0.15,    # A级叙事最大仓位 15%
        'narrative_threshold': 60,    # A级叙事分阈值
        'quant_threshold': 50,        # A级量化分阈值
    },
    'B_TIER': {
        'max_position_pct': 0.10,    # B级叙事最大仓位 10%
        'narrative_threshold': 40,    # B级叙事分阈值
        'quant_threshold': 30,        # B级量化分阈值
    },
}

# 止损配置
STOP_LOSS_CONFIG = {
    'hard_stop_pct': 0.07,           # 硬止损 -7%
    'trailing_stop_pct': 0.05,       # 移动止损 -5%
    'profit_lock_threshold': 0.10,   # 盈利锁定阈值 +10%
    'profit_lock_pct': 0.50,         # 锁定盈利的 50%
}


# ==================== 数据结构 ====================

@dataclass
class TradePlan:
    """交易计划"""
    action: str                      # BUY / WAIT / SELL
    symbol: str                      # 股票代码
    stock_name: str                  # 股票名称
    narrative_tier: str              # 叙事等级 S/A/B
    narrative_score: int             # 叙事分
    quant_score: int                 # 量化分
    proposed_size: float             # 建议仓位金额
    position_pct: float              # 仓位百分比
    entry_price: float               # 入场价格
    stop_loss_price: float           # 止损价格
    stop_loss_pct: float             # 止损幅度
    target_price: float              # 目标价格
    risk_reward_ratio: float         # 盈亏比
    reason: str                      # 交易理由
    signals: List[str]               # 信号列表
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'action': self.action,
            'symbol': self.symbol,
            'stock_name': self.stock_name,
            'narrative_tier': self.narrative_tier,
            'narrative_score': self.narrative_score,
            'quant_score': self.quant_score,
            'proposed_size': self.proposed_size,
            'position_pct': self.position_pct,
            'entry_price': self.entry_price,
            'stop_loss_price': self.stop_loss_price,
            'stop_loss_pct': self.stop_loss_pct,
            'target_price': self.target_price,
            'risk_reward_ratio': self.risk_reward_ratio,
            'reason': self.reason,
            'signals': self.signals,
            'timestamp': self.timestamp.isoformat(),
        }
    
    def to_markdown(self) -> str:
        """转换为 Markdown 格式"""
        action_emoji = "🟢" if self.action == "BUY" else "🟡" if self.action == "WAIT" else "🔴"
        
        md = f"""
## {action_emoji} 交易计划: {self.symbol} {self.stock_name}

| 项目 | 详情 |
|------|------|
| **操作建议** | {self.action} |
| **股票代码** | {self.symbol} |
| **股票名称** | {self.stock_name} |
| **叙事等级** | {self.narrative_tier} (评分: {self.narrative_score}) |
| **技术评分** | {self.quant_score}/100 |
| **建议仓位** | ¥{self.proposed_size:,.0f} ({self.position_pct:.1%}) |
| **入场价格** | ¥{self.entry_price:.2f} |
| **止损价格** | ¥{self.stop_loss_price:.2f} (风险: {self.stop_loss_pct:.1%}) |
| **目标价格** | ¥{self.target_price:.2f} |
| **盈亏比** | {self.risk_reward_ratio:.1f}:1 |

### 📋 交易理由
{self.reason}

### 🚦 信号列表
"""
        for signal in self.signals:
            md += f"- {signal}\n"
        
        md += f"\n*生成时间: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}*\n"
        
        return md


# ==================== 仓位计算 ====================

def get_narrative_tier(narrative_score: int, quant_score: int) -> Tuple[str, float]:
    """
    根据叙事分和量化分确定叙事等级和最大仓位
    
    Args:
        narrative_score: 叙事评分 (0-100)
        quant_score: 量化评分 (0-100)
    
    Returns:
        (叙事等级, 最大仓位百分比)
    """
    # S-Tier: 叙事分 >= 80 且 量化分 >= 70
    if narrative_score >= POSITION_CONFIG['S_TIER']['narrative_threshold'] and \
       quant_score >= POSITION_CONFIG['S_TIER']['quant_threshold']:
        return 'S-Tier', POSITION_CONFIG['S_TIER']['max_position_pct']
    
    # A-Tier: 叙事分 >= 60 且 量化分 >= 50
    if narrative_score >= POSITION_CONFIG['A_TIER']['narrative_threshold'] and \
       quant_score >= POSITION_CONFIG['A_TIER']['quant_threshold']:
        return 'A-Tier', POSITION_CONFIG['A_TIER']['max_position_pct']
    
    # B-Tier: 叙事分 >= 40 且 量化分 >= 30
    if narrative_score >= POSITION_CONFIG['B_TIER']['narrative_threshold'] and \
       quant_score >= POSITION_CONFIG['B_TIER']['quant_threshold']:
        return 'B-Tier', POSITION_CONFIG['B_TIER']['max_position_pct']
    
    # 不满足任何条件
    return 'No-Tier', 0.0


def calculate_position_size(
    total_capital: float = DEFAULT_CAPITAL,
    narrative_score: int = 0,
    quant_score: int = 0,
) -> Tuple[float, float, str]:
    """
    计算仓位大小
    
    基于 Master Plan 逻辑：
    - S-Tier (叙事>=80, 量化>=70): 最大仓位 25%
    - A-Tier (叙事>=60): 标准仓位 15%
    - B-Tier (叙事>=40): 小仓位 10%
    - 其他: 0%
    
    Args:
        total_capital: 总资金（默认100万）
        narrative_score: 叙事评分
        quant_score: 量化评分
    
    Returns:
        (仓位金额, 仓位百分比, 叙事等级)
    """
    tier, position_pct = get_narrative_tier(narrative_score, quant_score)
    
    position_size = total_capital * position_pct
    
    return position_size, position_pct, tier


# ==================== 止损计算 ====================

def calculate_stop_loss(
    entry_price: float,
    ma20_price: float = 0.0,
    hard_stop_pct: float = STOP_LOSS_CONFIG['hard_stop_pct'],
) -> Tuple[float, float]:
    """
    计算止损价格
    
    逻辑：
    - Hard_Stop = Entry * (1 - 7%)  硬止损
    - Tech_Stop = MA20_Price        技术止损
    - Final_Stop = MAX(Hard_Stop, Tech_Stop)  取较高者
    
    Args:
        entry_price: 入场价格
        ma20_price: 20日均线价格
        hard_stop_pct: 硬止损百分比（默认7%）
    
    Returns:
        (止损价格, 止损幅度百分比)
    """
    # 硬止损（最大亏损 -7%）
    hard_stop = entry_price * (1 - hard_stop_pct)
    
    # 技术止损（20日均线）
    tech_stop = ma20_price if ma20_price > 0 else 0
    
    # 取较高者（更保守的止损）
    final_stop = max(hard_stop, tech_stop)
    
    # 计算止损幅度
    stop_loss_pct = (final_stop - entry_price) / entry_price
    
    return round(final_stop, 2), round(stop_loss_pct * 100, 2)


def calculate_target_price(
    entry_price: float,
    stop_loss_price: float,
    risk_reward_ratio: float = 2.0,
) -> float:
    """
    计算目标价格（基于盈亏比）
    
    Args:
        entry_price: 入场价格
        stop_loss_price: 止损价格
        risk_reward_ratio: 盈亏比（默认2:1）
    
    Returns:
        目标价格
    """
    risk = entry_price - stop_loss_price
    reward = risk * risk_reward_ratio
    target_price = entry_price + reward
    
    return round(target_price, 2)


# ==================== 交易计划生成 ====================

def generate_trade_plan(
    stock_code: str,
    stock_name: str,
    entry_price: float,
    narrative_info: Dict,
    quant_info: Dict,
    total_capital: float = DEFAULT_CAPITAL,
) -> TradePlan:
    """
    生成完整交易计划
    
    Args:
        stock_code: 股票代码
        stock_name: 股票名称
        entry_price: 入场价格
        narrative_info: 叙事信息 {'score': int, 'name': str, 'stage': str}
        quant_info: 量化信息 {'score': int, 'ma20': float, 'signals': list}
        total_capital: 总资金
    
    Returns:
        TradePlan 交易计划
    """
    # 提取信息
    narrative_score = narrative_info.get('score', 0)
    narrative_name = narrative_info.get('name', '未知叙事')
    narrative_stage = narrative_info.get('stage', '未知')
    
    quant_score = quant_info.get('score', 0)
    ma20_price = quant_info.get('ma20', 0)
    quant_signals = quant_info.get('signals', [])
    
    # 1. 计算仓位
    position_size, position_pct, tier = calculate_position_size(
        total_capital, narrative_score, quant_score
    )
    
    # 2. 计算止损
    stop_loss_price, stop_loss_pct = calculate_stop_loss(entry_price, ma20_price)
    
    # 3. 计算目标价（盈亏比 2:1）
    target_price = calculate_target_price(entry_price, stop_loss_price, 2.0)
    
    # 4. 计算盈亏比
    risk = abs(entry_price - stop_loss_price)
    reward = abs(target_price - entry_price)
    risk_reward_ratio = reward / risk if risk > 0 else 0
    
    # 5. 确定操作建议
    if position_pct > 0:
        action = "BUY"
    else:
        action = "WAIT"
    
    # 6. 整合信号列表
    signals = []
    signals.append(f"叙事: {narrative_name} ({narrative_stage})")
    signals.append(f"叙事评分: {narrative_score}/100 ({tier})")
    signals.append(f"量化评分: {quant_score}/100")
    signals.extend(quant_signals)
    
    # 7. 生成交易理由
    if action == "BUY":
        reason = f"检测到 {tier} 叙事信号「{narrative_name}」，" \
                 f"叙事处于{narrative_stage}阶段，叠加技术面{_describe_quant_signals(quant_signals)}，" \
                 f"建议以 {position_pct:.0%} 仓位入场。"
    else:
        reason = f"叙事评分({narrative_score})或量化评分({quant_score})不满足入场条件，" \
                 f"建议观望等待更好的入场机会。"
    
    # 8. 创建交易计划
    plan = TradePlan(
        action=action,
        symbol=stock_code,
        stock_name=stock_name,
        narrative_tier=tier,
        narrative_score=narrative_score,
        quant_score=quant_score,
        proposed_size=position_size,
        position_pct=position_pct,
        entry_price=entry_price,
        stop_loss_price=stop_loss_price,
        stop_loss_pct=stop_loss_pct,
        target_price=target_price,
        risk_reward_ratio=risk_reward_ratio,
        reason=reason,
        signals=signals,
    )
    
    return plan


def _describe_quant_signals(signals: List[str]) -> str:
    """描述量化信号"""
    if not signals:
        return "信号一般"
    
    positive_keywords = ['站上', '突破', '放量', '强势', '领涨', '点火']
    positive_count = sum(1 for s in signals for k in positive_keywords if k in s)
    
    if positive_count >= 3:
        return "多重利好共振"
    elif positive_count >= 2:
        return "技术面配合良好"
    elif positive_count >= 1:
        return "有一定技术支撑"
    else:
        return "技术面中性"


# ==================== 批量生成交易计划 ====================

def generate_daily_trade_plans(
    candidates: List[Dict],
    total_capital: float = DEFAULT_CAPITAL,
) -> List[TradePlan]:
    """
    批量生成每日交易计划
    
    Args:
        candidates: 候选股票列表 [{'code': str, 'name': str, 'price': float, 
                                   'narrative': dict, 'quant': dict}, ...]
        total_capital: 总资金
    
    Returns:
        交易计划列表
    """
    plans = []
    
    for candidate in candidates:
        plan = generate_trade_plan(
            stock_code=candidate.get('code', ''),
            stock_name=candidate.get('name', ''),
            entry_price=candidate.get('price', 0),
            narrative_info=candidate.get('narrative', {}),
            quant_info=candidate.get('quant', {}),
            total_capital=total_capital,
        )
        plans.append(plan)
    
    # 按仓位大小排序
    plans = sorted(plans, key=lambda x: x.position_pct, reverse=True)
    
    return plans


def print_daily_report(plans: List[TradePlan], total_capital: float = DEFAULT_CAPITAL):
    """打印每日交易报告"""
    print(f"\n{'='*70}")
    print(f"📊 Narrative Hunter 每日交易计划")
    print(f"{'='*70}")
    print(f"📅 日期: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"💰 总资金: ¥{total_capital:,.0f}")
    print(f"{'='*70}\n")
    
    buy_plans = [p for p in plans if p.action == "BUY"]
    wait_plans = [p for p in plans if p.action == "WAIT"]
    
    # 买入计划
    if buy_plans:
        print(f"🟢 买入计划 ({len(buy_plans)} 只):\n")
        
        total_position = sum(p.proposed_size for p in buy_plans)
        
        for i, plan in enumerate(buy_plans, 1):
            print(f"  {i}. {plan.symbol} {plan.stock_name}")
            print(f"     叙事等级: {plan.narrative_tier} (叙事{plan.narrative_score}, 量化{plan.quant_score})")
            print(f"     建议仓位: ¥{plan.proposed_size:,.0f} ({plan.position_pct:.0%})")
            print(f"     入场价格: ¥{plan.entry_price:.2f}")
            print(f"     止损价格: ¥{plan.stop_loss_price:.2f} ({plan.stop_loss_pct:+.1f}%)")
            print(f"     目标价格: ¥{plan.target_price:.2f} (盈亏比 {plan.risk_reward_ratio:.1f}:1)")
            print(f"     交易理由: {plan.reason[:60]}...")
            print()
        
        print(f"  📈 计划总仓位: ¥{total_position:,.0f} ({total_position/total_capital:.0%})")
        print()
    else:
        print("🟢 买入计划: 无\n")
    
    # 观望计划
    if wait_plans:
        print(f"🟡 观望列表 ({len(wait_plans)} 只):\n")
        for plan in wait_plans[:5]:  # 只显示前5只
            print(f"  - {plan.symbol} {plan.stock_name}: {plan.reason[:40]}...")
        print()
    
    print(f"{'='*70}")
    print("⚠️ 风险提示: 以上仅为系统建议，不构成投资建议，请自行判断。")
    print(f"{'='*70}\n")


def export_trade_plans_to_markdown(plans: List[TradePlan], filepath: str = "trade_plan.md"):
    """导出交易计划到 Markdown 文件"""
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(f"# Narrative Hunter 每日交易计划\n\n")
        f.write(f"**日期**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        f.write("---\n\n")
        
        for plan in plans:
            f.write(plan.to_markdown())
            f.write("\n---\n\n")
        
        f.write("\n> ⚠️ 风险提示: 以上仅为系统建议，不构成投资建议，请自行判断。\n")
    
    print(f"✅ 交易计划已导出至: {filepath}")


# ==================== 测试代码 ====================

if __name__ == "__main__":
    print("🚀 Module D: 交易执行模块测试")
    print("="*50)
    
    # 测试数据
    test_candidates = [
        {
            'code': '688568',
            'name': '中科星图',
            'price': 45.50,
            'narrative': {
                'score': 85,
                'name': '商业航天崛起',
                'stage': '爆发期',
            },
            'quant': {
                'score': 75,
                'ma20': 43.20,
                'signals': ['站上20日均线', '量比放大', '板块领涨'],
            },
        },
        {
            'code': '300101',
            'name': '振芯科技',
            'price': 28.30,
            'narrative': {
                'score': 75,
                'name': '商业航天崛起',
                'stage': '爆发期',
            },
            'quant': {
                'score': 60,
                'ma20': 26.80,
                'signals': ['站上20日均线', '换手率上升'],
            },
        },
        {
            'code': '002025',
            'name': '航天电器',
            'price': 35.20,
            'narrative': {
                'score': 50,
                'name': '商业航天崛起',
                'stage': '潜伏期',
            },
            'quant': {
                'score': 35,
                'ma20': 36.50,
                'signals': ['跌破20日均线'],
            },
        },
    ]
    
    # 生成交易计划
    plans = generate_daily_trade_plans(test_candidates, total_capital=1_000_000)
    
    # 打印报告
    print_daily_report(plans, total_capital=1_000_000)
    
    # 导出到 Markdown
    export_trade_plans_to_markdown(plans, "trade_plan_test.md")
    
    # 打印 JSON 格式（用于 API 输出）
    print("\n📄 JSON 格式输出:")
    print(json.dumps([p.to_dict() for p in plans], indent=2, ensure_ascii=False))
