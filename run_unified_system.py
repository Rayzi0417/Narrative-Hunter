# -*- coding: utf-8 -*-
"""
叙事经济学 A股交易系统 - 统一入口
================================

整合:
- Kimi 白皮书: NIS/EDI/NDW 信号系统 + 仓位矩阵 + A股特色指标
- Gemini 研究: SIRS-V 模型 + β/γ/R0 + 韧性度量 + 第二波判断

买入策略: Kimi 方案（启动期/发酵期 + SignalScore矩阵）
第二波判断: 双意见模式（Gemini积极 vs Kimi保守）
可视化: 完整交易决策流程 + 旁注说明

使用方法:
    python run_unified_system.py              # 完整运行
    python run_unified_system.py --demo       # 演示模式（使用模拟数据）
    python run_unified_system.py --no-open    # 不打开浏览器
"""

import sys
import os

# 设置 UTF-8 输出
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse
import webbrowser
from datetime import datetime

# 导入自定义模块
from src.unified_indicators import (
    NarrativeMetrics, DiffusionMetrics, AShareSpecificMetrics,
    UnifiedSignal, MarketCycle, SignalLevel,
    CYCLE_FACTORS, RISK_THRESHOLDS
)
from src.signal_calculator import SignalCalculator
from src.ashare_data_fetcher import AShareDataFetcher
from src.visualize_unified import generate_html_report, save_report


def run_demo_mode():
    """
    演示模式 - 使用模拟数据
    """
    print("=" * 60)
    print("叙事经济学 A股交易系统 - 演示模式")
    print("=" * 60)
    print()
    
    calc = SignalCalculator()
    
    # 模拟叙事数据
    narratives = [
        {
            'name': '商业航天',
            'narrative': NarrativeMetrics(nv=180, np=7, nei=0.45, npd=15, nri=55),
            'diffusion': DiffusionMetrics(speed=0.65, scope=0.55, depth=0.45, retail_ratio=0.35),
            'stocks': ['中国卫星', '航天电子', '航天科技', '星网锐捷']
        },
        {
            'name': 'AI算力',
            'narrative': NarrativeMetrics(nv=150, np=5, nei=0.35, npd=10, nri=45),
            'diffusion': DiffusionMetrics(speed=0.58, scope=0.50, depth=0.40, retail_ratio=0.30),
            'stocks': ['寒武纪', '海光信息', '中科曙光', '浪潮信息']
        },
        {
            'name': '低空经济',
            'narrative': NarrativeMetrics(nv=120, np=4, nei=0.28, npd=8, nri=35),
            'diffusion': DiffusionMetrics(speed=0.50, scope=0.42, depth=0.35, retail_ratio=0.25),
            'stocks': ['万丰奥威', '中信海直', '海特高新']
        },
        {
            'name': '固态电池',
            'narrative': NarrativeMetrics(nv=200, np=3, nei=0.55, npd=25, nri=60),
            'diffusion': DiffusionMetrics(speed=0.70, scope=0.48, depth=0.38, retail_ratio=0.40),
            'stocks': ['宁德时代', '比亚迪', '亿纬锂能']
        }
    ]
    
    # 模拟市场数据
    ashare = AShareSpecificMetrics(
        ban_rate=0.28,
        lhasa_ratio=0.22,
        max_consecutive_limit=5,
        limit_up_count=72,
        yesterday_limit_return=3.8,
        margin_balance_change=0.03
    )
    
    price_data = {
        'price_change': 6,
        'price_momentum': 4,
        'turnover_rate': 7,
        'winner_ratio': 0.45,
        'prev_nv': 100
    }
    
    # 计算信号
    print("正在计算各叙事信号...")
    print()
    
    signals = []
    for n in narratives:
        signal = calc.calculate_unified_signal(
            n['narrative'],
            n['diffusion'],
            ashare,
            price_data
        )
        
        signals.append({
            'name': n['name'],
            'nis': signal.nis,
            'edi': signal.edi,
            'ndw': signal.ndw,
            'signal_score': signal.signal_score,
            'signal_level': signal.signal_level.value,
            'position_pct': signal.position_pct,
            'action': signal.action,
            'stocks': n['stocks'],
            'R0': signal.sirs_v.R0,
            'sirs_status': signal.sirs_v.status.value
        })
        
        print(f"【{n['name']}】")
        print(f"  NIS: {signal.nis:.3f} | EDI: {signal.edi:.3f} | NDW: {signal.ndw:.3f}")
        print(f"  SignalScore: {signal.signal_score:.3f} ({signal.signal_level.value})")
        print(f"  R0 (Gemini): {signal.sirs_v.R0:.2f} ({signal.sirs_v.status.value})")
        print(f"  建议仓位: {signal.position_pct*100:.0f}%")
        print(f"  交易建议: {signal.action}")
        print()
    
    # 市场数据
    cycle, cycle_details = calc.determine_market_cycle(ashare)
    
    market_metrics = {
        'cycle': cycle.value,
        'limit_up_count': ashare.limit_up_count,
        'max_consecutive_limit': ashare.max_consecutive_limit,
        'ban_rate': ashare.ban_rate,
        'lhasa_ratio': ashare.lhasa_ratio,
        'yesterday_return': ashare.yesterday_limit_return
    }
    
    print("=" * 60)
    print(f"市场状态: {cycle.value}")
    print(f"  涨停家数: {ashare.limit_up_count}")
    print(f"  连板高度: {ashare.max_consecutive_limit}板")
    print(f"  炸板率: {ashare.ban_rate*100:.1f}%")
    print(f"  拉萨系占比: {ashare.lhasa_ratio*100:.1f}%")
    print("=" * 60)
    
    return signals, market_metrics


def run_full_mode():
    """
    完整模式 - 实时获取数据
    """
    print("=" * 60)
    print("叙事经济学 A股交易系统 - 完整模式")
    print("=" * 60)
    print()
    
    # 获取 A 股特色数据
    print("正在获取 A 股特色数据...")
    fetcher = AShareDataFetcher()
    metrics = fetcher.get_all_ashare_metrics()
    
    print()
    print("数据获取状态:")
    for key, status in metrics['data_status'].items():
        print(f"  {key}: {status}")
    print()
    
    # 构建 AShareSpecificMetrics
    ashare = AShareSpecificMetrics(
        ban_rate=metrics['ban_rate'],
        lhasa_ratio=metrics['lhasa_ratio'],
        max_consecutive_limit=metrics['max_consecutive_limit'],
        limit_up_count=metrics['limit_up_count'],
        yesterday_limit_return=metrics['yesterday_limit_return']
    )
    
    calc = SignalCalculator()
    cycle, cycle_details = calc.determine_market_cycle(ashare)
    
    market_metrics = {
        'cycle': cycle.value,
        'limit_up_count': ashare.limit_up_count,
        'max_consecutive_limit': ashare.max_consecutive_limit,
        'ban_rate': ashare.ban_rate,
        'lhasa_ratio': ashare.lhasa_ratio,
        'yesterday_return': ashare.yesterday_limit_return
    }
    
    print(f"当前市场周期: {cycle.value}")
    print(f"  {cycle_details.get('reason', '')}")
    
    # TODO: 接入叙事发现模块获取实时叙事
    # 目前使用演示数据
    print()
    print("[注意] 叙事发现模块尚未接入，使用演示数据...")
    
    signals, _ = run_demo_mode()
    
    return signals, market_metrics


def main():
    parser = argparse.ArgumentParser(description='叙事经济学 A股交易系统')
    parser.add_argument('--demo', action='store_true', help='使用演示模式（模拟数据）')
    parser.add_argument('--no-open', action='store_true', help='不自动打开浏览器')
    args = parser.parse_args()
    
    print()
    print("=" * 60)
    print("       叙事经济学 A股交易系统 v2.0")
    print("       Gemini SIRS-V + Kimi NIS/EDI/NDW 整合版")
    print("=" * 60)
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # 运行系统
    if args.demo:
        signals, market_metrics = run_demo_mode()
    else:
        signals, market_metrics = run_full_mode()
    
    # 生成可视化报告
    print()
    print("正在生成可视化报告...")
    html = generate_html_report(signals, market_metrics)
    filepath = save_report(html, f"narrative_dashboard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    
    # 打开浏览器
    if not args.no_open:
        print("正在打开浏览器...")
        webbrowser.open('file://' + os.path.abspath(filepath))
    
    print()
    print("=" * 60)
    print("系统运行完成！")
    print(f"报告路径: {filepath}")
    print("=" * 60)


if __name__ == "__main__":
    main()
