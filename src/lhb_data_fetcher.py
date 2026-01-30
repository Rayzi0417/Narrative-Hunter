# -*- coding: utf-8 -*-
"""
龙虎榜数据获取模块
==================
获取龙虎榜席位数据，识别拉萨系和知名游资

功能:
1. 获取龙虎榜活跃营业部
2. 识别拉萨系席位（散户指标）
3. 识别知名游资席位
4. 计算拉萨系占比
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
from typing import Dict, List, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


# ==================== 席位名单 ====================

# 拉萨系席位（东方财富在拉萨的营业部，散户聚集地）
LHASA_SEATS = [
    "东方财富证券股份有限公司拉萨团结路第二证券营业部",
    "东方财富证券股份有限公司拉萨东环路第二证券营业部",
    "东方财富证券股份有限公司拉萨东环路第一证券营业部",
    "东方财富证券股份有限公司拉萨团结路第一证券营业部",
    "东方财富证券股份有限公司拉萨金珠西路证券营业部",
    "东方财富证券股份有限公司拉萨仙足岛环岛南路证券营业部",
    "东方财富证券股份有限公司拉萨北京中路证券营业部",
    # 简称匹配
    "拉萨团结路",
    "拉萨东环路",
    "拉萨金珠西路",
    "拉萨仙足岛",
    "拉萨北京中路",
]

# 知名游资席位
FAMOUS_TRADERS = {
    "章盟主": [
        "国泰君安证券股份有限公司上海江苏路证券营业部",
        "上海江苏路"
    ],
    "方新侠": [
        "中信证券股份有限公司杭州延安路证券营业部",
        "杭州延安路"
    ],
    "炒股养家": [
        "华鑫证券有限责任公司上海红宝石路证券营业部",
        "上海红宝石路"
    ],
    "赵老哥": [
        "银河证券股份有限公司绍兴证券营业部",
        "绍兴"
    ],
    "欢乐海岸": [
        "中信证券股份有限公司深圳前海自贸区分公司",
        "深圳前海自贸区"
    ],
    "金田路": [
        "国盛证券有限责任公司深圳金田路证券营业部",
        "深圳金田路"
    ],
    "佛山无影脚": [
        "国信证券股份有限公司佛山季华六路证券营业部",
        "佛山季华六路"
    ],
    "小鳄鱼": [
        "华泰证券股份有限公司深圳益田路荣超商务中心证券营业部",
        "深圳益田路荣超"
    ],
    "量化席位(危险)": [
        "华鑫证券有限责任公司上海分公司",
        "华鑫上海分公司"
    ],
}


class LHBDataFetcher:
    """龙虎榜数据获取器"""
    
    def __init__(self):
        self.cache = {}
    
    # ==================== 获取龙虎榜数据 ====================
    
    def get_lhb_detail(self, date: str = None) -> pd.DataFrame:
        """
        获取龙虎榜明细
        
        返回每只上榜股票的买卖情况
        """
        if date is None:
            # 尝试最近几个交易日
            for i in range(1, 8):
                test_date = (datetime.now() - timedelta(days=i)).strftime('%Y%m%d')
                try:
                    df = ak.stock_lhb_detail_em(start_date=test_date, end_date=test_date)
                    if df is not None and not df.empty:
                        logger.info(f"获取龙虎榜明细 ({test_date}): {len(df)} 条记录")
                        return df
                except:
                    continue
            return pd.DataFrame()
        else:
            try:
                df = ak.stock_lhb_detail_em(start_date=date, end_date=date)
                return df if df is not None else pd.DataFrame()
            except Exception as e:
                logger.warning(f"获取龙虎榜明细失败: {e}")
                return pd.DataFrame()
    
    def get_active_seats(self, date: str = None) -> pd.DataFrame:
        """
        获取活跃营业部排名
        
        这是识别拉萨系和知名游资的核心数据
        """
        if date is None:
            # 尝试最近几个交易日
            for i in range(1, 8):
                test_date = (datetime.now() - timedelta(days=i)).strftime('%Y%m%d')
                try:
                    df = ak.stock_lhb_hyyyb_em(start_date=test_date, end_date=test_date)
                    if df is not None and not df.empty:
                        logger.info(f"获取活跃营业部 ({test_date}): {len(df)} 条记录")
                        return df
                except:
                    continue
            return pd.DataFrame()
        else:
            try:
                df = ak.stock_lhb_hyyyb_em(start_date=date, end_date=date)
                return df if df is not None else pd.DataFrame()
            except Exception as e:
                logger.warning(f"获取活跃营业部失败: {e}")
                return pd.DataFrame()
    
    def get_stock_lhb_detail(self, stock_code: str) -> pd.DataFrame:
        """
        获取个股龙虎榜历史
        """
        try:
            df = ak.stock_lhb_stock_statistic_em()
            if df is not None and not df.empty:
                # 筛选特定股票
                for col in df.columns:
                    if '代码' in str(col):
                        mask = df[col].astype(str).str.contains(stock_code)
                        return df[mask]
            return pd.DataFrame()
        except Exception as e:
            logger.warning(f"获取个股龙虎榜失败: {e}")
            return pd.DataFrame()
    
    # ==================== 拉萨系识别 ====================
    
    def identify_lhasa_seats(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
        """
        识别拉萨系席位
        
        返回:
        - 拉萨系席位数据
        - 统计信息
        """
        if df is None or df.empty:
            return pd.DataFrame(), {'count': 0, 'buy_amount': 0}
        
        # 查找营业部名称列
        seat_col = None
        for col in df.columns:
            if '营业部' in str(col) and '名' in str(col):
                seat_col = col
                break
        
        if seat_col is None:
            return pd.DataFrame(), {'count': 0, 'buy_amount': 0}
        
        # 查找买入金额列
        buy_col = None
        for col in df.columns:
            if '买入' in str(col) and '金额' in str(col):
                buy_col = col
                break
        
        # 识别拉萨系
        lhasa_mask = df[seat_col].astype(str).apply(
            lambda x: any(lhasa in x for lhasa in LHASA_SEATS)
        )
        
        lhasa_df = df[lhasa_mask].copy()
        
        # 统计
        stats = {
            'count': len(lhasa_df),
            'buy_amount': lhasa_df[buy_col].sum() if buy_col and not lhasa_df.empty else 0,
            'seats': lhasa_df[seat_col].tolist() if not lhasa_df.empty else []
        }
        
        return lhasa_df, stats
    
    def calculate_lhasa_ratio(self, date: str = None) -> Dict:
        """
        计算拉萨系占比
        
        公式: 拉萨系买入金额 / 龙虎榜总买入金额
        
        信号阈值:
        - > 40%: 散户大量接盘，行情接近尾声
        - 20%-40%: 散户开始入场，注意风险
        - < 20%: 散户参与度低，行情可能持续
        """
        logger.info("计算拉萨系占比...")
        
        df = self.get_active_seats(date)
        
        if df is None or df.empty:
            return {
                'lhasa_ratio': 0.15,  # 默认值
                'status': '[FAIL] 无数据',
                'signal': '数据获取失败'
            }
        
        # 识别拉萨系
        lhasa_df, lhasa_stats = self.identify_lhasa_seats(df)
        
        # 计算总买入金额
        buy_col = None
        for col in df.columns:
            if '买入' in str(col) and ('总' in str(col) or '金额' in str(col)):
                buy_col = col
                break
        
        if buy_col is None:
            return {
                'lhasa_ratio': 0.15,
                'status': '[FAIL] 无买入金额列',
                'signal': '数据格式异常'
            }
        
        total_buy = df[buy_col].sum()
        lhasa_buy = lhasa_stats['buy_amount']
        
        ratio = lhasa_buy / total_buy if total_buy > 0 else 0
        
        # 确定信号
        if ratio > 0.4:
            signal = '散户大量接盘，行情接近尾声'
        elif ratio > 0.2:
            signal = '散户开始入场，注意风险'
        else:
            signal = '散户参与度低，行情可能持续'
        
        result = {
            'lhasa_ratio': round(ratio, 4),
            'lhasa_buy': round(lhasa_buy / 1e8, 2),  # 亿元
            'total_buy': round(total_buy / 1e8, 2),  # 亿元
            'lhasa_count': lhasa_stats['count'],
            'signal': signal,
            'status': '[OK]'
        }
        
        logger.info(f"  拉萨系占比: {ratio*100:.2f}% ({signal})")
        
        return result
    
    # ==================== 知名游资识别 ====================
    
    def identify_famous_traders(self, df: pd.DataFrame) -> Dict:
        """
        识别知名游资
        
        返回:
        - 各游资的买卖情况
        - 游资综合信号
        """
        if df is None or df.empty:
            return {'traders': {}, 'signal': '无数据'}
        
        # 查找营业部名称列
        seat_col = None
        for col in df.columns:
            if '营业部' in str(col) and '名' in str(col):
                seat_col = col
                break
        
        if seat_col is None:
            return {'traders': {}, 'signal': '无席位列'}
        
        # 查找买卖金额列
        buy_col = sell_col = None
        for col in df.columns:
            if '买入' in str(col) and ('总' in str(col) or '金额' in str(col)):
                buy_col = col
            if '卖出' in str(col) and ('总' in str(col) or '金额' in str(col)):
                sell_col = col
        
        # 识别各游资
        traders_found = {}
        
        for trader_name, seat_patterns in FAMOUS_TRADERS.items():
            mask = df[seat_col].astype(str).apply(
                lambda x: any(pattern in x for pattern in seat_patterns)
            )
            
            if mask.any():
                trader_df = df[mask]
                buy_amount = trader_df[buy_col].sum() if buy_col else 0
                sell_amount = trader_df[sell_col].sum() if sell_col else 0
                
                traders_found[trader_name] = {
                    'buy': round(buy_amount / 1e8, 2),  # 亿元
                    'sell': round(sell_amount / 1e8, 2),
                    'net': round((buy_amount - sell_amount) / 1e8, 2),
                    'seats': trader_df[seat_col].tolist(),
                    'stocks': trader_df['买入股票'].tolist() if '买入股票' in trader_df.columns else []
                }
        
        # 综合信号
        if not traders_found:
            signal = '今日无知名游资上榜'
        else:
            net_buy_traders = [t for t, v in traders_found.items() if v['net'] > 0]
            net_sell_traders = [t for t, v in traders_found.items() if v['net'] < 0]
            
            if len(net_buy_traders) > len(net_sell_traders):
                signal = f'游资看多: {", ".join(net_buy_traders[:3])}'
            elif len(net_sell_traders) > len(net_buy_traders):
                signal = f'游资看空: {", ".join(net_sell_traders[:3])}'
            else:
                signal = '游资分歧'
        
        result = {
            'traders': traders_found,
            'signal': signal,
            'count': len(traders_found)
        }
        
        logger.info(f"  发现 {len(traders_found)} 位知名游资上榜")
        for name, data in traders_found.items():
            logger.info(f"    {name}: 买入{data['buy']}亿, 卖出{data['sell']}亿, 净买{data['net']}亿")
        
        return result
    
    # ==================== 综合分析 ====================
    
    def analyze_lhb(self, date: str = None) -> Dict:
        """
        龙虎榜综合分析
        
        返回:
        - lhasa_ratio: 拉萨系占比
        - famous_traders: 知名游资动向
        - risk_signal: 风险信号
        """
        logger.info("=" * 50)
        logger.info("龙虎榜综合分析")
        logger.info("=" * 50)
        
        # 获取数据
        df = self.get_active_seats(date)
        
        # 拉萨系分析
        lhasa_result = self.calculate_lhasa_ratio(date)
        
        # 知名游资分析
        traders_result = self.identify_famous_traders(df)
        
        # 综合风险信号
        risk_level = 'low'
        risk_reasons = []
        
        if lhasa_result['lhasa_ratio'] > 0.4:
            risk_level = 'high'
            risk_reasons.append('拉萨系占比过高')
        elif lhasa_result['lhasa_ratio'] > 0.2:
            risk_level = 'medium'
            risk_reasons.append('拉萨系开始入场')
        
        if '量化席位(危险)' in traders_result['traders']:
            if traders_result['traders']['量化席位(危险)']['buy'] > 0:
                risk_level = 'high'
                risk_reasons.append('量化席位买入')
        
        result = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'lhasa': lhasa_result,
            'famous_traders': traders_result,
            'risk_level': risk_level,
            'risk_reasons': risk_reasons,
            'summary': {
                'lhasa_ratio': lhasa_result['lhasa_ratio'],
                'lhasa_signal': lhasa_result['signal'],
                'traders_signal': traders_result['signal'],
                'risk': f'{risk_level} ({", ".join(risk_reasons)})' if risk_reasons else risk_level
            }
        }
        
        logger.info("\n综合风险评估:")
        logger.info(f"  风险等级: {risk_level}")
        if risk_reasons:
            logger.info(f"  风险原因: {', '.join(risk_reasons)}")
        
        return result


def test_lhb():
    """测试龙虎榜数据获取"""
    print("\n" + "=" * 60)
    print("测试龙虎榜数据获取")
    print("=" * 60)
    
    fetcher = LHBDataFetcher()
    
    # 综合分析
    result = fetcher.analyze_lhb()
    
    print("\n汇总:")
    print(f"  拉萨系占比: {result['lhasa']['lhasa_ratio']*100:.2f}%")
    print(f"  拉萨系信号: {result['lhasa']['signal']}")
    print(f"  游资信号: {result['famous_traders']['signal']}")
    print(f"  风险等级: {result['risk_level']}")


if __name__ == "__main__":
    test_lhb()
