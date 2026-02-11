# -*- coding: utf-8 -*-
"""
后台监听服务
============
每隔N分钟自动拉取信息，发现异常立即推送。

运行方式:
  python src/background_monitor.py                # 默认每10分钟
  python src/background_monitor.py --interval 5   # 每5分钟
  python src/background_monitor.py --once          # 只跑一次

盘中时段 (09:25-15:05) 自动加速到每5分钟。
非交易时段每30分钟检查一次社交媒体。
"""

import sys
import os
import time
import argparse
import logging
from datetime import datetime

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

try:
    import network_config
except:
    pass

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s [%(name)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger('BackgroundMonitor')


def is_trading_hours() -> bool:
    """判断是否在交易时段"""
    now = datetime.now()
    if now.weekday() >= 5:  # 周末
        return False
    t = now.hour * 100 + now.minute
    return 925 <= t <= 1505


def is_pre_market() -> bool:
    """盘前时段 07:00-09:25"""
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.hour * 100 + now.minute
    return 700 <= t < 925


def run_social_scan():
    """社交媒体快速扫描 — 检查是否有突发消息"""
    try:
        from social_media_fetcher import SocialDataFetcher
        fetcher = SocialDataFetcher()
        messages = fetcher.fetch_all_messages(use_cache=False)
        
        if not messages:
            return None
        
        # 检查是否有与叙事相关的突发消息
        from narrative_data_engine import NARRATIVE_KNOWLEDGE
        alerts = []
        
        for msg in messages[:50]:  # 只检查最新50条
            text = msg.short_text.lower()
            for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
                for kw in narr_info.get('keywords', []):
                    if kw.lower() in text:
                        alerts.append({
                            'narrative': narr_name,
                            'keyword': kw,
                            'source': msg.source,
                            'channel': msg.channel,
                            'title': msg.title[:80],
                            'timestamp': msg.timestamp,
                        })
                        break
        
        if alerts:
            logger.info(f"📡 发现 {len(alerts)} 条叙事相关消息")
            for a in alerts[:5]:
                logger.info(f"  [{a['narrative']}] {a['channel']}: {a['title'][:50]}")
        
        return {
            'total_messages': len(messages),
            'narrative_alerts': alerts,
            'timestamp': datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"社交媒体扫描失败: {e}")
        return None


def run_hot_news_scan():
    """多平台热点聚合扫描 — 14个平台热搜/快讯"""
    try:
        from hot_news_aggregator import HotNewsAggregator
        agg = HotNewsAggregator()
        items = agg.fetch_all(use_cache=True)
        
        if not items:
            return None
        
        # 用 NARRATIVE_KNOWLEDGE 关键词匹配热点
        from narrative_data_engine import NARRATIVE_KNOWLEDGE
        matched = []
        
        for item in items:
            text = (item.title + ' ' + (item.content or '')).lower()
            for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
                for kw in narr_info.get('keywords', []):
                    if kw.lower() in text:
                        matched.append({
                            'narrative': narr_name,
                            'keyword': kw,
                            'source': item.source,
                            'title': item.title[:80],
                            'hot': item.hot,
                        })
                        break
        
        # 统计各叙事被命中的次数
        narrative_counts = {}
        for m in matched:
            n = m['narrative']
            narrative_counts[n] = narrative_counts.get(n, 0) + 1
        
        # 热度排序 - 命中次数最多的叙事
        hot_narratives = sorted(narrative_counts.items(), key=lambda x: -x[1])
        
        if hot_narratives:
            logger.info(f"🔥 热点聚合: {len(items)}条, {len(matched)}条命中叙事")
            for narr, cnt in hot_narratives[:5]:
                logger.info(f"  [{narr}] {cnt}条相关热点")
            
            # 如果某叙事热点密度异常高 (>10条), 推送预警
            critical_narratives = [(n, c) for n, c in hot_narratives if c >= 8]
            if critical_narratives:
                try:
                    from notifier import Notifier
                    notifier = Notifier()
                    if notifier.has_any_channel:
                        lines = [f"🔥 热点聚合异常: {len(items)}条热点中发现高密度叙事"]
                        for narr, cnt in critical_narratives:
                            lines.append(f"• {narr}: {cnt}条热搜相关")
                        notifier.send("🔥 热点异常", "\n".join(lines), level="warning")
                except:
                    pass
        
        return {
            'total_items': len(items),
            'matched_count': len(matched),
            'narrative_counts': dict(hot_narratives[:10]),
            'sources': list(set(item.source for item in items)),
            'timestamp': datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"热点聚合扫描失败: {e}")
        return None


def run_ignition_quick_scan():
    """引爆点快速检测 — 盘中用"""
    try:
        from ignition_monitor import IgnitionMonitor
        monitor = IgnitionMonitor(use_llm=False, use_social_media=True)
        signals = monitor.run_scan()
        
        # 只推送严重和警告级别
        critical = [s for s in signals if s.severity in ('critical', 'warning')]
        
        if critical:
            try:
                from notifier import Notifier
                notifier = Notifier()
                if notifier.has_any_channel:
                    notifier.send_ignition_alerts(critical)
                    logger.info(f"📱 已推送 {len(critical)} 个引爆点预警")
            except:
                pass
        
        return {
            'signals_count': len(signals),
            'critical_count': len(critical),
        }
    except Exception as e:
        logger.error(f"引爆点扫描失败: {e}")
        return None


def run_narrative_engine():
    """叙事引擎全量分析 — 盘中/盘后用"""
    try:
        from narrative_data_engine import NarrativeDataEngine
        engine = NarrativeDataEngine()
        result = engine.run_full_analysis()
        
        # 推送有信号的叙事
        active = []
        for narr, data in result.get('narratives', {}).items():
            score = data['signal']['signal_score']
            if score > 0.1:
                active.append(f"• {narr}: Score={score:.3f} {data['signal']['action']}")
        
        if active:
            try:
                from notifier import Notifier
                notifier = Notifier()
                if notifier.has_any_channel:
                    content = f"市场: {result['market_cycle']['cycle']}\n\n" + "\n".join(active)
                    notifier.send("📊 叙事引擎", content, level="info")
            except:
                pass
        
        return result
    except Exception as e:
        logger.error(f"叙事引擎失败: {e}")
        return None


def monitor_loop(interval_minutes: int = 10):
    """
    主监控循环
    
    智能调度:
    - 盘前 (07:00-09:25): 每10分钟扫描社交媒体+引爆点
    - 盘中 (09:25-15:05): 每5分钟扫描，每30分钟跑引擎
    - 盘后 (15:05-18:00): 跑一次完整引擎，然后停止
    - 非交易时段: 每30分钟扫描社交媒体
    """
    print("=" * 60)
    print("🔄 叙事猎人 — 后台监听服务")
    print(f"⏰ 启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 基础间隔: {interval_minutes} 分钟")
    print("=" * 60)
    
    cycle_count = 0
    last_engine_run = None
    
    while True:
        cycle_count += 1
        now = datetime.now()
        
        # 确定当前模式
        if is_trading_hours():
            mode = "盘中"
            actual_interval = min(interval_minutes, 5)
        elif is_pre_market():
            mode = "盘前"
            actual_interval = interval_minutes
        else:
            mode = "盘外"
            actual_interval = 30
        
        print(f"\n{'─' * 40}")
        print(f"[{now.strftime('%H:%M:%S')}] 第{cycle_count}轮 | 模式: {mode} | 间隔: {actual_interval}分钟")
        
        # 1. 多平台热点聚合 (每轮都做)
        hot_result = run_hot_news_scan()
        if hot_result:
            matched = hot_result.get('matched_count', 0)
            total = hot_result.get('total_items', 0)
            top_narr = list(hot_result.get('narrative_counts', {}).keys())[:3]
            if matched > 0:
                print(f"  🔥 热点聚合: {total}条, {matched}条命中叙事 | 热门: {', '.join(top_narr)}")
            else:
                print(f"  🔥 热点聚合: {total}条, 无叙事命中")
        
        # 2. 社交媒体扫描 (每轮都做)
        social_result = run_social_scan()
        if social_result:
            alerts_count = len(social_result.get('narrative_alerts', []))
            if alerts_count > 0:
                print(f"  📡 社交媒体: {social_result['total_messages']}条, {alerts_count}条叙事相关")
            else:
                print(f"  📡 社交媒体: {social_result['total_messages']}条, 无叙事突变")
        
        # 3. 引爆点检测 (盘前+盘中)
        if mode in ("盘前", "盘中"):
            ig_result = run_ignition_quick_scan()
            if ig_result:
                print(f"  🔥 引爆点: {ig_result['signals_count']}信号, {ig_result['critical_count']}严重")
        
        # 4. 叙事引擎 (盘中每30分钟, 盘后第一次)
        should_run_engine = False
        if mode == "盘中":
            if last_engine_run is None or (now - last_engine_run).total_seconds() > 1800:
                should_run_engine = True
        
        if should_run_engine:
            print(f"  📊 运行叙事引擎...")
            engine_result = run_narrative_engine()
            last_engine_run = now
            if engine_result:
                narr_count = len(engine_result.get('narratives', {}))
                print(f"  📊 叙事引擎: {narr_count}个活跃叙事")
        
        # 等待下一轮
        print(f"  ⏳ 下次扫描: {actual_interval}分钟后")
        time.sleep(actual_interval * 60)


def main():
    parser = argparse.ArgumentParser(description='叙事猎人 — 后台监听服务')
    parser.add_argument('--interval', type=int, default=10, help='扫描间隔(分钟)')
    parser.add_argument('--once', action='store_true', help='只运行一次')
    args = parser.parse_args()
    
    if args.once:
        print("🔄 单次运行模式")
        hot_result = run_hot_news_scan()
        if hot_result:
            print(f"热点聚合: {hot_result['total_items']}条, {hot_result['matched_count']}条命中叙事")
        
        social_result = run_social_scan()
        if social_result:
            print(f"社交媒体: {social_result['total_messages']}条")
        
        ig_result = run_ignition_quick_scan()
        if ig_result:
            print(f"引爆点: {ig_result['signals_count']}信号")
        
        engine_result = run_narrative_engine()
        if engine_result:
            print(f"叙事引擎: {len(engine_result.get('narratives', {}))}个叙事")
    else:
        monitor_loop(interval_minutes=args.interval)


if __name__ == "__main__":
    main()
