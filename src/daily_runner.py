# -*- coding: utf-8 -*-
"""
每日自动运行入口
================
统一调度所有模块，按交易日时间段运行不同分析任务。

运行模式:
  python daily_runner.py               # 自动判断时段
  python daily_runner.py --mode pre     # 仅盘前
  python daily_runner.py --mode market  # 仅盘中
  python daily_runner.py --mode post    # 仅盘后
  python daily_runner.py --mode all     # 完整流程
  python daily_runner.py --mode portfolio  # 仅更新持仓

调度方式 (Windows Task Scheduler):
  盘前 08:30:  python daily_runner.py --mode pre
  盘中 10:00:  python daily_runner.py --mode market
  盘后 15:30:  python daily_runner.py --mode post

模块清单:
  [盘前] SocialDataFetcher     - 社交媒体扫描 (Telegram+Twitter+RSS)
  [盘前] GlobalBriefing        - 全球映射简报
  [盘前] IgnitionMonitor       - 叙事引爆点监控 (含社交媒体)
  [盘前] AHStockMapper         - AH股溢价分析
  [盘中] RealtimeAnalyzer      - 实时市场分析 (涨停/叙事/龙头)
  [盘中] LeaderDetector        - 龙头识别
  [盘后] PortfolioTracker      - 持仓更新+风控
  [盘后] SecondWaveScanner     - 龙回头扫描
  [任何] 每日快照 + JSON报告输出
"""

import sys
import os
import argparse
import json
import traceback
from datetime import datetime
from typing import Dict, List, Optional

# 路径设置
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

# UTF-8输出
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

# 网络配置
try:
    import network_config
except:
    pass

import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s [%(name)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger('DailyRunner')


# ==================== 时段判断 ====================

def get_current_phase() -> str:
    """
    根据当前时间判断交易时段
    
    Returns:
        'pre'    - 盘前 (00:00-09:25)
        'market' - 盘中 (09:25-15:05)
        'post'   - 盘后 (15:05-23:59)
    """
    now = datetime.now()
    hour, minute = now.hour, now.minute
    time_val = hour * 100 + minute
    
    if time_val < 925:
        return 'pre'
    elif time_val < 1505:
        return 'market'
    else:
        return 'post'


def is_trading_day() -> bool:
    """简单判断是否交易日 (周一到周五)"""
    return datetime.now().weekday() < 5


# ==================== 各阶段运行器 ====================

def run_premarket(use_llm: bool = True) -> Dict:
    """
    盘前分析 (建议 08:00-09:15 运行)
    
    1. 社交媒体扫描 (Telegram + Twitter + RSS)
    2. 全球映射简报 (美股/港股/大宗商品)
    3. 叙事引爆点监控 (新闻扫描 + 社交媒体)
    4. AH股溢价分析
    """
    results = {'phase': 'pre', 'timestamp': datetime.now().isoformat(), 'modules': {}}
    
    print("\n" + "=" * 70)
    print(f"  盘前分析  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # --- 0a. 多平台热点聚合 ---
    print("\n[0/5] 多平台热点聚合 (14平台)...")
    try:
        from hot_news_aggregator import HotNewsAggregator
        agg = HotNewsAggregator()
        hot_items = agg.fetch_all(use_cache=False)
        
        # 按来源统计
        source_stats_hot = {}
        for item in hot_items:
            source_stats_hot[item.source] = source_stats_hot.get(item.source, 0) + 1
        
        results['modules']['hot_news'] = {
            'status': 'ok',
            'total_items': len(hot_items),
            'source_stats': source_stats_hot,
            'top_items': [
                {'source': item.source, 'title': item.title[:60], 'hot': item.hot}
                for item in hot_items[:10]
            ]
        }
        print(f"  ✅ 热点聚合: {len(hot_items)} 条, 来源: {', '.join(source_stats_hot.keys())}")
    except Exception as e:
        logger.error(f"热点聚合失败: {e}")
        results['modules']['hot_news'] = {'status': 'error', 'error': str(e)}
    
    # --- 0b. 社交媒体扫描 ---
    print("\n[1/5] 社交媒体扫描...")
    try:
        from social_media_fetcher import SocialDataFetcher
        social = SocialDataFetcher()
        messages = social.fetch_all_messages(use_cache=False)
        source_stats = {
            'telegram': sum(1 for m in messages if m.source == 'telegram'),
            'twitter': sum(1 for m in messages if m.source == 'twitter'),
            'rss': sum(1 for m in messages if m.source == 'rss'),
        }
        results['modules']['social_media'] = {
            'status': 'ok',
            'total_messages': len(messages),
            'source_stats': source_stats,
            'top_items': [
                {'source': m.source, 'channel': m.channel, 'title': m.title[:60]}
                for m in messages[:5]
            ]
        }
        print(f"  ✅ 社交媒体: {len(messages)} 条 "
              f"(TG:{source_stats['telegram']}, X:{source_stats['twitter']}, RSS:{source_stats['rss']})")
    except Exception as e:
        logger.error(f"社交媒体扫描失败: {e}")
        results['modules']['social_media'] = {'status': 'error', 'error': str(e)}
    
    # --- 2. 全球映射简报 ---
    print("\n[2/5] 全球映射简报...")
    try:
        from global_briefing import GlobalBriefing
        gb = GlobalBriefing(use_llm=use_llm)
        briefing = gb.generate_briefing()
        results['modules']['global_briefing'] = {
            'status': 'ok',
            'summary': briefing.get('summary', ''),
            'us_highlights': len(briefing.get('us_stocks', [])),
            'commodity_highlights': len(briefing.get('commodities', [])),
        }
        print(f"  ✅ 全球简报完成: {results['modules']['global_briefing']['us_highlights']}条美股动态, "
              f"{results['modules']['global_briefing']['commodity_highlights']}条商品动态")
    except Exception as e:
        logger.error(f"全球简报失败: {e}")
        results['modules']['global_briefing'] = {'status': 'error', 'error': str(e)}
    
    # --- 3. 叙事引爆点监控 ---
    print("\n[3/5] 叙事引爆点监控...")
    try:
        from ignition_monitor import IgnitionMonitor
        im = IgnitionMonitor(use_llm=use_llm)
        ignition_signals = im.run_scan()
        results['modules']['ignition_monitor'] = {
            'status': 'ok',
            'signals_count': len(ignition_signals),
            'signals': [
                {'narrative': s.narrative, 'score': s.score,
                 'trigger': s.trigger_type, 'severity': s.severity}
                for s in ignition_signals[:5]
            ] if ignition_signals else []
        }
        if ignition_signals:
            print(f"  🔥 发现 {len(ignition_signals)} 个引爆点信号!")
            for s in ignition_signals[:3]:
                print(f"    {s.narrative}: 评分{s.score:.0f} [{s.trigger_type}] {s.severity}")
            # 推送引爆点预警
            try:
                from notifier import Notifier
                notifier = Notifier()
                if notifier.has_any_channel:
                    notifier.send_ignition_alerts(ignition_signals)
            except:
                pass
        else:
            print("  ✅ 无明显引爆点信号")
    except Exception as e:
        logger.error(f"引爆点监控失败: {e}")
        results['modules']['ignition_monitor'] = {'status': 'error', 'error': str(e)}
    
    # --- 4. AH股溢价分析 ---
    print("\n[4/5] AH股溢价分析...")
    try:
        from ah_stock_mapper import AHStockMapper
        ah = AHStockMapper()
        ah_results = ah.run_analysis()
        deep_discount = [r for r in ah_results.get('results', []) if r.get('ah_premium_pct', 0) > 50]
        results['modules']['ah_mapper'] = {
            'status': 'ok',
            'total_pairs': len(ah_results.get('results', [])),
            'deep_discount_count': len(deep_discount),
        }
        print(f"  ✅ AH分析完成: {results['modules']['ah_mapper']['total_pairs']}对, "
              f"{len(deep_discount)}只深度折价")
    except Exception as e:
        logger.error(f"AH分析失败: {e}")
        results['modules']['ah_mapper'] = {'status': 'error', 'error': str(e)}
    
    return results


def run_market_analysis(use_llm: bool = True) -> Dict:
    """
    盘中分析 (建议 09:30-14:30 运行)
    
    1. 叙事数据引擎 (NIS/EDI/NDW 核心指标)
    2. 实时市场分析 (涨停/叙事/龙头)
    3. 龙头识别
    """
    results = {'phase': 'market', 'timestamp': datetime.now().isoformat(), 'modules': {}}
    
    print("\n" + "=" * 70)
    print(f"  盘中分析  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # --- 0. 叙事数据引擎 ---
    print("\n[0/3] 叙事数据引擎 (NIS/EDI/NDW)...")
    try:
        from narrative_data_engine import NarrativeDataEngine
        engine = NarrativeDataEngine()
        engine_result = engine.run_full_analysis()
        
        active_narratives = {
            n: d for n, d in engine_result.get('narratives', {}).items()
            if d['signal']['signal_score'] > 0.05
        }
        
        results['modules']['narrative_engine'] = {
            'status': 'ok',
            'market_cycle': engine_result.get('market_cycle', {}),
            'active_count': len(active_narratives),
            'narratives': [
                {'name': n, 'nis': d['nis']['nis'], 'edi': d['edi']['edi'],
                 'ndw': d['ndw']['ndw'], 'signal': d['signal']['signal_score'],
                 'action': d['signal']['action']}
                for n, d in sorted(active_narratives.items(), 
                                  key=lambda x: x[1]['signal']['signal_score'], reverse=True)
            ][:10]
        }
        cycle = engine_result.get('market_cycle', {}).get('cycle', '?')
        print(f"  ✅ 叙事引擎: 周期={cycle}, 活跃叙事={len(active_narratives)}个")
    except Exception as e:
        logger.error(f"叙事引擎失败: {e}")
        results['modules']['narrative_engine'] = {'status': 'error', 'error': str(e)}
    
    # --- 1. 实时市场分析 ---
    print("\n[1/3] 实时市场分析...")
    try:
        from realtime_analyzer import RealtimeAnalyzer
        analyzer = RealtimeAnalyzer(use_llm=use_llm)
        analysis = analyzer.run_analysis()
        
        narratives_found = list(analysis.get('narratives', {}).keys())
        results['modules']['realtime_analysis'] = {
            'status': 'ok',
            'narratives': narratives_found[:10],
            'market_overview': analysis.get('market_overview', {}),
        }
        print(f"  ✅ 发现 {len(narratives_found)} 个活跃叙事")
        for n in narratives_found[:5]:
            info = analysis['narratives'][n]
            stage = info.get('indicators', {}).get('stage', '?')
            print(f"    {n}: 阶段={stage}")
    except Exception as e:
        logger.error(f"实时分析失败: {e}")
        traceback.print_exc()
        results['modules']['realtime_analysis'] = {'status': 'error', 'error': str(e)}
    
    # --- 2. 龙头识别 ---
    print("\n[2/3] 龙头识别...")
    try:
        from leader_detector import LeaderDetector
        ld = LeaderDetector()
        
        # 用已发现的叙事来识别龙头
        narratives_dict = {}
        if 'realtime_analysis' in results['modules'] and results['modules']['realtime_analysis']['status'] == 'ok':
            for n_name in results['modules']['realtime_analysis'].get('narratives', [])[:5]:
                narratives_dict[n_name] = []  # 简化，实际需要股票列表
        
        # 先获取今日涨停数据
        import akshare as ak
        limit_up_df = None
        try:
            limit_up_df = ak.stock_zt_pool_em(date=datetime.now().strftime('%Y%m%d'))
        except:
            pass
        
        all_leaders = ld.detect_leaders_for_all_narratives(narratives_dict, limit_up_df)
        leader_list = []
        for narr, leaders in all_leaders.items():
            for l in leaders[:2]:
                leader_list.append({'name': l.name, 'code': l.code, 
                                   'narrative': narr, 'score': l.total_score})
        
        results['modules']['leader_detector'] = {
            'status': 'ok',
            'leaders_count': len(leader_list),
            'top_leaders': leader_list[:5]
        }
        if leader_list:
            print(f"  ✅ 识别到 {len(leader_list)} 只龙头股")
            for l in leader_list[:3]:
                print(f"    {l['name']}: 龙头评分={l['score']:.0f} [{l['narrative']}]")
        else:
            print("  ℹ️ 未发现明确龙头")
    except Exception as e:
        logger.error(f"龙头识别失败: {e}")
        results['modules']['leader_detector'] = {'status': 'error', 'error': str(e)}
    
    return results


def run_postmarket(use_llm: bool = True, auto_execute: bool = False) -> Dict:
    """
    盘后分析 (建议 15:30 运行)
    
    1. 持仓更新 + 风控检查
    2. 龙回头/第二波扫描
    3. 保存每日快照 + 报告
    """
    results = {'phase': 'post', 'timestamp': datetime.now().isoformat(), 'modules': {}}
    
    print("\n" + "=" * 70)
    print(f"  盘后分析  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # --- 1. 持仓更新 + 风控 ---
    print("\n[1/2] 持仓更新 + 风控检查...")
    try:
        from portfolio_tracker import PortfolioTracker
        tracker = PortfolioTracker()
        update_result = tracker.daily_update(auto_execute_alerts=auto_execute)
        
        snapshot = update_result.get('snapshot', {})
        alerts = update_result.get('alerts', [])
        results['modules']['portfolio'] = {
            'status': 'ok',
            'total_value': snapshot.get('total_value', 0),
            'total_pnl_pct': snapshot.get('total_pnl_pct', 0),
            'position_count': snapshot.get('position_count', 0),
            'alerts_count': len(alerts),
            'alerts': alerts[:5]
        }
        print(f"  ✅ 持仓更新完成: 总资产={snapshot.get('total_value', 0):,.2f}, "
              f"盈亏={snapshot.get('total_pnl_pct', 0):+.2f}%")
        # 推送风控预警
        if alerts:
            try:
                from notifier import Notifier
                notifier = Notifier()
                if notifier.has_any_channel:
                    notifier.send_risk_alerts(alerts)
            except:
                pass
    except Exception as e:
        logger.error(f"持仓更新失败: {e}")
        traceback.print_exc()
        results['modules']['portfolio'] = {'status': 'error', 'error': str(e)}
    
    # --- 2. 龙回头/第二波扫描 ---
    print("\n[2/2] 龙回头/第二波扫描...")
    try:
        from second_wave_scanner import SecondWaveScanner
        scanner = SecondWaveScanner()
        candidates = scanner.run_scan(max_stocks=10)
        
        results['modules']['second_wave'] = {
            'status': 'ok',
            'candidates_count': len(candidates),
            'candidates': [
                {'code': c.code, 'name': c.name, 
                 'recommendation': c.final_recommendation,
                 'score': c.total_score}
                for c in candidates[:5]
            ] if candidates else []
        }
        if candidates:
            print(f"  ✅ 发现 {len(candidates)} 个龙回头候选")
            for c in candidates[:3]:
                print(f"    {c.name}({c.code}): {c.final_recommendation} "
                      f"评分={c.total_score:.0f}")
        else:
            print("  ℹ️ 暂无龙回头候选")
    except Exception as e:
        logger.error(f"龙回头扫描失败: {e}")
        results['modules']['second_wave'] = {'status': 'error', 'error': str(e)}
    
    return results


def run_portfolio_only() -> Dict:
    """仅执行持仓更新"""
    results = {'phase': 'portfolio', 'timestamp': datetime.now().isoformat(), 'modules': {}}
    
    print("\n" + "=" * 70)
    print(f"  持仓更新  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    try:
        from portfolio_tracker import PortfolioTracker
        tracker = PortfolioTracker()
        update_result = tracker.daily_update(auto_execute_alerts=False)
        tracker.print_trade_history(days=7)
        tracker.print_performance_history(days=30)
        results['modules']['portfolio'] = {'status': 'ok'}
    except Exception as e:
        logger.error(f"持仓更新失败: {e}")
        traceback.print_exc()
        results['modules']['portfolio'] = {'status': 'error', 'error': str(e)}
    
    return results


# ==================== 完整流程 ====================

def run_full_pipeline(use_llm: bool = True) -> Dict:
    """
    运行完整每日分析流程
    
    按顺序执行: 盘前 → 盘中 → 盘后
    """
    results = {
        'date': datetime.now().strftime('%Y-%m-%d'),
        'start_time': datetime.now().isoformat(),
        'phases': {}
    }
    
    print("\n" + "█" * 70)
    print(f"  叙事猎人 - 每日完整分析")
    print(f"  日期: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("█" * 70)
    
    # Phase 1: 盘前
    try:
        results['phases']['pre'] = run_premarket(use_llm=use_llm)
    except Exception as e:
        logger.error(f"盘前分析整体失败: {e}")
        results['phases']['pre'] = {'status': 'error', 'error': str(e)}
    
    # Phase 2: 盘中
    try:
        results['phases']['market'] = run_market_analysis(use_llm=use_llm)
    except Exception as e:
        logger.error(f"盘中分析整体失败: {e}")
        results['phases']['market'] = {'status': 'error', 'error': str(e)}
    
    # Phase 3: 盘后
    try:
        results['phases']['post'] = run_postmarket(use_llm=use_llm)
    except Exception as e:
        logger.error(f"盘后分析整体失败: {e}")
        results['phases']['post'] = {'status': 'error', 'error': str(e)}
    
    results['end_time'] = datetime.now().isoformat()
    
    # 保存报告
    _save_daily_report(results)
    _print_summary(results)
    
    # 推送报告
    try:
        from notifier import Notifier
        notifier = Notifier()
        if notifier.has_any_channel:
            notifier.send_daily_report(results)
            print("📢 日报已推送")
    except Exception as e:
        logger.warning(f"推送失败: {e}")
    
    return results


# ==================== 报告保存 ====================

def _save_daily_report(results: Dict):
    """保存每日报告到 JSON"""
    output_dir = os.path.join(SRC_DIR, 'output')
    os.makedirs(output_dir, exist_ok=True)
    
    date_str = datetime.now().strftime('%Y%m%d')
    filepath = os.path.join(output_dir, f'daily_report_{date_str}.json')
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"\n📄 报告已保存: {filepath}")


def _print_summary(results: Dict):
    """打印运行汇总"""
    print("\n" + "=" * 70)
    print("  运行汇总")
    print("=" * 70)
    
    for phase_name, phase_data in results.get('phases', {}).items():
        phase_label = {'pre': '盘前', 'market': '盘中', 'post': '盘后'}.get(phase_name, phase_name)
        
        if isinstance(phase_data, dict) and 'modules' in phase_data:
            modules = phase_data['modules']
            ok_count = sum(1 for m in modules.values() if isinstance(m, dict) and m.get('status') == 'ok')
            err_count = sum(1 for m in modules.values() if isinstance(m, dict) and m.get('status') == 'error')
            
            status_icon = "✅" if err_count == 0 else "⚠️"
            print(f"  {status_icon} {phase_label}: {ok_count}成功 / {err_count}失败")
            
            for mod_name, mod_data in modules.items():
                if isinstance(mod_data, dict):
                    mod_status = "✅" if mod_data.get('status') == 'ok' else "❌"
                    print(f"      {mod_status} {mod_name}")
        else:
            print(f"  ❌ {phase_label}: 整体失败")
    
    print("=" * 70)


# ==================== CLI 入口 ====================

def main():
    parser = argparse.ArgumentParser(description='叙事猎人 - 每日分析运行器')
    parser.add_argument('--mode', type=str, default='auto',
                       choices=['auto', 'pre', 'market', 'post', 'all', 'portfolio'],
                       help='运行模式: auto(自动判断)/pre(盘前)/market(盘中)/post(盘后)/all(完整)/portfolio(仅持仓)')
    parser.add_argument('--no-llm', action='store_true',
                       help='禁用LLM (加速运行)')
    parser.add_argument('--auto-execute', action='store_true',
                       help='自动执行风控操作 (默认仅提示)')
    
    args = parser.parse_args()
    use_llm = not args.no_llm
    
    if not use_llm:
        print("⚠️ LLM已禁用 (--no-llm)")
    
    if args.mode == 'auto':
        phase = get_current_phase()
        print(f"自动判断时段: {phase}")
        if phase == 'pre':
            run_premarket(use_llm=use_llm)
        elif phase == 'market':
            run_market_analysis(use_llm=use_llm)
        else:
            run_postmarket(use_llm=use_llm, auto_execute=args.auto_execute)
    elif args.mode == 'pre':
        run_premarket(use_llm=use_llm)
    elif args.mode == 'market':
        run_market_analysis(use_llm=use_llm)
    elif args.mode == 'post':
        run_postmarket(use_llm=use_llm, auto_execute=args.auto_execute)
    elif args.mode == 'all':
        run_full_pipeline(use_llm=use_llm)
    elif args.mode == 'portfolio':
        run_portfolio_only()


if __name__ == "__main__":
    main()
