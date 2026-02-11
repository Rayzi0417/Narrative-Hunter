# -*- coding: utf-8 -*-
"""
历史数据回填 v2 — 用代表股票K线回溯NP
========================================
使用 sina 源获取5个月的代表股票K线数据，
通过涨跌幅推断各叙事的历史活跃度。

涨幅>3%的交易日视为叙事活跃日。

运行: python src/backfill_history.py
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if sys.stdout.encoding != 'utf-8':
    try: sys.stdout.reconfigure(encoding='utf-8')
    except: pass
try:
    import network_config
except:
    pass

import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from data_cache import get_cache
from narrative_data_engine import NARRATIVE_KNOWLEDGE

cache = get_cache()

# 每个叙事的代表股票（用于K线回溯）
# 选1-3只最具代表性的股票
REPRESENTATIVE_STOCKS = {}
for narr_name, narr_info in NARRATIVE_KNOWLEDGE.items():
    stocks = narr_info.get('sample_stocks', [])
    if stocks:
        REPRESENTATIVE_STOCKS[narr_name] = stocks[:2]  # 最多2只

print("=" * 60)
print("📅 历史数据回填 v2 — 代表股票K线回溯")
print(f"📊 {len(REPRESENTATIVE_STOCKS)} 个叙事有代表股票")
print("=" * 60)

start_date = '20250901'
end_date = datetime.now().strftime('%Y%m%d')

all_narrative_history = {}

for narr_name, stock_codes in REPRESENTATIVE_STOCKS.items():
    print(f"\n  📌 {narr_name}: ", end="")
    
    daily_returns = {}
    
    for code in stock_codes:
        # 构造 sina 格式的代码
        if code.startswith('6'):
            sina_code = f"sh{code}"
        else:
            sina_code = f"sz{code}"
        
        try:
            df = ak.stock_zh_a_daily(symbol=sina_code, 
                                     start_date=start_date, end_date=end_date,
                                     adjust='qfq')
            if df is not None and not df.empty:
                df['pct'] = df['close'].pct_change() * 100
                
                for _, row in df.iterrows():
                    date_str = str(row['date']).replace('-', '')[:8]
                    pct = row['pct']
                    if pd.notna(pct):
                        if date_str not in daily_returns:
                            daily_returns[date_str] = []
                        daily_returns[date_str].append(pct)
        except Exception as e:
            pass
        
        time.sleep(0.3)
    
    if not daily_returns:
        print("无数据")
        continue
    
    # 计算每日叙事活跃度 (NV代理)
    active_days = 0
    total_days = len(daily_returns)
    
    for date_str in sorted(daily_returns.keys()):
        returns = daily_returns[date_str]
        avg_return = np.mean(returns)
        
        # 涨幅>3%视为活跃日
        is_active = avg_return > 3.0
        
        # 生成 NV 代理值
        nv = min(1.0, max(0, avg_return / 10.0))  # 10%为满分
        nei = min(1.0, 0.5 + nv * 0.4)
        nis = 0.4 * nv + 0.25 * nei
        
        if is_active:
            active_days += 1
        
        # 保存到缓存（不覆盖已有数据）
        existing = cache.get_cached_data(f'nis_{narr_name}', date_str)
        if existing is None or existing.empty:
            nis_df = pd.DataFrame([{
                'nis': round(nis, 4),
                'nv': round(nv, 4),
                'np_days': 0,
                'np_score': 0,
                'nei': round(nei, 4),
                'limit_up_count': 0,
                'source': 'kline_backfill',
            }])
            cache.save_cached_data(f'nis_{narr_name}', date_str, nis_df, expire_hours=8760)
    
    print(f"{total_days}天, 活跃{active_days}天 ({active_days/total_days*100:.0f}%)")
    all_narrative_history[narr_name] = {
        'total_days': total_days,
        'active_days': active_days,
    }

# 计算 NP
print("\n" + "=" * 60)
print("📊 NP (持续天数) 统计 — 基于K线回溯")
print("=" * 60)

today = datetime.now()
results = []

for narr_name in sorted(NARRATIVE_KNOWLEDGE.keys()):
    np_days = 0
    for i in range(1, 120):  # 最多查120天
        past = (today - timedelta(days=i)).strftime('%Y%m%d')
        cached = cache.get_cached_data(f'nis_{narr_name}', past)
        if cached is not None and not cached.empty:
            nv = cached.iloc[0].get('nv', 0)
            if nv > 0.05:  # 有热度
                np_days += 1
            else:
                break
        else:
            # 跳过周末
            dt = today - timedelta(days=i)
            if dt.weekday() < 5:
                break  # 交易日无数据=无热度
    
    if np_days > 0:
        results.append((narr_name, np_days))

results.sort(key=lambda x: x[1], reverse=True)

for narr_name, np_days in results:
    bar = "█" * min(np_days, 30)
    print(f"  {narr_name:20s} NP={np_days:3d}天 {bar}")

if not results:
    print("  无持续热度的叙事")

print(f"\n✅ 回填完成! 共 {len(REPRESENTATIVE_STOCKS)} 个叙事, {sum(v['total_days'] for v in all_narrative_history.values())} 条历史数据")
