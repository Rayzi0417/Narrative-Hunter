"""
Narrative Hunter v3.0: LLM Chain-of-Thought 叙事交易系统

核心改进：
1. 使用 LLM 直接从新闻中发现叙事（不依赖预定义关键词）
2. 完整产业链拆解：上游 → 中游 → 下游
3. 政策乘数加权（新质生产力政策因子）
4. SIRS-V 阶段判断

Pipeline: 数据采集 → LLM叙事发现 → 技术验证 → 交易计划

Author: Narrative Hunter System
Version: 3.0
"""

import sys
import io
import os
from datetime import datetime
from typing import List, Dict, Tuple

# ==================== 网络代理配置 ====================
os.environ['NO_PROXY'] = '*'
os.environ['no_proxy'] = '*'
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(key, None)

# UTF-8 输出
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            return
        except:
            pass
    if sys.stdout and not getattr(sys.stdout, 'closed', True) and hasattr(sys.stdout, 'buffer'):
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
        except:
            pass

_safe_utf8_stdout()

# 导入模块
from data_loader import merge_all_sources, get_original_contents
from narrative_discovery_v3 import discover_narratives_v3, DiscoveredNarrative
from module_c_quant import validate_stock, ValidationResult
from module_d_trader import generate_trade_plan, TradePlan, export_trade_plans_to_markdown

import torch

# ==================== 配置 ====================

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
TOTAL_CAPITAL = 1_000_000  # 总资金 100万


# ==================== Pipeline v3.0 主函数 ====================

def run_pipeline_v3(
    enable_quant: bool = True,
    max_narratives: int = 5,
    max_stocks_per_narrative: int = 3,
) -> Tuple[List[DiscoveredNarrative], List[TradePlan]]:
    """
    运行 v3.0 叙事发现流水线
    
    与 v1/v2 的核心区别：
    - 不使用关键词匹配，而是 LLM 直接分析新闻
    - 产业链拆解更精准
    - 政策乘数加权
    
    Args:
        enable_quant: 是否启用量化验证
        max_narratives: 最大叙事数量
        max_stocks_per_narrative: 每个叙事最大股票数量
    
    Returns:
        (发现的叙事列表, 交易计划列表)
    """
    
    print("\n" + "="*70)
    print("🚀 Narrative Hunter v3.0: LLM Chain-of-Thought 叙事交易系统")
    print("="*70)
    print(f"📅 运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"💻 计算设备: {DEVICE.upper()}")
    print(f"💰 模拟资金: ¥{TOTAL_CAPITAL:,}")
    print("="*70)
    
    all_trade_plans = []
    
    # ========== Stage 1: 数据采集 ==========
    print("\n" + "="*50)
    print("📡 Stage 1: 数据采集")
    print("="*50)
    
    df, docs = merge_all_sources()
    
    if not docs:
        print("❌ 数据采集失败，尝试使用测试数据")
        news_list = _get_test_news()
    else:
        news_list = get_original_contents(docs)
        print(f"   ✓ 获取 {len(news_list)} 条新闻")
    
    # ========== Stage 2: LLM 叙事发现 (v3.0 核心) ==========
    print("\n" + "="*50)
    print("🔍 Stage 2: LLM Chain-of-Thought 叙事发现")
    print("="*50)
    
    narratives = discover_narratives_v3(
        news_list=news_list,
        fetch_news=False,  # 已经获取过了
        max_narratives=max_narratives
    )
    
    if not narratives:
        print("❌ 叙事发现失败")
        return [], []
    
    print(f"\n   ✓ 发现 {len(narratives)} 个叙事")
    
    # ========== Stage 3: 技术验证 + 交易计划 ==========
    print("\n" + "="*50)
    print("📊 Stage 3: 技术验证 + 交易计划生成")
    print("="*50)
    
    for narr in narratives:
        print(f"\n{'─'*50}")
        print(f"🎯 叙事: {narr.name} [{narr.stage}]")
        print(f"   评分: {narr.score:.0f}/100 | 政策乘数: {narr.policy_multiplier:.1f}x")
        print(f"   核心技术: {narr.core_technology}")
        print(f"   产业链: {' → '.join(narr.supply_chain)}")
        
        # 对候选股票进行技术验证
        if enable_quant and narr.candidate_stocks:
            print(f"\n   🔬 技术验证...")
            
            for stock in narr.candidate_stocks[:max_stocks_per_narrative]:
                stock_code = stock.get('code', '')
                stock_name = stock.get('name', '')
                
                if not stock_code or not stock_name:
                    continue
                
                # 量化验证
                try:
                    validation = validate_stock(stock_code, stock_name)
                    quant_score = validation.score if validation else 0
                    
                    print(f"      {stock_code} {stock_name}: 量化分 {quant_score}")
                    
                    # 生成交易计划
                    if quant_score >= 60 and narr.score >= 50:
                        price = stock.get('price', 0)
                        if price > 0:
                            # 调整叙事评分加上政策乘数
                            adjusted_score = min(narr.score * narr.policy_multiplier, 100)
                            
                            trade_plan = generate_trade_plan(
                                stock_code=stock_code,
                                entry_price=price,
                                narrative_info={
                                    'name': narr.name,
                                    'score': adjusted_score,
                                    'stage': narr.stage,
                                    'core_tech': narr.core_technology,
                                    'reason': stock.get('reason', '')
                                },
                                quant_info={
                                    'score': quant_score,
                                    'ma20': validation.ma20_price if validation else 0
                                },
                                total_capital=TOTAL_CAPITAL
                            )
                            
                            if trade_plan.action == "BUY":
                                print(f"      ✅ {stock_name}: {trade_plan.tier} 建议买入")
                                all_trade_plans.append(trade_plan)
                
                except Exception as e:
                    print(f"      ⚠️ 验证失败 {stock_name}: {e}")
    
    # ========== Stage 4: 输出报告 ==========
    print("\n" + "="*50)
    print("📋 Stage 4: 交易报告")
    print("="*50)
    
    if all_trade_plans:
        print(f"\n💼 共生成 {len(all_trade_plans)} 个交易计划:")
        for i, plan in enumerate(all_trade_plans, 1):
            print(f"\n   {i}. {plan.stock_code} [{plan.tier}]")
            print(f"      仓位: ¥{plan.position_size:,.0f} ({plan.position_size/TOTAL_CAPITAL*100:.0f}%)")
            print(f"      入场: ¥{plan.entry_price:.2f} | 止损: ¥{plan.stop_loss:.2f}")
            print(f"      原因: {plan.reason[:50]}...")
        
        # 导出 Markdown
        filename = export_trade_plans_to_markdown(all_trade_plans)
        print(f"\n   📄 已导出: {filename}")
    else:
        print("\n   ⚠️ 无符合条件的交易信号")
        print("   可能原因：")
        print("   1. 潜伏期叙事股票技术形态不佳")
        print("   2. 量化分未达到阈值(60分)")
    
    # ========== 最终总结 ==========
    print("\n" + "="*70)
    print("📊 v3.0 运行总结")
    print("="*70)
    print(f"   发现叙事: {len(narratives)} 个")
    print(f"   交易计划: {len(all_trade_plans)} 个")
    
    # 按阶段分类
    stages = {}
    for narr in narratives:
        stage = narr.stage
        if stage not in stages:
            stages[stage] = []
        stages[stage].append(narr.name)
    
    print("\n   叙事阶段分布:")
    for stage, names in stages.items():
        icon = {'潜伏期': '🌱', '爆发期': '🔥', '早期扩散': '📈'}.get(stage, '❓')
        print(f"      {icon} {stage}: {', '.join(names)}")
    
    if any(narr.stage == '潜伏期' for narr in narratives):
        print("\n   💡 重点关注潜伏期叙事（高盈亏比）")
    
    return narratives, all_trade_plans


def _get_test_news() -> List[str]:
    """测试用新闻数据"""
    return [
        "OpenAI发布Sora视频生成模型，支持60秒高质量视频生成",
        "工信部发布低空经济发展指导意见，eVTOL产业迎来政策风口",
        "英伟达发布新一代AI芯片，算力提升10倍",
        "商业航天再迎突破，星链竞品计划2026年发射首批卫星",
        "人形机器人灵巧手技术取得重大突破，空心杯电机需求爆发",
        "国产固态电池量产在即，续航突破1000公里",
        "DeepSeek发布新版大模型，推理能力超越GPT-4",
        "低空空域管理改革加速，多地开展eVTOL试点",
        "具身智能成为AI下一个风口，机器人整机厂商受益",
        "光伏行业产能过剩，价格战持续加剧",
    ]


# ==================== 入口 ====================

if __name__ == "__main__":
    narratives, trade_plans = run_pipeline_v3()
    
    print("\n\n" + "="*70)
    print("✅ Pipeline v3.0 完成")
    print("="*70)
