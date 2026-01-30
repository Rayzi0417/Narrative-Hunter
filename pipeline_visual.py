# -*- coding: utf-8 -*-
"""
Narrative Hunter Pipeline v4.0 - 带可视化报告
"""

# 先设置环境变量
import os
os.environ['NO_PROXY'] = '*'
os.environ['PYTHONIOENCODING'] = 'utf-8'
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    os.environ.pop(key, None)

import sys
import io

# 安全设置 UTF-8 (在导入其他模块前)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
elif hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from datetime import datetime
from typing import List, Dict
import warnings
warnings.filterwarnings('ignore')


def run_quick_demo():
    """快速演示模式（使用模拟数据）"""
    from visualize_sirs_v import generate_sirs_v_html, open_report
    
    print("=" * 70)
    print("🚀 Narrative Hunter 快速演示")
    print("=" * 70)
    
    # 模拟数据
    demo_narratives = [
        {
            'name': 'DeepSeek-R1 开源革命',
            'stage': '早期扩散',
            'position': 0.35,
            'beta': 0.65,
            'gamma': 0.18,
            'R0': 3.61,
            'action': '✅ 买入',
            'description': 'DeepSeek发布R1开源大模型，成本降低10倍 | β=0.65 > γ=0.18, R0=3.6 | 算力需求暴增！',
            'score': 88,
            'stocks': [
                {'name': '寒武纪', 'change_pct': 7.2},
                {'name': '海光信息', 'change_pct': 5.8},
                {'name': '中科曙光', 'change_pct': 4.1},
                {'name': '景嘉微', 'change_pct': 3.5},
                {'name': '龙芯中科', 'change_pct': 2.8},
            ],
            'news_heat': 0.85,
            'social_heat': 0.72,
        },
        {
            'name': '商业航天千帆星座',
            'stage': '爆发期',
            'position': 0.62,
            'beta': 0.58,
            'gamma': 0.35,
            'R0': 1.66,
            'action': '⚠️ 持有/减仓',
            'description': '千帆星座第三批18颗卫星发射成功 | 热度接近峰值，γ正在追赶β',
            'score': 78,
            'stocks': [
                {'name': '中国卫星', 'change_pct': 9.5},
                {'name': '航天电子', 'change_pct': 7.2},
                {'name': '中科星图', 'change_pct': 6.8},
            ],
            'news_heat': 0.90,
            'social_heat': 0.85,
        },
        {
            'name': '人形机器人产业爆发',
            'stage': '潜伏期',
            'position': 0.18,
            'beta': 0.28,
            'gamma': 0.12,
            'R0': 2.33,
            'action': '🟡 观察',
            'description': '特斯拉Optimus量产进度超预期 | 叙事萌芽中，等待CES催化剂',
            'score': 65,
            'stocks': [
                {'name': '绿的谐波', 'change_pct': 2.1},
                {'name': '汇川技术', 'change_pct': 1.5},
                {'name': '鼎智科技', 'change_pct': 1.2},
            ],
            'news_heat': 0.35,
            'social_heat': 0.28,
        },
        {
            'name': '白酒复苏预期',
            'stage': '休眠期',
            'position': 0.88,
            'beta': 0.15,
            'gamma': 0.20,
            'R0': 0.75,
            'action': '🔵 等待二波',
            'description': '春节消费数据不及预期 | 缩量横盘，筹码锁定中，关注年报催化',
            'score': 45,
            'stocks': [
                {'name': '贵州茅台', 'change_pct': -0.8},
                {'name': '五粮液', 'change_pct': 0.2},
            ],
            'news_heat': 0.22,
            'social_heat': 0.45,
        },
        {
            'name': '光伏产能出清',
            'stage': '爆发顶部',
            'position': 0.78,
            'beta': 0.25,
            'gamma': 0.45,
            'R0': 0.56,
            'action': '🔴 卖出',
            'description': '硅料价格反弹但需求疲软 | γ > β，资金开始离场',
            'score': 35,
            'stocks': [
                {'name': '隆基绿能', 'change_pct': -2.5},
                {'name': '通威股份', 'change_pct': -1.8},
            ],
            'news_heat': 0.40,
            'social_heat': 0.55,
        },
    ]
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_file = f"sirs_v_demo_{timestamp}.html"
    report_path = generate_sirs_v_html(demo_narratives, report_file)
    
    print(f"\n✅ 演示报告已生成: {report_path}")
    print("\n正在打开可视化报告...")
    open_report(report_path)
    
    return demo_narratives


def run_full_pipeline(auto_open_report: bool = True) -> List[Dict]:
    """
    运行完整的叙事发现 + SIRS-V 分析流程
    """
    from narrative_discovery_v3 import discover_narratives_v3
    from sirs_v_engine import calculate_sirs_v_metrics
    from visualize_sirs_v import generate_sirs_v_html, open_report
    
    print("=" * 70)
    print("🚀 Narrative Hunter Pipeline v4.0 - 完整流程")
    print("=" * 70)
    print(f"⏰ 运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # ===== Stage 1: 叙事发现 =====
    print("=" * 70)
    print("📰 Stage 1: 叙事发现 (LLM Chain-of-Thought)")
    print("=" * 70)
    
    discovered = discover_narratives_v3(fetch_news=True, max_narratives=5)
    
    if not discovered:
        print("❌ 未发现有效叙事，流程终止")
        return []
    
    print(f"\n✅ 发现 {len(discovered)} 个叙事")
    
    # ===== Stage 2: 增强版 SIRS-V 计算 =====
    print("\n" + "=" * 70)
    print("🧬 Stage 2: SIRS-V 增强计算 (β: 雪球+东财 | γ: 龙虎榜)")
    print("=" * 70)
    
    enhanced_narratives = []
    
    for i, narr in enumerate(discovered, 1):
        print(f"\n[{i}/{len(discovered)}] 分析叙事: {narr.name}")
        
        # 准备候选股票数据
        candidate_stocks = []
        for stock in narr.candidate_stocks:
            if isinstance(stock, dict):
                candidate_stocks.append({
                    'code': stock.get('code', ''),
                    'name': stock.get('name', ''),
                    'change_pct': stock.get('change_pct', 0),
                    'price': stock.get('price', 0)
                })
            elif isinstance(stock, str):
                candidate_stocks.append({'name': stock, 'code': '', 'change_pct': 0})
        
        # 计算增强版 SIRS-V 指标
        metrics = calculate_sirs_v_metrics(
            narrative_name=narr.name,
            news_count=len(narr.related_news),
            candidate_stocks=candidate_stocks,
            verbose=True
        )
        
        # 根据阶段确定钟形曲线位置
        position_map = {
            '潜伏期': 0.15,
            '早期扩散': 0.35,
            '爆发期': 0.60,
            '爆发顶部': 0.80,
            '休眠期': 0.90,
            '衰退期': 0.95
        }
        
        # 构建增强叙事数据
        enhanced = {
            'name': narr.name,
            'stage': metrics.stage,
            'position': position_map.get(metrics.stage, 0.5),
            'beta': metrics.beta,
            'gamma': metrics.gamma,
            'R0': metrics.R0,
            'action': metrics.action,
            'description': metrics.description,
            'score': narr.score,
            'stocks': candidate_stocks[:5],
            'news_heat': metrics.news_heat,
            'social_heat': metrics.social_heat,
        }
        
        enhanced_narratives.append(enhanced)
    
    # 按评分排序
    enhanced_narratives.sort(key=lambda x: x['score'], reverse=True)
    
    # ===== Stage 3: 生成可视化报告 =====
    print("\n" + "=" * 70)
    print("📊 Stage 3: 生成可视化报告")
    print("=" * 70)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_file = f"sirs_v_report_{timestamp}.html"
    report_path = generate_sirs_v_html(enhanced_narratives, report_file)
    
    # ===== Stage 4: 输出总结 =====
    print("\n" + "=" * 70)
    print("📋 Stage 4: 分析总结")
    print("=" * 70)
    
    buy_signals = [n for n in enhanced_narratives if '买入' in n['action']]
    
    print(f"\n💰 买入信号 ({len(buy_signals)} 个):")
    for n in buy_signals:
        print(f"   ★ {n['name']} | R0={n['R0']:.2f}")
        print(f"     候选: {[s.get('name', s) for s in n['stocks'][:3]]}")
    
    print("=" * 70)
    print(f"📄 可视化报告: {report_path}")
    print("=" * 70)
    
    if auto_open_report:
        print("\n正在打开可视化报告...")
        open_report(report_path)
    
    return enhanced_narratives


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Narrative Hunter Pipeline')
    parser.add_argument('--demo', action='store_true', help='运行快速演示模式')
    parser.add_argument('--no-open', action='store_true', help='不自动打开报告')
    
    args = parser.parse_args()
    
    if args.demo:
        run_quick_demo()
    else:
        run_full_pipeline(auto_open_report=not args.no_open)
