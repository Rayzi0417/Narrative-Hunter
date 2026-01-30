"""
测试 AkShare 的替代接口
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import network_config
import akshare as ak

print("=== Test AkShare Alternative Sources ===\n")

# Test 1: THS (同花顺) concept boards
print("1. THS Concept Boards...")
try:
    df = ak.stock_board_concept_name_ths()
    print(f"   OK! Got {len(df)} concepts")
    print(df.head(3))
except Exception as e:
    print(f"   FAIL: {type(e).__name__}: {str(e)[:80]}")

# Test 2: Stock info
print("\n2. A-Share Stock List...")
try:
    df = ak.stock_info_a_code_name()
    print(f"   OK! Got {len(df)} stocks")
    print(df.head(3))
except Exception as e:
    print(f"   FAIL: {type(e).__name__}: {str(e)[:80]}")

# Test 3: Real-time quotes (sina)
print("\n3. Sina Real-time Quotes...")
try:
    df = ak.stock_zh_a_spot()
    print(f"   OK! Got {len(df)} stocks")
    print(df.head(3))
except Exception as e:
    print(f"   FAIL: {type(e).__name__}: {str(e)[:80]}")

# Test 4: News telegraph
print("\n4. CLS Telegraph News...")
try:
    df = ak.stock_telegraph_cls()
    print(f"   OK! Got {len(df)} news")
except Exception as e:
    print(f"   FAIL: {type(e).__name__}: {str(e)[:80]}")

print("\n=== Test Complete ===")
