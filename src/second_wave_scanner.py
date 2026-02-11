# -*- coding: utf-8 -*-
"""
龙回头/第二波扫描器
====================
识别调整充分后可能启动第二波行情的前龙头标的

核心逻辑 (Gemini SIRS-V 模型):
1. VCP (波动率收缩模式): 调整波次≥3, 每波幅度递减
2. 地量确认: 成交量萎缩至高峰的25%(大盘股)或15%(小盘题材股)
3. 支撑位确认: 股价站稳MA20/MA60
4. 再感染触发: 倍量突破(>休眠均量×2) + 语义再激活

双意见模式:
- Gemini(积极): 休眠期是主线题材蓄势的关键窗口
- Kimi(保守): 退潮/混沌期风险较高, 叙事破裂往往快速且不可逆

输出: 每只前龙头的第二波信号评级 (Strong Buy / Buy / Watch / Avoid)
"""

import sys
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import akshare as ak
import pandas as pd
import numpy as np

from data_cache import get_cache

logger = logging.getLogger(__name__)


# ==================== 数据结构 ====================

@dataclass
class VCPResult:
    """VCP波动率收缩模式检测结果"""
    is_complete: bool = False           # VCP是否完成
    wave_count: int = 0                 # 调整波次
    wave_amplitudes: List[float] = field(default_factory=list)  # 每波幅度(%)
    is_decreasing: bool = False         # 幅度是否递减
    contraction_ratio: float = 0.0      # 收缩比 (最后一波/第一波)
    days_since_peak: int = 0            # 距离高点天数
    
    @property
    def score(self) -> float:
        """VCP评分 (0-100)"""
        s = 0
        if self.wave_count >= 3:
            s += 30
        elif self.wave_count >= 2:
            s += 15
        if self.is_decreasing:
            s += 30
        if self.contraction_ratio > 0 and self.contraction_ratio < 0.5:
            s += 20
        if 10 <= self.days_since_peak <= 30:
            s += 20
        elif 5 <= self.days_since_peak < 10:
            s += 10
        return min(s, 100)


@dataclass
class GroundVolumeResult:
    """地量检测结果"""
    is_ground_volume: bool = False      # 是否达到地量
    peak_volume: float = 0.0            # 峰值成交量
    current_volume: float = 0.0         # 当前成交量
    shrink_ratio: float = 0.0           # 缩量比 (当前/峰值)
    consecutive_ground_days: int = 0    # 连续地量天数
    threshold: float = 0.25            # 地量阈值
    
    @property
    def score(self) -> float:
        """地量评分 (0-100)"""
        s = 0
        if self.is_ground_volume:
            s += 40
        if self.consecutive_ground_days >= 3:
            s += 30
        elif self.consecutive_ground_days >= 2:
            s += 15
        if 0 < self.shrink_ratio < 0.15:
            s += 30  # 极致缩量
        elif 0 < self.shrink_ratio < 0.25:
            s += 20
        return min(s, 100)


@dataclass
class SupportResult:
    """支撑位检测结果"""
    above_ma20: bool = False            # 站稳20日均线
    above_ma60: bool = False            # 站稳60日均线
    distance_to_ma20: float = 0.0       # 距MA20偏离度(%)
    distance_to_ma60: float = 0.0       # 距MA60偏离度(%)
    drawdown_from_peak: float = 0.0     # 距高点回撤(%)
    current_price: float = 0.0
    ma20: float = 0.0
    ma60: float = 0.0
    
    @property
    def score(self) -> float:
        """支撑位评分 (0-100)"""
        s = 0
        if self.above_ma20:
            s += 30
        if self.above_ma60:
            s += 20
        # 回撤适中
        if -25 <= self.drawdown_from_peak <= -10:
            s += 30  # 理想回撤区间
        elif -35 <= self.drawdown_from_peak < -10:
            s += 15
        elif self.drawdown_from_peak > -10:
            s += 5   # 回撤不够
        # 接近MA20 (距离<3%)
        if 0 <= self.distance_to_ma20 <= 3:
            s += 20
        return min(s, 100)


@dataclass 
class RestartSignal:
    """再感染触发信号"""
    volume_breakout: bool = False       # 倍量突破
    breakout_ratio: float = 0.0         # 放量倍数
    keyword_spike: bool = False         # 关键词突变
    new_catalyst: str = ""              # 新催化剂
    price_breakout: bool = False        # 价格突破收敛区间
    
    @property
    def score(self) -> float:
        """触发信号评分 (0-100)"""
        s = 0
        if self.volume_breakout:
            s += 40
        if self.keyword_spike:
            s += 30
        if self.price_breakout:
            s += 20
        if self.new_catalyst:
            s += 10
        return min(s, 100)


@dataclass
class SecondWaveCandidate:
    """第二波候选标的"""
    code: str = ""
    name: str = ""
    narrative: str = ""
    
    # 历史龙头信息
    peak_price: float = 0.0             # 第一波最高价
    peak_date: str = ""                 # 第一波最高价日期
    first_wave_gain: float = 0.0        # 第一波涨幅(%)
    max_consecutive: int = 0            # 第一波最大连板数
    
    # 四维检测
    vcp: VCPResult = field(default_factory=VCPResult)
    ground_volume: GroundVolumeResult = field(default_factory=GroundVolumeResult)
    support: SupportResult = field(default_factory=SupportResult)
    restart: RestartSignal = field(default_factory=RestartSignal)
    
    # 综合评分
    total_score: float = 0.0
    
    # 双意见
    gemini_opinion: str = "观望"
    gemini_confidence: float = 0.0
    kimi_opinion: str = "观望"
    kimi_confidence: float = 0.0
    final_recommendation: str = "观望"
    
    def calculate_scores(self):
        """计算综合评分和双意见"""
        # 各维度权重 (Gemini权重)
        vcp_weight = 0.30
        volume_weight = 0.25
        support_weight = 0.20
        restart_weight = 0.25
        
        self.total_score = (
            vcp_weight * self.vcp.score +
            volume_weight * self.ground_volume.score +
            support_weight * self.support.score +
            restart_weight * self.restart.score
        )
        
        # === Gemini 意见 (积极) ===
        self.gemini_confidence = self.total_score / 100
        if self.total_score >= 75:
            self.gemini_opinion = "第二波启动，强烈建议介入"
        elif self.total_score >= 55:
            self.gemini_opinion = "休眠蓄势完成，可左侧潜伏"
        elif self.total_score >= 35:
            self.gemini_opinion = "VCP进行中，持续跟踪"
        else:
            self.gemini_opinion = "条件未满足，继续观察"
        
        # === Kimi 意见 (保守) ===
        # Kimi对退潮/混沌期标的更为警惕
        kimi_discount = 0.7  # Kimi打7折
        kimi_score = self.total_score * kimi_discount
        self.kimi_confidence = kimi_score / 100
        
        if kimi_score >= 65:
            self.kimi_opinion = "可小仓位试探(≤15%)"
        elif kimi_score >= 45:
            self.kimi_opinion = "可观察但不急于建仓"
        else:
            self.kimi_opinion = "叙事可能已破裂，建议回避"
        
        # === 综合建议 ===
        if self.total_score >= 75 and self.restart.volume_breakout:
            self.final_recommendation = "Strong Buy - 第二波确认"
        elif self.total_score >= 55:
            self.final_recommendation = "Buy - 可小仓位介入"
        elif self.total_score >= 40:
            self.final_recommendation = "Watch - 密切跟踪"
        else:
            self.final_recommendation = "Avoid - 条件不足"
    
    def summary(self) -> str:
        return (
            f"{'='*60}\n"
            f"🐉 {self.name}({self.code}) - [{self.narrative}]\n"
            f"{'─'*60}\n"
            f"  第一波: 涨幅{self.first_wave_gain:.1f}% | 最高{self.peak_price:.2f} ({self.peak_date}) | 连板{self.max_consecutive}\n"
            f"  当前价: {self.support.current_price:.2f} | 回撤: {self.support.drawdown_from_peak:.1f}%\n"
            f"{'─'*60}\n"
            f"  📊 VCP波动率收缩:  {self.vcp.score:.0f}分 | 波次={self.vcp.wave_count} 递减={'✅' if self.vcp.is_decreasing else '❌'}\n"
            f"  📉 地量确认:       {self.ground_volume.score:.0f}分 | 缩量比={self.ground_volume.shrink_ratio:.1%} 连续{self.ground_volume.consecutive_ground_days}天\n"
            f"  📐 支撑位:         {self.support.score:.0f}分 | MA20={'✅' if self.support.above_ma20 else '❌'} MA60={'✅' if self.support.above_ma60 else '❌'}\n"
            f"  🔥 触发信号:       {self.restart.score:.0f}分 | 倍量={'✅' if self.restart.volume_breakout else '❌'} 关键词={'✅' if self.restart.keyword_spike else '❌'}\n"
            f"{'─'*60}\n"
            f"  🏆 综合评分: {self.total_score:.1f}/100\n"
            f"  💚 Gemini: {self.gemini_opinion} (信心{self.gemini_confidence:.0%})\n"
            f"  💛 Kimi:   {self.kimi_opinion} (信心{self.kimi_confidence:.0%})\n"
            f"  ➡️  最终建议: {self.final_recommendation}\n"
            f"{'='*60}"
        )


# ==================== 扫描器 ====================

class SecondWaveScanner:
    """
    龙回头/第二波扫描器
    
    扫描流程:
    1. 从缓存/涨停数据中找出近期龙头(过去5-20交易日曾连板≥2)
    2. 获取这些股票的日K线数据
    3. 进行四维检测: VCP + 地量 + 支撑位 + 触发信号
    4. 生成双意见(Gemini积极 vs Kimi保守)
    5. 输出排名后的候选标的
    """
    
    # 配置参数
    LOOKBACK_DAYS = 30        # 回看天数 (寻找前龙头)
    MIN_CONSECUTIVE = 2       # 最低连板数才算龙头
    VCP_MIN_WAVES = 2         # VCP最少波次
    KLINE_DAYS = 60           # K线数据获取天数
    
    # 地量阈值
    GROUND_VOLUME_LARGE_CAP = 0.25   # 大盘股(>500亿)缩量阈值
    GROUND_VOLUME_SMALL_CAP = 0.15   # 小盘题材股缩量阈值
    GROUND_VOLUME_CONSECUTIVE = 3    # 连续地量天数
    
    # 放量突破倍数
    VOLUME_BREAKOUT_RATIO = 2.0
    
    def __init__(self):
        self.cache = get_cache()
        self.trade_date = datetime.now().strftime('%Y%m%d')
    
    # ==================== 1. 寻找前龙头 ====================
    
    def find_former_leaders(self, days_back: int = None) -> List[Dict]:
        """
        从近期涨停数据中找出曾经的龙头股
        
        策略: 过去5-30天内曾连续涨停≥2天的股票
        
        Returns:
            前龙头列表 [{'code', 'name', 'max_consecutive', 'peak_date', 'narrative'}]
        """
        if days_back is None:
            days_back = self.LOOKBACK_DAYS
        
        print("\n🔍 扫描前龙头标的...")
        print(f"  回看范围: 过去{days_back}个交易日")
        
        former_leaders = {}
        
        # 方法1: 从缓存的涨停数据中查找
        for i in range(5, days_back + 1):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y%m%d')
            stocks = self.cache.get_limit_up_stocks(date)
            for s in stocks:
                code = s.get('code', '')
                if not code:
                    continue
                consec = s.get('continuous_days', 1)
                if consec >= self.MIN_CONSECUTIVE:
                    if code not in former_leaders or consec > former_leaders[code].get('max_consecutive', 0):
                        former_leaders[code] = {
                            'code': code,
                            'name': s.get('name', ''),
                            'max_consecutive': consec,
                            'peak_date': date,
                            'narrative': s.get('concepts', ''),
                            'source': '缓存涨停数据'
                        }
        
        # 方法2: 从akshare获取近期强势股池
        try:
            df = ak.stock_zt_pool_strong_em(date=self.trade_date)
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    code = str(row.get('代码', ''))
                    if not code:
                        continue
                    
                    # 解析连板信息
                    consec = 1
                    for col in ['涨停统计', '连板数']:
                        if col in row.index:
                            val_str = str(row[col])
                            if '天' in val_str and '板' in val_str:
                                try:
                                    consec = int(val_str.split('天')[0])
                                except:
                                    pass
                            else:
                                try:
                                    consec = int(float(row[col]))
                                except:
                                    pass
                            break
                    
                    if consec >= self.MIN_CONSECUTIVE and code not in former_leaders:
                        former_leaders[code] = {
                            'code': code,
                            'name': str(row.get('名称', '')),
                            'max_consecutive': consec,
                            'peak_date': self.trade_date,
                            'narrative': '',
                            'source': '强势股池'
                        }
                logger.info(f"从强势股池获取 {len(df)} 只股票")
        except Exception as e:
            logger.warning(f"获取强势股池失败: {e}")
        
        # 方法3: 尝试从昨日涨停获取
        try:
            yesterday_df = ak.stock_zt_pool_previous_em(date=self.trade_date)
            if yesterday_df is not None and not yesterday_df.empty:
                for _, row in yesterday_df.iterrows():
                    code = str(row.get('代码', ''))
                    if not code:
                        continue
                    if code not in former_leaders:
                        former_leaders[code] = {
                            'code': code,
                            'name': str(row.get('名称', '')),
                            'max_consecutive': 1,
                            'peak_date': self.trade_date,
                            'narrative': '',
                            'source': '昨日涨停'
                        }
        except Exception as e:
            logger.debug(f"获取昨日涨停失败: {e}")
        
        leaders = list(former_leaders.values())
        leaders.sort(key=lambda x: x['max_consecutive'], reverse=True)
        
        print(f"  找到 {len(leaders)} 只前龙头候选标的")
        for l in leaders[:10]:
            print(f"    📌 {l['name']}({l['code']}) 连板{l['max_consecutive']} [{l.get('source', '')}]")
        
        return leaders
    
    # ==================== 2. 获取K线数据 ====================
    
    def fetch_kline_data(self, code: str, name: str = "", days: int = None) -> Optional[pd.DataFrame]:
        """
        获取个股日K线数据 (复权)
        
        Args:
            code: 股票代码 (6位数字)
            name: 股票名称
            days: 获取天数
            
        Returns:
            DataFrame with columns: [日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, ...]
        """
        if days is None:
            days = self.KLINE_DAYS
        
        # 先检查缓存
        cached = self.cache.get_cached_data('kline', f"{code}_{self.trade_date}")
        if cached is not None and not cached.empty:
            return cached
        
        try:
            start_date = (datetime.now() - timedelta(days=days * 2)).strftime('%Y%m%d')
            end_date = datetime.now().strftime('%Y%m%d')
            
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust="qfq"  # 前复权
            )
            
            if df is not None and not df.empty:
                # 缓存数据 (4小时过期)
                self.cache.save_cached_data('kline', f"{code}_{self.trade_date}", df,
                                           expire_hours=4, source='akshare')
                return df
        except Exception as e:
            logger.warning(f"获取{name}({code})K线失败: {e}")
        
        return None
    
    # ==================== 3. VCP检测 ====================
    
    def detect_vcp(self, df: pd.DataFrame) -> VCPResult:
        """
        检测波动率收缩模式 (Volatility Contraction Pattern)
        
        算法:
        1. 找到近期最高点 (第一波峰值)
        2. 从最高点之后识别局部高低点
        3. 计算每个波段的振幅
        4. 判断振幅是否递减
        
        Args:
            df: 日K线数据 (需包含 最高, 最低, 收盘 列)
            
        Returns:
            VCPResult
        """
        result = VCPResult()
        
        if df is None or len(df) < 10:
            return result
        
        try:
            # 使用收盘价
            close_col = '收盘' if '收盘' in df.columns else 'close'
            high_col = '最高' if '最高' in df.columns else 'high'
            low_col = '最低' if '最低' in df.columns else 'low'
            
            closes = df[close_col].values.astype(float)
            highs = df[high_col].values.astype(float)
            lows = df[low_col].values.astype(float)
            
            # 找到近期最高点
            peak_idx = np.argmax(highs)
            peak_price = highs[peak_idx]
            result.days_since_peak = len(df) - 1 - peak_idx
            
            # 如果最高点在最近5天内，可能还在第一波，不算
            if result.days_since_peak < 5:
                return result
            
            # 从最高点之后，寻找调整波段
            after_peak = closes[peak_idx:]
            if len(after_peak) < 5:
                return result
            
            # 使用滚动窗口识别局部极值
            wave_amplitudes = []
            window_size = 3
            
            i = 0
            local_highs = []
            local_lows = []
            
            while i < len(after_peak) - window_size:
                segment = after_peak[i:i + window_size]
                mid = segment[len(segment)//2]
                
                # 局部高点
                if mid == max(segment) and len(local_lows) > len(local_highs):
                    local_highs.append((i + window_size//2, mid))
                # 局部低点
                elif mid == min(segment) and len(local_lows) <= len(local_highs):
                    local_lows.append((i + window_size//2, mid))
                
                i += 1
            
            # 如果极值点不足，用简单的分段法
            if len(local_highs) < 2 and len(local_lows) < 2:
                # 分成3-4段，计算每段的最大振幅
                n_segments = min(4, max(2, len(after_peak) // 5))
                segment_len = len(after_peak) // n_segments
                
                for seg in range(n_segments):
                    start = seg * segment_len
                    end = min((seg + 1) * segment_len, len(after_peak))
                    seg_data = after_peak[start:end]
                    if len(seg_data) > 0:
                        amplitude = (max(seg_data) - min(seg_data)) / peak_price * 100
                        wave_amplitudes.append(amplitude)
            else:
                # 使用极值点计算波段振幅
                all_points = [(idx, price, 'high') for idx, price in local_highs] + \
                             [(idx, price, 'low') for idx, price in local_lows]
                all_points.sort(key=lambda x: x[0])
                
                for i in range(1, len(all_points)):
                    amp = abs(all_points[i][1] - all_points[i-1][1]) / peak_price * 100
                    wave_amplitudes.append(amp)
            
            result.wave_amplitudes = wave_amplitudes
            result.wave_count = len(wave_amplitudes)
            
            # 判断是否递减
            if len(wave_amplitudes) >= 2:
                result.is_decreasing = all(
                    wave_amplitudes[i] >= wave_amplitudes[i+1] * 0.8  # 容忍20%误差
                    for i in range(len(wave_amplitudes) - 1)
                ) and wave_amplitudes[-1] < wave_amplitudes[0]
                
                if wave_amplitudes[0] > 0:
                    result.contraction_ratio = wave_amplitudes[-1] / wave_amplitudes[0]
            
            # VCP完成判定
            result.is_complete = (
                result.wave_count >= self.VCP_MIN_WAVES and
                result.is_decreasing and
                result.days_since_peak >= 8
            )
            
        except Exception as e:
            logger.warning(f"VCP检测异常: {e}")
        
        return result
    
    # ==================== 4. 地量检测 ====================
    
    def detect_ground_volume(self, df: pd.DataFrame, 
                              is_large_cap: bool = False) -> GroundVolumeResult:
        """
        检测地量 (成交量极致萎缩)
        
        Gemini理论:
        - 大盘股(>500亿): 当前量<峰值的25%
        - 小盘题材股: 当前量<峰值的15%
        - 连续3天地量 = Deep Dormancy (深度休眠)
        
        Args:
            df: 日K线数据
            is_large_cap: 是否大盘股
        """
        result = GroundVolumeResult()
        
        if df is None or len(df) < 10:
            return result
        
        try:
            vol_col = '成交量' if '成交量' in df.columns else 'volume'
            volumes = df[vol_col].values.astype(float)
            
            # 峰值成交量 (第一波中的最大量)
            result.peak_volume = float(np.max(volumes))
            
            # 当前成交量 (最近一天)
            result.current_volume = float(volumes[-1])
            
            # 阈值
            result.threshold = self.GROUND_VOLUME_LARGE_CAP if is_large_cap else self.GROUND_VOLUME_SMALL_CAP
            
            # 缩量比
            if result.peak_volume > 0:
                result.shrink_ratio = result.current_volume / result.peak_volume
            
            # 地量判定
            result.is_ground_volume = result.shrink_ratio < result.threshold
            
            # 连续地量天数
            threshold_volume = result.peak_volume * result.threshold
            consec = 0
            for v in reversed(volumes):
                if v < threshold_volume:
                    consec += 1
                else:
                    break
            result.consecutive_ground_days = consec
            
        except Exception as e:
            logger.warning(f"地量检测异常: {e}")
        
        return result
    
    # ==================== 5. 支撑位检测 ====================
    
    def check_support(self, df: pd.DataFrame) -> SupportResult:
        """
        检测是否站稳关键支撑位
        
        检查:
        - 当前价是否在MA20之上
        - 当前价是否在MA60之上
        - 距高点回撤幅度 (理想: -10%~-25%)
        """
        result = SupportResult()
        
        if df is None or len(df) < 20:
            return result
        
        try:
            close_col = '收盘' if '收盘' in df.columns else 'close'
            high_col = '最高' if '最高' in df.columns else 'high'
            
            closes = df[close_col].values.astype(float)
            highs = df[high_col].values.astype(float)
            
            result.current_price = float(closes[-1])
            peak_price = float(np.max(highs))
            
            # MA20
            if len(closes) >= 20:
                result.ma20 = float(np.mean(closes[-20:]))
                result.above_ma20 = result.current_price >= result.ma20
                if result.ma20 > 0:
                    result.distance_to_ma20 = (result.current_price - result.ma20) / result.ma20 * 100
            
            # MA60
            if len(closes) >= 60:
                result.ma60 = float(np.mean(closes[-60:]))
                result.above_ma60 = result.current_price >= result.ma60
                if result.ma60 > 0:
                    result.distance_to_ma60 = (result.current_price - result.ma60) / result.ma60 * 100
            else:
                # 如果数据不足60天，只看MA20
                result.above_ma60 = result.above_ma20
            
            # 回撤幅度
            if peak_price > 0:
                result.drawdown_from_peak = (result.current_price - peak_price) / peak_price * 100
            
        except Exception as e:
            logger.warning(f"支撑位检测异常: {e}")
        
        return result
    
    # ==================== 6. 触发信号检测 ====================
    
    def detect_restart_signal(self, df: pd.DataFrame) -> RestartSignal:
        """
        检测再感染触发信号
        
        条件:
        - 倍量突破: 当日成交量 > 休眠均量 × 2
        - 价格突破: 突破近期收敛区间上沿
        """
        signal = RestartSignal()
        
        if df is None or len(df) < 10:
            return signal
        
        try:
            vol_col = '成交量' if '成交量' in df.columns else 'volume'
            close_col = '收盘' if '收盘' in df.columns else 'close'
            high_col = '最高' if '最高' in df.columns else 'high'
            
            volumes = df[vol_col].values.astype(float)
            closes = df[close_col].values.astype(float)
            highs = df[high_col].values.astype(float)
            
            # 计算休眠期均量 (最近10天, 排除最后一天)
            if len(volumes) >= 11:
                dormant_avg = float(np.mean(volumes[-11:-1]))
            else:
                dormant_avg = float(np.mean(volumes[:-1]))
            
            current_vol = float(volumes[-1])
            
            # 倍量突破
            if dormant_avg > 0:
                signal.breakout_ratio = current_vol / dormant_avg
                signal.volume_breakout = signal.breakout_ratio >= self.VOLUME_BREAKOUT_RATIO
            
            # 价格突破 (突破近10天最高价)
            if len(highs) >= 11:
                recent_high = float(np.max(highs[-11:-1]))
                current_price = float(closes[-1])
                signal.price_breakout = current_price > recent_high
            
        except Exception as e:
            logger.warning(f"触发信号检测异常: {e}")
        
        return signal
    
    # ==================== 7. 完整扫描 ====================
    
    def scan_single_stock(self, code: str, name: str = "", 
                           narrative: str = "",
                           max_consecutive: int = 0) -> Optional[SecondWaveCandidate]:
        """
        对单只股票进行第二波检测
        
        Returns:
            SecondWaveCandidate 或 None(数据不足)
        """
        # 获取K线数据
        df = self.fetch_kline_data(code, name)
        if df is None or len(df) < 15:
            return None
        
        candidate = SecondWaveCandidate(
            code=code,
            name=name,
            narrative=narrative,
            max_consecutive=max_consecutive
        )
        
        try:
            high_col = '最高' if '最高' in df.columns else 'high'
            date_col = '日期' if '日期' in df.columns else 'date'
            
            # 第一波信息
            peak_idx = df[high_col].astype(float).idxmax()
            candidate.peak_price = float(df.loc[peak_idx, high_col])
            candidate.peak_date = str(df.loc[peak_idx, date_col]) if date_col in df.columns else ''
            
            close_col = '收盘' if '收盘' in df.columns else 'close'
            first_close = float(df[close_col].iloc[0])
            if first_close > 0:
                candidate.first_wave_gain = (candidate.peak_price - first_close) / first_close * 100
        except Exception as e:
            logger.debug(f"解析第一波信息失败: {e}")
        
        # 判断市值大小 (简单用成交额估算)
        try:
            amt_col = '成交额' if '成交额' in df.columns else 'amount'
            avg_amount = float(df[amt_col].mean())
            is_large_cap = avg_amount > 5e9  # 日均成交额>50亿视为大盘股
        except:
            is_large_cap = False
        
        # 四维检测
        candidate.vcp = self.detect_vcp(df)
        candidate.ground_volume = self.detect_ground_volume(df, is_large_cap)
        candidate.support = self.check_support(df)
        candidate.restart = self.detect_restart_signal(df)
        
        # 计算综合评分
        candidate.calculate_scores()
        
        return candidate
    
    def run_scan(self, max_stocks: int = 20) -> List[SecondWaveCandidate]:
        """
        运行完整的龙回头扫描
        
        流程:
        1. 找到前龙头
        2. 逐一进行四维检测
        3. 按评分排序
        4. 输出结果
        
        Args:
            max_stocks: 最多扫描多少只
            
        Returns:
            候选标的列表 (按评分降序)
        """
        print("\n" + "=" * 60)
        print("🐉 龙回头/第二波扫描器 v1.0")
        print("=" * 60)
        print(f"  扫描时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print(f"  策略来源: Gemini SIRS-V + Kimi 风控")
        
        # 1. 寻找前龙头
        former_leaders = self.find_former_leaders()
        
        if not former_leaders:
            print("\n  ⚠️ 未找到前龙头标的，尝试使用模拟数据...")
            # 用一些常见的强势股做fallback
            former_leaders = self._get_fallback_leaders()
        
        # 限制扫描数量
        scan_list = former_leaders[:max_stocks]
        
        # 2. 逐一扫描
        print(f"\n📡 开始四维检测 ({len(scan_list)} 只标的)...")
        candidates = []
        
        for i, leader in enumerate(scan_list):
            code = leader['code']
            name = leader.get('name', '')
            narrative = leader.get('narrative', '')
            max_consec = leader.get('max_consecutive', 0)
            
            print(f"  [{i+1}/{len(scan_list)}] 检测 {name}({code})...", end=' ')
            
            candidate = self.scan_single_stock(
                code=code,
                name=name,
                narrative=narrative,
                max_consecutive=max_consec
            )
            
            if candidate:
                candidates.append(candidate)
                # 简短状态
                status = "✅" if candidate.total_score >= 50 else "⏳" if candidate.total_score >= 30 else "❌"
                print(f"{status} {candidate.total_score:.0f}分")
            else:
                print("⚠️ 数据不足")
        
        # 3. 排序
        candidates.sort(key=lambda c: c.total_score, reverse=True)
        
        # 4. 输出详细结果
        print("\n" + "=" * 60)
        print(f"🏆 扫描结果 (共 {len(candidates)} 只)")
        print("=" * 60)
        
        for i, c in enumerate(candidates[:10]):  # 只显示前10
            print(c.summary())
        
        # 5. 统计
        strong_buy = [c for c in candidates if "Strong Buy" in c.final_recommendation]
        buy = [c for c in candidates if c.final_recommendation.startswith("Buy")]
        watch = [c for c in candidates if "Watch" in c.final_recommendation]
        
        print(f"\n📊 汇总:")
        print(f"  🔴 Strong Buy: {len(strong_buy)} 只")
        print(f"  🟠 Buy:        {len(buy)} 只")
        print(f"  🟡 Watch:      {len(watch)} 只")
        print(f"  ⚪ Avoid:      {len(candidates) - len(strong_buy) - len(buy) - len(watch)} 只")
        
        return candidates
    
    def _get_fallback_leaders(self) -> List[Dict]:
        """备用：用热门概念板块中的强势股"""
        print("  使用热门板块强势股作为扫描候选...")
        leaders = []
        
        try:
            # 获取今日涨停股
            df = ak.stock_zt_pool_em(date=self.trade_date)
            if df is not None and not df.empty:
                for _, row in df.head(15).iterrows():
                    code = str(row.get('代码', ''))
                    if code:
                        consec = 1
                        for col in ['连板数', '涨停统计']:
                            if col in row.index:
                                try:
                                    val_str = str(row[col])
                                    if '天' in val_str:
                                        consec = int(val_str.split('天')[0])
                                    else:
                                        consec = int(float(row[col]))
                                except:
                                    pass
                                break
                        
                        leaders.append({
                            'code': code,
                            'name': str(row.get('名称', '')),
                            'max_consecutive': consec,
                            'peak_date': self.trade_date,
                            'narrative': '',
                            'source': '今日涨停'
                        })
        except Exception as e:
            logger.warning(f"获取备用龙头失败: {e}")
        
        return leaders


# ==================== 测试 ====================

def test_second_wave_scanner():
    """测试第二波扫描器"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import network_config
    
    scanner = SecondWaveScanner()
    
    # 测试单只股票 (使用一个知名的题材股)
    print("\n📡 测试单股扫描...")
    
    # 用几个知名标的测试
    test_stocks = [
        ('000001', '平安银行', '金融'),
        ('600519', '贵州茅台', '消费'),
    ]
    
    for code, name, narrative in test_stocks:
        candidate = scanner.scan_single_stock(code, name, narrative)
        if candidate:
            print(candidate.summary())
        else:
            print(f"  {name}({code}) 数据不足")


if __name__ == "__main__":
    test_second_wave_scanner()
