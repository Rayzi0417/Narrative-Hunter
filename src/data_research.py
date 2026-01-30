# -*- coding: utf-8 -*-
"""
数据源调研与测试
================
1. 拉萨系占比 - 龙虎榜席位数据
2. 百度/微信/抖音/微博/雪球 指数
3. 雪球讨论量
4. 知名游资席位

运行: python src/data_research.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


# ==================== 1. 拉萨系占比测试 ====================

def test_lhb_data():
    """测试龙虎榜数据获取"""
    print_section("1. 龙虎榜数据测试（拉萨系占比）")
    
    # 尝试不同的 API
    apis_to_test = [
        ("stock_lhb_detail_em", "龙虎榜详情(东方财富)"),
        ("stock_lhb_jgmmtj_em", "机构买卖统计"),
        ("stock_lhb_hyyyb_em", "活跃营业部"),
        ("stock_lhb_stock_statistic_em", "个股统计"),
    ]
    
    # 测试日期（前几个交易日）
    test_dates = [
        (datetime.now() - timedelta(days=i)).strftime('%Y%m%d')
        for i in range(1, 8)
    ]
    
    for api_name, desc in apis_to_test:
        print(f"\n测试 {api_name} ({desc}):")
        
        try:
            api_func = getattr(ak, api_name, None)
            if api_func is None:
                print(f"  [FAIL] API 不存在")
                continue
            
            # 尝试不同参数
            df = None
            
            if api_name == "stock_lhb_detail_em":
                # 需要日期参数
                for date in test_dates:
                    try:
                        df = api_func(start_date=date, end_date=date)
                        if df is not None and not df.empty:
                            print(f"  [OK] 日期 {date} 获取成功，{len(df)} 条记录")
                            break
                    except Exception as e:
                        continue
            
            elif api_name == "stock_lhb_hyyyb_em":
                # 活跃营业部
                for date in test_dates:
                    try:
                        df = api_func(start_date=date, end_date=date)
                        if df is not None and not df.empty:
                            print(f"  [OK] 日期 {date} 获取成功，{len(df)} 条记录")
                            break
                    except:
                        continue
            
            else:
                # 其他 API
                try:
                    df = api_func()
                except:
                    pass
            
            if df is not None and not df.empty:
                print(f"  列名: {list(df.columns)}")
                print(f"  前3行:")
                print(df.head(3).to_string())
                
                # 检查是否有营业部名称
                for col in df.columns:
                    if '营业部' in str(col) or '席位' in str(col):
                        print(f"\n  发现席位列 [{col}]，检查拉萨系:")
                        sample = df[col].astype(str).tolist()[:20]
                        lhasa_found = [s for s in sample if '拉萨' in s or '东方财富' in s]
                        if lhasa_found:
                            print(f"    找到拉萨系席位: {lhasa_found[:3]}")
                        else:
                            print(f"    未找到拉萨系席位")
            else:
                print(f"  [WARN] 无数据")
                
        except Exception as e:
            print(f"  [FAIL] 错误: {e}")


# ==================== 2. 搜索/社交指数 ====================

def test_search_index():
    """测试搜索和社交指数 API"""
    print_section("2. 搜索/社交指数 API 测试")
    
    # 百度指数
    print("\n2.1 百度指数:")
    print("  AkShare API: ak.baidu_search_index()")
    try:
        # 测试百度搜索指数
        df = ak.baidu_search_index(
            word="人工智能",
            start_date="20250101",
            end_date="20250128"
        )
        if df is not None and not df.empty:
            print(f"  [OK] 获取成功，{len(df)} 条记录")
            print(f"  列名: {list(df.columns)}")
            print(f"  最新数据: {df.tail(3).to_string()}")
        else:
            print("  [WARN] 无数据")
    except Exception as e:
        print(f"  [FAIL] 错误: {e}")
        print("  说明: 百度指数需要 cookie 认证，官方 API 已收费")
    
    # 微博指数
    print("\n2.2 微博指数:")
    try:
        # AkShare 可能有微博数据
        apis = ['weibo_index', 'stock_hot_search_baidu']
        for api in apis:
            if hasattr(ak, api):
                print(f"  发现 API: {api}")
                try:
                    df = getattr(ak, api)()
                    print(f"  [OK] 数据: {df.head(3) if df is not None else 'None'}")
                except Exception as e:
                    print(f"  [FAIL] {e}")
    except Exception as e:
        print(f"  [FAIL] 错误: {e}")
    
    # 东方财富人气榜（可作为替代）
    print("\n2.3 东方财富人气榜（替代方案）:")
    try:
        df = ak.stock_hot_rank_em()
        if df is not None and not df.empty:
            print(f"  [OK] 获取成功，{len(df)} 条记录")
            print(f"  列名: {list(df.columns)}")
            print(f"  前5名: ")
            print(df.head(5).to_string())
    except Exception as e:
        print(f"  [FAIL] 错误: {e}")
    
    # 同花顺人气榜
    print("\n2.4 同花顺人气榜:")
    try:
        df = ak.stock_hot_rank_wc()
        if df is not None and not df.empty:
            print(f"  [OK] 获取成功，{len(df)} 条记录")
            print(df.head(5).to_string())
    except Exception as e:
        print(f"  [FAIL] 错误: {e}")


# ==================== 3. 雪球数据 ====================

def test_xueqiu_data():
    """测试雪球数据"""
    print_section("3. 雪球数据测试")
    
    # 检查 AkShare 中的雪球相关 API
    print("\n3.1 AkShare 中的雪球 API:")
    xueqiu_apis = [name for name in dir(ak) if 'xueqiu' in name.lower() or 'xq' in name.lower()]
    
    if xueqiu_apis:
        print(f"  发现 {len(xueqiu_apis)} 个雪球相关 API:")
        for api in xueqiu_apis:
            print(f"    - {api}")
            try:
                func = getattr(ak, api)
                # 尝试调用
                df = func()
                if df is not None:
                    print(f"      [OK] 返回数据类型: {type(df)}")
            except Exception as e:
                print(f"      [INFO] 需要参数: {str(e)[:50]}")
    else:
        print("  AkShare 中没有直接的雪球 API")
    
    # 雪球热门股票
    print("\n3.2 雪球热门股票（通过东财）:")
    try:
        # 东方财富的雪球热度数据
        df = ak.stock_hot_rank_em()
        print(f"  东财人气榜可作为雪球热度的替代")
    except Exception as e:
        print(f"  [FAIL] {e}")
    
    # 雪球爬虫评估
    print("\n3.3 雪球爬虫难度评估:")
    print("""
    雪球 API 分析:
    - 官方 API: 无公开 API，需要登录
    - 爬虫难度: 中等
      - 优点: 页面结构相对稳定
      - 缺点: 需要登录 cookie，有反爬机制
    
    雪球讨论量获取方式:
    1. 个股讨论页: https://xueqiu.com/S/SZ000001
    2. 热帖榜: https://xueqiu.com/statuses/hot/listV2.json
    3. 关注度: https://stock.xueqiu.com/v5/stock/batch/quote.json
    
    推荐方案:
    - 使用 requests + cookie 爬取
    - 或使用 selenium 模拟登录
    - 频率控制在 1 请求/2秒
    """)


# ==================== 4. 知名游资席位 ====================

def test_famous_traders():
    """测试知名游资席位数据"""
    print_section("4. 知名游资席位数据")
    
    # 龙虎榜营业部排名
    print("\n4.1 龙虎榜营业部统计:")
    try:
        # 活跃营业部
        test_dates = [
            (datetime.now() - timedelta(days=i)).strftime('%Y%m%d')
            for i in range(1, 8)
        ]
        
        for date in test_dates:
            try:
                df = ak.stock_lhb_hyyyb_em(start_date=date, end_date=date)
                if df is not None and not df.empty:
                    print(f"  [OK] 日期 {date} 获取成功")
                    print(f"  列名: {list(df.columns)}")
                    print(f"\n  买入金额前10营业部:")
                    
                    # 查找买入金额列
                    buy_col = None
                    for col in df.columns:
                        if '买入' in str(col):
                            buy_col = col
                            break
                    
                    if buy_col:
                        df_sorted = df.sort_values(buy_col, ascending=False)
                        print(df_sorted.head(10).to_string())
                    break
            except:
                continue
    except Exception as e:
        print(f"  [FAIL] 错误: {e}")
    
    # 知名游资名单
    print("\n4.2 知名游资席位名单（行业公开信息）:")
    famous_traders = {
        "章盟主": "国泰君安证券股份有限公司上海江苏路证券营业部",
        "方新侠": "中信证券股份有限公司杭州延安路证券营业部",
        "炒股养家": "华鑫证券有限责任公司上海红宝石路证券营业部",
        "赵老哥": "银河证券股份有限公司绍兴证券营业部",
        "欢乐海岸": "中信证券股份有限公司深圳前海自贸区分公司",
        "金田路": "国盛证券有限责任公司深圳金田路证券营业部",
        "佛山无影脚": "国信证券股份有限公司佛山季华六路证券营业部",
        "小鳄鱼": "华泰证券股份有限公司深圳益田路荣超商务中心证券营业部",
        "量化席位": "华鑫证券有限责任公司上海分公司",
    }
    
    print("  常见知名游资及对应席位:")
    for name, seat in famous_traders.items():
        print(f"    {name}: {seat[:30]}...")
    
    print("""
    数据来源说明:
    1. 交易所: 每日公布龙虎榜数据（延迟1天）
    2. 券商软件: 东方财富、同花顺、通达信都有龙虎榜统计
    3. 第三方: 淘股吧、股票之家等整理知名游资
    
    知名游资识别方法:
    - 维护一份"知名席位"名单（定期更新）
    - 从龙虎榜数据中匹配席位名称
    - 统计席位的上榜频率和胜率
    """)


# ==================== 5. 综合数据源调研 ====================

def research_all_apis():
    """综合 API 调研"""
    print_section("5. AkShare 可用 API 汇总")
    
    # 搜索相关 API
    keywords = ['hot', 'rank', 'lhb', 'index', 'baidu', 'weibo', 'search']
    
    found_apis = {}
    for kw in keywords:
        apis = [name for name in dir(ak) if kw in name.lower()]
        if apis:
            found_apis[kw] = apis
    
    for kw, apis in found_apis.items():
        print(f"\n关键词 [{kw}] 相关 API ({len(apis)}个):")
        for api in apis[:10]:
            print(f"  - {api}")
        if len(apis) > 10:
            print(f"  ... 还有 {len(apis)-10} 个")


def main():
    print("\n" + "=" * 70)
    print("       数据源调研与测试")
    print("       " + datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    print("=" * 70)
    
    # 1. 龙虎榜（拉萨系）
    test_lhb_data()
    
    # 2. 搜索/社交指数
    test_search_index()
    
    # 3. 雪球数据
    test_xueqiu_data()
    
    # 4. 知名游资
    test_famous_traders()
    
    # 5. API 汇总
    research_all_apis()
    
    print("\n" + "=" * 70)
    print("调研完成！")
    print("=" * 70)


if __name__ == "__main__":
    main()
