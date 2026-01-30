"""
AkShare 接口可用性测试
测试各类数据接口在当前网络环境下是否可用
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import network_config  # 禁用代理
import akshare as ak
import time

def test_interface(name, func, *args, **kwargs):
    """测试单个接口"""
    print(f"\n{name}...", end=" ")
    try:
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        rows = len(result) if hasattr(result, '__len__') else 'N/A'
        print(f"OK ({rows} rows, {elapsed:.1f}s)")
        return True, result
    except Exception as e:
        print(f"FAIL: {type(e).__name__}")
        return False, None

print("=" * 60)
print("AkShare 接口可用性测试")
print("=" * 60)

results = {}

# ========== 1. 概念板块 ==========
print("\n--- 概念板块 ---")
results['概念板块-东财'] = test_interface(
    "stock_board_concept_name_em (东财)", 
    ak.stock_board_concept_name_em
)
results['概念板块-同花顺'] = test_interface(
    "stock_board_concept_name_ths (同花顺)", 
    ak.stock_board_concept_name_ths
)

# ========== 2. 概念板块成分股 ==========
print("\n--- 概念板块成分股 ---")
results['概念成分股-东财'] = test_interface(
    "stock_board_concept_cons_em (东财)", 
    ak.stock_board_concept_cons_em, symbol="人工智能"
)

# ========== 3. 实时行情 ==========
print("\n--- 实时行情 ---")
results['实时行情-新浪'] = test_interface(
    "stock_zh_a_spot (新浪)", 
    ak.stock_zh_a_spot
)
results['实时行情-东财'] = test_interface(
    "stock_zh_a_spot_em (东财)", 
    ak.stock_zh_a_spot_em
)

# ========== 4. 个股人气榜 ==========
print("\n--- 个股人气榜/热度 ---")
results['人气榜-东财'] = test_interface(
    "stock_hot_rank_em (东财)", 
    ak.stock_hot_rank_em
)
results['人气榜-雪球'] = test_interface(
    "stock_hot_follow_xq (雪球)", 
    ak.stock_hot_follow_xq, symbol="最热门"
)

# ========== 5. 盘口异动 ==========
print("\n--- 盘口异动 ---")
results['盘口异动-东财'] = test_interface(
    "stock_changes_em (东财)", 
    ak.stock_changes_em, symbol="大笔买入"
)

# ========== 6. 涨停板 ==========
print("\n--- 涨停板分析 ---")
results['涨停板-东财'] = test_interface(
    "stock_zt_pool_em (东财)", 
    ak.stock_zt_pool_em, date="20260124"
)

# ========== 7. 资金流向 ==========
print("\n--- 资金流向 ---")
results['资金流向-概念'] = test_interface(
    "stock_fund_flow_concept (东财)", 
    ak.stock_fund_flow_concept, symbol="即时"
)
results['资金流向-个股'] = test_interface(
    "stock_individual_fund_flow (东财)", 
    ak.stock_individual_fund_flow, stock="000001", market="sz"
)

# ========== 8. 龙虎榜 ==========
print("\n--- 龙虎榜 ---")
results['龙虎榜-东财'] = test_interface(
    "stock_lhb_detail_em (东财)", 
    ak.stock_lhb_detail_em, 
    start_date="20260120", end_date="20260124", symbol="近一月"
)

# ========== 9. 融资融券 ==========
print("\n--- 融资融券 ---")
results['融资融券-沪市'] = test_interface(
    "stock_margin_detail_sse (上交所)", 
    ak.stock_margin_detail_sse, date="20260124"
)

# ========== 10. 财联社电报 ==========
print("\n--- 资讯数据 ---")
results['财联社-快讯'] = test_interface(
    "stock_info_global_cls (财联社)", 
    ak.stock_info_global_cls
)
results['东财-快讯'] = test_interface(
    "stock_info_global_em (东财)", 
    ak.stock_info_global_em
)

# ========== 11. 北向资金 ==========
print("\n--- 北向资金 ---")
results['北向资金-东财'] = test_interface(
    "stock_hsgt_north_net_flow_in_em (东财)", 
    ak.stock_hsgt_north_net_flow_in_em, symbol="沪股通"
)

# ========== 汇总 ==========
print("\n" + "=" * 60)
print("测试结果汇总")
print("=" * 60)

ok_count = sum(1 for k, v in results.items() if v[0])
fail_count = len(results) - ok_count

print(f"\n成功: {ok_count}/{len(results)}")
print(f"失败: {fail_count}/{len(results)}")

print("\n可用接口:")
for name, (ok, _) in results.items():
    status = "OK" if ok else "FAIL"
    print(f"  [{status}] {name}")

print("\n" + "=" * 60)
