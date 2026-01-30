# -*- coding: utf-8 -*-
"""测试热度和龙虎榜 API"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import akshare as ak
import pandas as pd

print('=== 1. 百度热搜股票 ===')
try:
    df = ak.stock_hot_search_baidu(symbol='A股', date='20260127', time='今日')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')

print('\n=== 2. 雪球关注热度 ===')
try:
    df = ak.stock_hot_follow_xq(symbol='最热门')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')

print('\n=== 3. 雪球讨论热度 ===')
try:
    df = ak.stock_hot_tweet_xq(symbol='本周新增')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')

print('\n=== 4. 龙虎榜详情 (今日) ===')
try:
    df = ak.stock_lhb_detail_em(start_date='20260127', end_date='20260127')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')

print('\n=== 5. 龙虎榜营业部排行 ===')
try:
    df = ak.stock_lhb_yybph_em(symbol='近一月')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')

print('\n=== 6. 龙虎榜游资统计 ===')
try:
    df = ak.stock_lhb_traderstatistic_em(symbol='近一月')
    print(df.head(5) if len(df) > 0 else '无数据')
    print(f'列名: {df.columns.tolist()}')
except Exception as e:
    print(f'错误: {e}')
