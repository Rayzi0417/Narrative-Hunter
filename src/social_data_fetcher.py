# -*- coding: utf-8 -*-
"""
社交热度数据获取模块
====================
获取雪球、东财等平台的热度数据

已实现:
✅ 雪球热门成交 (stock_hot_deal_xq)
✅ 雪球热门关注 (stock_hot_follow_xq)  
✅ 雪球热门讨论 (stock_hot_tweet_xq)
✅ 东方财富人气榜 (stock_hot_rank_em)
✅ 百度股市通热搜 (stock_hot_search_baidu)

待实现:
❌ 百度指数 (需要 cookie)
❌ 微信指数 (需要登录)
❌ 抖音指数 (无公开 API)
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
from datetime import datetime
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class SocialDataFetcher:
    """社交热度数据获取器"""
    
    def __init__(self):
        self.cache = {}
    
    # ==================== 雪球数据 ====================
    
    def get_xueqiu_hot_deal(self) -> pd.DataFrame:
        """
        获取雪球热门成交股票
        
        数据说明:
        - 来源: 雪球网
        - 更新频率: 实时
        - 用途: 反映市场成交热度
        """
        logger.info("获取雪球热门成交...")
        try:
            df = ak.stock_hot_deal_xq()
            if df is not None and not df.empty:
                logger.info(f"  [OK] 获取 {len(df)} 条记录")
                return df
        except Exception as e:
            logger.warning(f"  [FAIL] {e}")
        return pd.DataFrame()
    
    def get_xueqiu_hot_follow(self) -> pd.DataFrame:
        """
        获取雪球热门关注股票
        
        数据说明:
        - 来源: 雪球网
        - 指标: 关注人数增量
        - 用途: 反映投资者关注度变化
        """
        logger.info("获取雪球热门关注...")
        try:
            df = ak.stock_hot_follow_xq()
            if df is not None and not df.empty:
                logger.info(f"  [OK] 获取 {len(df)} 条记录")
                return df
        except Exception as e:
            logger.warning(f"  [FAIL] {e}")
        return pd.DataFrame()
    
    def get_xueqiu_hot_tweet(self) -> pd.DataFrame:
        """
        获取雪球热门讨论股票
        
        数据说明:
        - 来源: 雪球网
        - 指标: 讨论帖数量
        - 用途: 反映叙事传播热度 (NIS 核心指标)
        """
        logger.info("获取雪球热门讨论...")
        try:
            df = ak.stock_hot_tweet_xq()
            if df is not None and not df.empty:
                logger.info(f"  [OK] 获取 {len(df)} 条记录")
                return df
        except Exception as e:
            logger.warning(f"  [FAIL] {e}")
        return pd.DataFrame()
    
    def get_xueqiu_comprehensive(self, stock_code: str = None) -> Dict:
        """
        获取雪球综合热度数据
        
        返回:
        - hot_deal_rank: 成交热度排名
        - hot_follow_rank: 关注热度排名  
        - hot_tweet_rank: 讨论热度排名
        - comprehensive_score: 综合热度评分 (0-100)
        """
        result = {
            'hot_deal': self.get_xueqiu_hot_deal(),
            'hot_follow': self.get_xueqiu_hot_follow(),
            'hot_tweet': self.get_xueqiu_hot_tweet()
        }
        
        # 如果指定股票代码，计算该股票的综合热度
        if stock_code:
            score = 0
            for key, df in result.items():
                if df is not None and not df.empty:
                    # 查找股票在榜单中的位置
                    for col in df.columns:
                        if '代码' in str(col):
                            code_col = col
                            break
                    else:
                        continue
                    
                    mask = df[code_col].astype(str).str.contains(stock_code)
                    if mask.any():
                        rank = mask.idxmax() + 1
                        # 排名越靠前，分数越高
                        score += max(0, (100 - rank) / 3)
            
            result['stock_code'] = stock_code
            result['comprehensive_score'] = min(score, 100)
        
        return result
    
    # ==================== 东方财富人气榜 ====================
    
    def get_eastmoney_hot_rank(self) -> pd.DataFrame:
        """
        获取东方财富人气榜
        
        数据说明:
        - 来源: 东方财富
        - 指标: 综合人气排名
        - 用途: 替代百度指数，反映市场关注度
        """
        logger.info("获取东方财富人气榜...")
        try:
            df = ak.stock_hot_rank_em()
            if df is not None and not df.empty:
                logger.info(f"  [OK] 获取 {len(df)} 条记录")
                return df
        except Exception as e:
            logger.warning(f"  [FAIL] {e}")
        return pd.DataFrame()
    
    # ==================== 百度股市通 ====================
    
    def get_baidu_hot_search(self) -> pd.DataFrame:
        """
        获取百度股市通热搜
        
        数据说明:
        - 来源: 百度股市通
        - 指标: 搜索热度
        - 用途: 反映散户关注度
        """
        logger.info("获取百度股市通热搜...")
        try:
            df = ak.stock_hot_search_baidu()
            if df is not None and not df.empty:
                logger.info(f"  [OK] 获取 {len(df)} 条记录")
                return df
        except Exception as e:
            logger.warning(f"  [FAIL] {e}")
        return pd.DataFrame()
    
    # ==================== 综合热度计算 ====================
    
    def calculate_narrative_heat(self, narrative_name: str, related_stocks: List[str]) -> Dict:
        """
        计算叙事的综合热度
        
        参数:
        - narrative_name: 叙事名称
        - related_stocks: 相关股票代码列表
        
        返回:
        - heat_score: 综合热度评分 (0-100)
        - xueqiu_presence: 雪球曝光度
        - eastmoney_presence: 东财曝光度
        - detail: 详细数据
        """
        logger.info(f"计算叙事 [{narrative_name}] 的综合热度...")
        
        # 获取各平台数据
        xq_deal = self.get_xueqiu_hot_deal()
        xq_follow = self.get_xueqiu_hot_follow()
        xq_tweet = self.get_xueqiu_hot_tweet()
        em_hot = self.get_eastmoney_hot_rank()
        
        # 统计相关股票的曝光情况
        xueqiu_count = 0
        eastmoney_count = 0
        stock_heat_details = []
        
        for stock in related_stocks:
            stock_heat = {'code': stock, 'xueqiu': 0, 'eastmoney': 0}
            
            # 检查雪球
            for df in [xq_deal, xq_follow, xq_tweet]:
                if df is not None and not df.empty:
                    for col in df.columns:
                        if '代码' in str(col):
                            if df[col].astype(str).str.contains(stock).any():
                                stock_heat['xueqiu'] += 1
                            break
            
            # 检查东财
            if em_hot is not None and not em_hot.empty:
                for col in em_hot.columns:
                    if '代码' in str(col):
                        if em_hot[col].astype(str).str.contains(stock).any():
                            stock_heat['eastmoney'] += 1
                        break
            
            xueqiu_count += stock_heat['xueqiu']
            eastmoney_count += stock_heat['eastmoney']
            stock_heat_details.append(stock_heat)
        
        # 计算综合热度
        total_stocks = len(related_stocks) if related_stocks else 1
        xueqiu_presence = xueqiu_count / (total_stocks * 3) * 100  # 3个雪球榜单
        eastmoney_presence = eastmoney_count / total_stocks * 100
        
        heat_score = 0.6 * xueqiu_presence + 0.4 * eastmoney_presence
        
        result = {
            'narrative': narrative_name,
            'heat_score': round(heat_score, 2),
            'xueqiu_presence': round(xueqiu_presence, 2),
            'eastmoney_presence': round(eastmoney_presence, 2),
            'stocks_analyzed': total_stocks,
            'xueqiu_hits': xueqiu_count,
            'eastmoney_hits': eastmoney_count,
            'details': stock_heat_details
        }
        
        logger.info(f"  热度评分: {heat_score:.1f} (雪球:{xueqiu_presence:.1f}%, 东财:{eastmoney_presence:.1f}%)")
        
        return result
    
    # ==================== 获取全部热度数据 ====================
    
    def get_all_hot_data(self) -> Dict:
        """获取所有平台的热度数据"""
        logger.info("=" * 50)
        logger.info("获取全部社交热度数据...")
        logger.info("=" * 50)
        
        result = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'xueqiu_deal': None,
            'xueqiu_follow': None,
            'xueqiu_tweet': None,
            'eastmoney_hot': None,
            'baidu_hot': None,
            'status': {}
        }
        
        # 雪球数据
        result['xueqiu_deal'] = self.get_xueqiu_hot_deal()
        result['status']['xueqiu_deal'] = '[OK]' if result['xueqiu_deal'] is not None and not result['xueqiu_deal'].empty else '[FAIL]'
        
        result['xueqiu_follow'] = self.get_xueqiu_hot_follow()
        result['status']['xueqiu_follow'] = '[OK]' if result['xueqiu_follow'] is not None and not result['xueqiu_follow'].empty else '[FAIL]'
        
        result['xueqiu_tweet'] = self.get_xueqiu_hot_tweet()
        result['status']['xueqiu_tweet'] = '[OK]' if result['xueqiu_tweet'] is not None and not result['xueqiu_tweet'].empty else '[FAIL]'
        
        # 东财数据
        result['eastmoney_hot'] = self.get_eastmoney_hot_rank()
        result['status']['eastmoney_hot'] = '[OK]' if result['eastmoney_hot'] is not None and not result['eastmoney_hot'].empty else '[FAIL]'
        
        # 百度数据
        result['baidu_hot'] = self.get_baidu_hot_search()
        result['status']['baidu_hot'] = '[OK]' if result['baidu_hot'] is not None and not result['baidu_hot'].empty else '[FAIL]'
        
        logger.info("\n数据获取状态:")
        for key, status in result['status'].items():
            logger.info(f"  {key}: {status}")
        
        return result


def test_social_data():
    """测试社交数据获取"""
    print("\n" + "=" * 60)
    print("测试社交热度数据获取")
    print("=" * 60)
    
    fetcher = SocialDataFetcher()
    
    # 获取全部数据
    data = fetcher.get_all_hot_data()
    
    # 展示雪球热门讨论
    print("\n雪球热门讨论 TOP 10:")
    if data['xueqiu_tweet'] is not None and not data['xueqiu_tweet'].empty:
        print(data['xueqiu_tweet'].head(10).to_string())
    
    # 展示东财人气榜
    print("\n东财人气榜 TOP 10:")
    if data['eastmoney_hot'] is not None and not data['eastmoney_hot'].empty:
        print(data['eastmoney_hot'].head(10).to_string())
    
    # 测试叙事热度计算
    print("\n测试叙事热度计算:")
    heat = fetcher.calculate_narrative_heat(
        "AI算力",
        ["688256", "688041", "603019"]  # 寒武纪、海光信息、中科曙光
    )
    print(f"  叙事: {heat['narrative']}")
    print(f"  综合热度: {heat['heat_score']}")
    print(f"  雪球曝光: {heat['xueqiu_presence']}%")
    print(f"  东财曝光: {heat['eastmoney_presence']}%")


if __name__ == "__main__":
    test_social_data()
