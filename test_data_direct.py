# -*- coding: utf-8 -*-
"""
直接测试数据获取（不使用代理）
"""
import sys
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import os
# 清除代理设置
os.environ.pop('HTTP_PROXY', None)
os.environ.pop('HTTPS_PROXY', None)
os.environ.pop('http_proxy', None)
os.environ.pop('https_proxy', None)

import akshare as ak

print("=" * 60)
print("直接测试数据获取（不使用代理）")
print("=" * 60)

# 1. 概念板块
print("\n1. 测试概念板块API...")
try:
    df = ak.stock_board_concept_name_em()
    if df is not None and not df.empty:
        print(f"   [OK] 获取 {len(df)} 个概念板块")
        print("   前5个板块:")
        for i, row in df.head(5).iterrows():
            name = row.get('板块名称', '')
            change = row.get('涨跌幅', 0)
            print(f"      {name}: {change}%")
    else:
        print("   [WARN] 无数据")
except Exception as e:
    print(f"   [FAIL] {e}")

# 2. 涨停统计
print("\n2. 测试涨停统计API...")
try:
    df = ak.stock_zt_pool_em(date="20260129")
    if df is not None and not df.empty:
        print(f"   [OK] 获取 {len(df)} 只涨停股")
        print("   前5只涨停股:")
        for i, row in df.head(5).iterrows():
            name = row.get('名称', '')
            code = row.get('代码', '')
            print(f"      {code} {name}")
    else:
        print("   [WARN] 无数据（可能是收盘后数据清空）")
except Exception as e:
    print(f"   [FAIL] {e}")

# 3. 东财人气榜
print("\n3. 测试东财人气榜...")
try:
    df = ak.stock_hot_rank_em()
    if df is not None and not df.empty:
        print(f"   [OK] 获取 {len(df)} 只热门股")
        print("   前5只热门股:")
        for i, row in df.head(5).iterrows():
            name = row.get('股票名称', '')
            code = row.get('代码', '')
            print(f"      {code} {name}")
    else:
        print("   [WARN] 无数据")
except Exception as e:
    print(f"   [FAIL] {e}")

# 4. 行业板块
print("\n4. 测试行业板块API...")
try:
    df = ak.stock_board_industry_name_em()
    if df is not None and not df.empty:
        print(f"   [OK] 获取 {len(df)} 个行业板块")
        print("   前5个板块:")
        for i, row in df.head(5).iterrows():
            name = row.get('板块名称', '')
            change = row.get('涨跌幅', 0)
            print(f"      {name}: {change}%")
    else:
        print("   [WARN] 无数据")
except Exception as e:
    print(f"   [FAIL] {e}")

# 5. 同花顺概念板块
print("\n5. 测试同花顺概念板块...")
try:
    df = ak.stock_board_concept_name_ths()
    if df is not None and not df.empty:
        print(f"   [OK] 获取 {len(df)} 个同花顺概念")
        print("   前5个概念:")
        for i, row in df.head(5).iterrows():
            name = row.get('概念名称', row.get('名称', ''))
            print(f"      {name}")
    else:
        print("   [WARN] 无数据")
except Exception as e:
    print(f"   [FAIL] {e}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
