"""检查今日涨停股数据"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import akshare as ak

df = ak.stock_zt_pool_em(date='20260130')
print("今日34只涨停股:")
print()

# 按行业统计
industries = df['所属行业'].value_counts()
print("按行业统计:")
print(industries.to_string())
print()

# 详细列表
print("详细列表:")
for i, row in df.iterrows():
    print(f"{row['代码']} {row['名称']:8s} 连板:{row['连板数']} 行业:{row['所属行业']}")
