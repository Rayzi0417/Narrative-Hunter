# -*- coding: utf-8 -*-
"""
数据汇总中心
============
整合所有数据源，提供统一的数据获取接口

数据源:
1. A股特色数据 (ashare_data_fetcher.py)
   - 涨停/炸板统计
   - 连板高度
   
2. 龙虎榜数据 (lhb_data_fetcher.py)
   - 拉萨系占比
   - 知名游资动向
   
3. 社交热度数据 (social_data_fetcher.py)
   - 雪球热门讨论/关注/成交
   - 东财人气榜
   - 百度热搜
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

from datetime import datetime
from typing import Dict, List
import logging

from src.ashare_data_fetcher import AShareDataFetcher
from src.lhb_data_fetcher import LHBDataFetcher
from src.social_data_fetcher import SocialDataFetcher

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class DataHub:
    """数据汇总中心"""
    
    def __init__(self):
        self.ashare_fetcher = AShareDataFetcher()
        self.lhb_fetcher = LHBDataFetcher()
        self.social_fetcher = SocialDataFetcher()
        
        self.cache = {}
        self.status = {}
    
    def get_all_market_metrics(self) -> Dict:
        """
        获取所有市场指标
        
        返回综合的市场数据，用于:
        - 市场周期判断
        - 风控检查
        - NIS/EDI计算
        """
        logger.info("\n" + "=" * 60)
        logger.info("DataHub: 获取所有市场指标")
        logger.info("=" * 60)
        
        result = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': {}
        }
        
        # 1. A股特色数据
        logger.info("\n[1/3] A股特色数据...")
        try:
            ashare_metrics = self.ashare_fetcher.get_all_ashare_metrics()
            result['limit_up_count'] = ashare_metrics.get('limit_up_count', 0)
            result['ban_count'] = ashare_metrics.get('ban_count', 0)
            result['ban_rate'] = ashare_metrics.get('ban_rate', 0.25)
            result['max_consecutive_limit'] = ashare_metrics.get('max_consecutive_limit', 0)
            result['status']['ashare'] = '[OK]'
        except Exception as e:
            logger.warning(f"A股数据获取失败: {e}")
            result['limit_up_count'] = 0
            result['ban_rate'] = 0.25
            result['max_consecutive_limit'] = 0
            result['status']['ashare'] = f'[FAIL] {str(e)[:30]}'
        
        # 2. 龙虎榜数据
        logger.info("\n[2/3] 龙虎榜数据...")
        try:
            lhb_analysis = self.lhb_fetcher.analyze_lhb()
            result['lhasa_ratio'] = lhb_analysis['lhasa']['lhasa_ratio']
            result['lhasa_signal'] = lhb_analysis['lhasa']['signal']
            result['trader_signal'] = lhb_analysis['famous_traders']['signal']
            result['traders_found'] = lhb_analysis['famous_traders']['traders']
            result['risk_level'] = lhb_analysis['risk_level']
            result['status']['lhb'] = '[OK]'
        except Exception as e:
            logger.warning(f"龙虎榜数据获取失败: {e}")
            result['lhasa_ratio'] = 0.15
            result['lhasa_signal'] = '数据获取失败'
            result['trader_signal'] = '无数据'
            result['traders_found'] = {}
            result['risk_level'] = 'unknown'
            result['status']['lhb'] = f'[FAIL] {str(e)[:30]}'
        
        # 3. 社交热度数据
        logger.info("\n[3/3] 社交热度数据...")
        try:
            social_data = self.social_fetcher.get_all_hot_data()
            
            result['xueqiu_deal_count'] = len(social_data['xueqiu_deal']) if social_data['xueqiu_deal'] is not None else 0
            result['xueqiu_follow_count'] = len(social_data['xueqiu_follow']) if social_data['xueqiu_follow'] is not None else 0
            result['xueqiu_tweet_count'] = len(social_data['xueqiu_tweet']) if social_data['xueqiu_tweet'] is not None else 0
            result['eastmoney_hot_count'] = len(social_data['eastmoney_hot']) if social_data['eastmoney_hot'] is not None else 0
            
            result['status']['social'] = '[OK]'
            
            # 获取雪球热门讨论 TOP 10
            if social_data['xueqiu_tweet'] is not None and not social_data['xueqiu_tweet'].empty:
                result['xueqiu_top10'] = social_data['xueqiu_tweet'].head(10).to_dict('records')
            else:
                result['xueqiu_top10'] = []
                
        except Exception as e:
            logger.warning(f"社交热度数据获取失败: {e}")
            result['xueqiu_deal_count'] = 0
            result['xueqiu_follow_count'] = 0
            result['xueqiu_tweet_count'] = 0
            result['eastmoney_hot_count'] = 0
            result['xueqiu_top10'] = []
            result['status']['social'] = f'[FAIL] {str(e)[:30]}'
        
        # 缓存结果
        self.cache['market_metrics'] = result
        self.status = result['status']
        
        # 打印汇总
        logger.info("\n" + "=" * 60)
        logger.info("数据获取汇总")
        logger.info("=" * 60)
        logger.info(f"  涨停家数: {result.get('limit_up_count', 0)}")
        logger.info(f"  炸板率: {result.get('ban_rate', 0)*100:.1f}%")
        logger.info(f"  连板高度: {result.get('max_consecutive_limit', 0)}")
        logger.info(f"  拉萨系占比: {result.get('lhasa_ratio', 0)*100:.2f}% ({result.get('lhasa_signal', '')})")
        logger.info(f"  游资信号: {result.get('trader_signal', '')}")
        logger.info(f"  风险等级: {result.get('risk_level', '')}")
        logger.info(f"  雪球数据: {result.get('xueqiu_tweet_count', 0)} 条讨论")
        logger.info(f"  东财人气榜: {result.get('eastmoney_hot_count', 0)} 只股票")
        logger.info("=" * 60)
        
        return result
    
    def get_narrative_heat(self, narrative_name: str, stock_codes: List[str]) -> Dict:
        """
        获取特定叙事的热度数据
        
        用于计算 NIS (叙事强度评分)
        """
        return self.social_fetcher.calculate_narrative_heat(narrative_name, stock_codes)
    
    def get_stock_social_heat(self, stock_code: str) -> Dict:
        """
        获取特定股票的社交热度
        """
        return self.social_fetcher.get_xueqiu_comprehensive(stock_code)
    
    def get_data_status_report(self) -> str:
        """
        生成数据状态报告
        """
        report = []
        report.append("=" * 50)
        report.append("数据源状态报告")
        report.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 50)
        
        report.append("\n[可用数据源]")
        report.append("  ✅ 雪球热门成交 (stock_hot_deal_xq)")
        report.append("  ✅ 雪球热门关注 (stock_hot_follow_xq)")
        report.append("  ✅ 雪球热门讨论 (stock_hot_tweet_xq)")
        report.append("  ✅ 东方财富人气榜 (stock_hot_rank_em)")
        report.append("  ✅ 百度股市通热搜 (stock_hot_search_baidu)")
        report.append("  ✅ 龙虎榜活跃营业部 (stock_lhb_hyyyb_em)")
        report.append("  ✅ 涨停板统计 (stock_zt_pool_em)")
        
        report.append("\n[暂不可用]")
        report.append("  ❌ 百度指数 (需要cookie认证)")
        report.append("  ❌ 微信指数 (需要登录)")
        report.append("  ❌ 抖音指数 (无公开API)")
        report.append("  ❌ 微博指数 (API已变更)")
        
        report.append("\n[当前状态]")
        for key, status in self.status.items():
            report.append(f"  {key}: {status}")
        
        return "\n".join(report)


def test_data_hub():
    """测试数据中心"""
    print("\n" + "=" * 60)
    print("测试数据汇总中心")
    print("=" * 60)
    
    hub = DataHub()
    
    # 获取所有市场指标
    metrics = hub.get_all_market_metrics()
    
    # 打印数据状态报告
    print("\n" + hub.get_data_status_report())
    
    # 测试叙事热度
    print("\n测试叙事热度计算:")
    heat = hub.get_narrative_heat("AI算力", ["688256", "688041"])
    print(f"  AI算力热度: {heat.get('heat_score', 0)}")


if __name__ == "__main__":
    test_data_hub()
