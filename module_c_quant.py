"""
Module C: The Quant (技术验证模块) v2.0
使用 Tushare 日线数据计算真正的技术指标

技术验证逻辑：
1. MA验证：Price > MA20 > MA250（趋势向上）
2. RPS计算：板块内相对强度排名
3. 量价配合：成交量放大验证

Author: Narrative Hunter System
Version: 2.0 - 使用 Tushare 日线数据
"""

import network_config

import sys
import io
import tushare as ts
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

# UTF-8 输出
def _safe_utf8_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except:
            pass

_safe_utf8_stdout()

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ==================== Tushare 配置 ====================

TUSHARE_TOKEN = "5ad22032fe76d18a463766742275d07b399fe5b7988a2420891fa045"
ts.set_token(TUSHARE_TOKEN)
pro = ts.pro_api()

# ==================== 数据结构 ====================

@dataclass
class ValidationResult:
    """技术验证结果"""
    stock_code: str
    stock_name: str
    is_buy: bool
    score: int                    # 0-100 综合评分
    reason: str                   # 判断理由
    call_auction: Dict            # 竞价因子详情
    ignition: Dict                # 点火信号详情
    structure: Dict               # 技术结构详情


# ==================== 数据获取 ====================

_daily_cache = {}

def get_stock_daily(stock_code: str, days: int = 300) -> pd.DataFrame:
    """
    获取股票日线数据（带缓存）
    
    Args:
        stock_code: 6位股票代码
        days: 获取天数
    
    Returns:
        日线 DataFrame
    """
    # 检查缓存
    cache_key = f"{stock_code}_{days}"
    if cache_key in _daily_cache:
        return _daily_cache[cache_key]
    
    try:
        # 转换为 Tushare 格式
        code_6 = stock_code[-6:] if len(stock_code) > 6 else stock_code
        
        # 判断交易所
        if code_6.startswith('6'):
            ts_code = f"{code_6}.SH"
        else:
            ts_code = f"{code_6}.SZ"
        
        # 计算日期范围
        end_date = datetime.now().strftime('%Y%m%d')
        start_date = (datetime.now() - timedelta(days=days)).strftime('%Y%m%d')
        
        # 获取数据
        df = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        
        if df is not None and not df.empty:
            # 按日期排序（从旧到新）
            df = df.sort_values('trade_date').reset_index(drop=True)
            _daily_cache[cache_key] = df
            return df
        
    except Exception as e:
        logger.warning(f"获取 {stock_code} 日线数据失败: {e}")
    
    return pd.DataFrame()


# ==================== 技术指标计算 ====================

def calculate_ma(df: pd.DataFrame, period: int) -> float:
    """计算移动平均线"""
    if df.empty or len(df) < period:
        return 0.0
    return df['close'].tail(period).mean()


def check_technical_structure(stock_code: str, stock_name: str = "") -> Dict:
    """
    K线技术结构验证
    
    检查：
    - Price > MA20（短期趋势向上）
    - Price > MA250（长期趋势向上）
    - MA20 > MA250（均线多头排列）
    - 20日涨幅
    
    Args:
        stock_code: 股票代码
        stock_name: 股票名称
    
    Returns:
        技术结构分析结果
    """
    result = {
        'stock_code': stock_code,
        'stock_name': stock_name,
        'signal': 'UNKNOWN',
        'price': 0.0,
        'ma20': 0.0,
        'ma60': 0.0,
        'ma250': 0.0,
        'above_ma20': False,
        'above_ma250': False,
        'ma_bullish': False,  # 均线多头
        'change_20d': 0.0,    # 20日涨幅
        'score': 0,
    }
    
    try:
        df = get_stock_daily(stock_code, days=300)
        
        if df.empty or len(df) < 20:
            result['signal'] = 'DATA_NOT_ENOUGH'
            return result
        
        # 当前价格
        current_price = float(df.iloc[-1]['close'])
        result['price'] = current_price
        
        # 计算均线
        ma20 = calculate_ma(df, 20)
        ma60 = calculate_ma(df, 60)
        ma250 = calculate_ma(df, 250) if len(df) >= 250 else calculate_ma(df, len(df))
        
        result['ma20'] = round(ma20, 2)
        result['ma60'] = round(ma60, 2)
        result['ma250'] = round(ma250, 2)
        
        # 判断趋势
        result['above_ma20'] = current_price > ma20
        result['above_ma250'] = current_price > ma250
        result['ma_bullish'] = ma20 > ma60 > ma250 if ma60 > 0 and ma250 > 0 else False
        
        # 20日涨幅
        if len(df) >= 20:
            price_20d_ago = float(df.iloc[-20]['close'])
            result['change_20d'] = round((current_price - price_20d_ago) / price_20d_ago * 100, 2)
        
        # 评分
        score = 0
        signals = []
        
        if result['above_ma20']:
            score += 25
            signals.append('站上MA20')
        
        if result['above_ma250']:
            score += 25
            signals.append('站上MA250')
        
        if result['ma_bullish']:
            score += 20
            signals.append('均线多头')
        
        # 20日涨幅加分（不要涨太多）
        change_20d = result['change_20d']
        if 5 <= change_20d <= 30:
            score += 15
            signals.append(f'20日涨{change_20d:.1f}%')
        elif 0 < change_20d < 5:
            score += 10
        elif change_20d > 30:
            score -= 10  # 涨太多扣分
            signals.append('涨幅过大')
        
        result['score'] = max(0, min(100, score))
        result['signal'] = ' + '.join(signals) if signals else 'NEUTRAL'
        
        logger.info(f"  技术结构: {result['signal']}, 价格{current_price}, MA20={ma20:.2f}")
        
    except Exception as e:
        logger.error(f"  技术结构检测失败: {e}")
        result['signal'] = 'ERROR'
        result['error'] = str(e)
    
    return result


def get_call_auction_strength(stock_code: str) -> Dict:
    """
    竞价因子分析（使用日线数据模拟）
    
    逻辑：
    - 今日高开幅度
    - 量比（今日成交量 / 5日平均）
    """
    result = {
        'stock_code': stock_code,
        'signal': 'UNKNOWN',
        'gap_percent': 0.0,
        'volume_ratio': 1.0,
        'is_strong_open': False,
        'score': 0,
    }
    
    try:
        df = get_stock_daily(stock_code, days=30)
        
        if df.empty or len(df) < 5:
            result['signal'] = 'DATA_NOT_ENOUGH'
            return result
        
        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        
        # 高开幅度
        open_price = float(today['open'])
        pre_close = float(yesterday['close'])
        gap_percent = (open_price - pre_close) / pre_close * 100
        result['gap_percent'] = round(gap_percent, 2)
        
        # 量比
        today_vol = float(today['vol'])
        avg_vol_5d = df.tail(6).head(5)['vol'].mean()  # 前5日平均
        volume_ratio = today_vol / avg_vol_5d if avg_vol_5d > 0 else 1.0
        result['volume_ratio'] = round(volume_ratio, 2)
        
        # 判断
        if gap_percent > 3 and volume_ratio > 1.5:
            result['signal'] = 'STRONG_OPEN'
            result['is_strong_open'] = True
            result['score'] = min(100, int(gap_percent * 10 + volume_ratio * 10))
        elif gap_percent > 1.5 and volume_ratio > 1.2:
            result['signal'] = 'MODERATE_OPEN'
            result['score'] = int(gap_percent * 8 + volume_ratio * 8)
        elif gap_percent < -2:
            result['signal'] = 'WEAK_OPEN'
            result['score'] = 0
        else:
            result['signal'] = 'NEUTRAL'
            result['score'] = 30
        
        logger.info(f"  竞价因子: 高开{gap_percent:.2f}%, 量比{volume_ratio:.2f}")
        
    except Exception as e:
        logger.error(f"  竞价因子分析失败: {e}")
        result['signal'] = 'ERROR'
    
    return result


def detect_intraday_ignition(stock_code: str) -> Dict:
    """
    盘中点火检测（使用日线涨幅模拟）
    """
    result = {
        'stock_code': stock_code,
        'signal': 'UNKNOWN',
        'is_ignition': False,
        'change_pct': 0.0,
        'score': 0,
    }
    
    try:
        df = get_stock_daily(stock_code, days=10)
        
        if df.empty:
            result['signal'] = 'DATA_NOT_FOUND'
            return result
        
        today = df.iloc[-1]
        change_pct = float(today['pct_chg'])
        result['change_pct'] = round(change_pct, 2)
        
        if change_pct >= 5:
            result['signal'] = 'IGNITION_DETECTED'
            result['is_ignition'] = True
            result['score'] = min(100, int(change_pct * 10))
        elif change_pct >= 3:
            result['signal'] = 'POTENTIAL_IGNITION'
            result['score'] = int(change_pct * 8)
        else:
            result['signal'] = 'NO_IGNITION'
            result['score'] = max(0, int(change_pct * 5))
        
        logger.info(f"  点火信号: 涨幅{change_pct:.2f}%")
        
    except Exception as e:
        logger.error(f"  点火检测失败: {e}")
        result['signal'] = 'ERROR'
    
    return result


# ==================== 综合验证 ====================

def validate_stock(stock_code: str, stock_name: str = "", sector_stocks: List[str] = None) -> ValidationResult:
    """
    综合技术验证
    
    Args:
        stock_code: 股票代码
        stock_name: 股票名称
        sector_stocks: 板块内股票列表（用于RPS计算）
    
    Returns:
        ValidationResult 验证结果
    """
    logger.info(f"\n{'='*50}")
    logger.info(f"综合验证: {stock_code} {stock_name}")
    logger.info(f"{'='*50}")
    
    # 执行各项检测
    call_auction = get_call_auction_strength(stock_code)
    ignition = detect_intraday_ignition(stock_code)
    structure = check_technical_structure(stock_code, stock_name)
    
    # 计算综合分数（技术结构权重最高）
    total_score = int(
        call_auction.get('score', 0) * 0.2 +
        ignition.get('score', 0) * 0.2 +
        structure.get('score', 0) * 0.6  # 技术结构权重高
    )
    
    # 判断是否买入
    is_buy = False
    reasons = []
    
    # 必要条件：站上 MA20
    if not structure.get('above_ma20'):
        reason = "未站上MA20"
        is_buy = False
    elif total_score >= 60:
        is_buy = True
        if structure.get('above_ma20'):
            reasons.append("站上MA20")
        if structure.get('above_ma250'):
            reasons.append("站上MA250")
        if structure.get('ma_bullish'):
            reasons.append("均线多头")
        if call_auction.get('is_strong_open'):
            reasons.append("强势高开")
        if ignition.get('is_ignition'):
            reasons.append("放量上涨")
        reason = " + ".join(reasons) if reasons else "综合得分高"
    elif total_score >= 40:
        is_buy = False
        reason = "观望：信号不够强烈"
    else:
        is_buy = False
        reason = "暂不介入"
    
    logger.info(f"\n综合得分: {total_score}/100")
    logger.info(f"买入建议: {'是' if is_buy else '否'}")
    logger.info(f"理由: {reason}")
    
    return ValidationResult(
        stock_code=stock_code,
        stock_name=stock_name,
        is_buy=is_buy,
        score=total_score,
        reason=reason,
        call_auction=call_auction,
        ignition=ignition,
        structure=structure
    )


# ==================== 板块 RPS 计算 ====================

def calculate_sector_rps(stock_codes: List[str], stock_names: List[str] = None) -> Dict[str, Dict]:
    """
    计算板块内相对强度排名 (RPS)
    
    Args:
        stock_codes: 股票代码列表
        stock_names: 股票名称列表
    
    Returns:
        各股票的 RPS 信息
    """
    if not stock_codes:
        return {}
    
    stock_names = stock_names or [''] * len(stock_codes)
    
    # 获取所有股票的 20 日涨幅
    changes = []
    for code, name in zip(stock_codes, stock_names):
        try:
            df = get_stock_daily(code, days=30)
            if len(df) >= 20:
                price_now = float(df.iloc[-1]['close'])
                price_20d = float(df.iloc[-20]['close'])
                change_20d = (price_now - price_20d) / price_20d * 100
            else:
                change_20d = 0
        except:
            change_20d = 0
        
        changes.append({
            'code': code,
            'name': name,
            'change_20d': change_20d
        })
    
    # 排序
    changes.sort(key=lambda x: x['change_20d'], reverse=True)
    
    # 计算 RPS
    total = len(changes)
    result = {}
    for rank, item in enumerate(changes, 1):
        rps = int((1 - rank / total) * 100) if total > 1 else 50
        result[item['code']] = {
            'rank': rank,
            'rps': rps,
            'change_20d': round(item['change_20d'], 2),
            'name': item['name'],
            'is_leader': rank <= 3,  # Top 3 是龙头
        }
    
    return result


# ==================== 测试 ====================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("Module C 技术验证测试 (v2.0 - Tushare)")
    print("="*60)
    
    # 测试几只热门股票
    test_stocks = [
        ('600519', '贵州茅台'),
        ('000001', '平安银行'),
        ('601212', '白银有色'),
    ]
    
    for code, name in test_stocks:
        result = validate_stock(code, name)
        print(f"\n{result.stock_code} {result.stock_name}")
        print(f"  综合得分: {result.score}")
        print(f"  技术结构: MA20={result.structure.get('ma20')}, 站上={result.structure.get('above_ma20')}")
        print(f"  20日涨幅: {result.structure.get('change_20d')}%")
        print(f"  买入: {result.is_buy}")
        print(f"  理由: {result.reason}")
