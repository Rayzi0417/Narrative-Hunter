"""
测试全球市场数据接口
用于构建 "Global Mapping" 模块
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
import akshare as ak
import pandas as pd
from datetime import datetime

def test_global_data():
    print(f"开始测试全球数据源 [{datetime.now()}]")
    print("-" * 50)

    # 1. 美股指数 (映射科技/纳指ETF)
    print("\n1. 美股指数 (Sina源)")
    try:
        # 尝试获取纳斯达克100
        df = ak.index_us_stock_sina(symbol='纳斯达克100')
        if not df.empty:
            latest = df.iloc[-1]
            print(f"✅ 纳斯达克100: 日期={latest['date']}, 收盘={latest['close']}")
        else:
            print("❌ 数据为空")
    except Exception as e:
        print(f"❌ 接口报错: {e}")

    # 2. 外盘期货 (映射资源股)
    print("\n2. 外盘期货 (Sina源)")
    try:
        # 伦敦金
        df = ak.futures_foreign_hist(symbol='XAU') 
        if not df.empty:
            latest = df.iloc[-1]
            print(f"✅ 伦敦金(XAU): 日期={latest['date']}, 收盘={latest['close']}")
        else:
            print("❌ 数据为空")
    except Exception as e:
        print(f"❌ 接口报错: {e}")

    # 3. 全球快讯 (映射叙事)
    print("\n3. 全球快讯 (财联社)")
    try:
        # 财联社电报
        df = ak.stock_telegraph_cls(symbol='全部')
        if not df.empty:
            print(f"✅ 获取到 {len(df)} 条快讯")
            print("最新3条内容:")
            for i in range(3):
                title = df.iloc[i]['title']
                content = df.iloc[i]['content']
                print(f"  • [{df.iloc[i]['ctime']}] {title if title else content[:50]}...")
        else:
            print("❌ 数据为空")
    except Exception as e:
        print(f"❌ 接口报错: {e}")

if __name__ == "__main__":
    test_global_data()
