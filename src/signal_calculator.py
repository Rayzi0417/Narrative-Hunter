# -*- coding: utf-8 -*-
"""
信号计算模块
============
整合 Kimi NIS/EDI/NDW + Gemini β/γ/R0

买入策略采用 Kimi 方案：
- 启动期/发酵期 + SignalScore > 0.15 触发建仓
- 仓位按 信号等级 × 情绪周期 矩阵确定
- 分批建仓：50%-30%-20%

第二波判断采用双意见模式：
- Gemini: VCP完成 + 倍量确认 = 第二波机会
- Kimi: 退潮/混沌期 = 风险较高，观望
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import math

from src.unified_indicators import (
    NarrativeMetrics, DiffusionMetrics, AShareSpecificMetrics,
    SIRSVMetrics, ResilienceMetrics, SecondWaveSignal, UnifiedSignal,
    MarketCycle, SignalLevel, RiskLevel, NDWLevel, SIRSVStatus,
    CYCLE_FACTORS, POSITION_MATRIX, RISK_THRESHOLDS, SIRSV_THRESHOLDS,
    get_position_suggestion
)


class SignalCalculator:
    """
    统一信号计算器
    
    数据来源说明（旁注信息）:
    - NV (传播速度): 百度指数、微信指数
    - NP (持续性): 搜索指数连续高于阈值的天数
    - NEI (情感强度): NLP分析（股吧、雪球、微博）
    - 炸板率: 东方财富/同花顺涨停统计
    - 拉萨系占比: 龙虎榜数据
    - 连板高度: 涨停板统计
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or RISK_THRESHOLDS
        
        # 权重配置
        self.nis_weights = {'nv': 0.4, 'np': 0.35, 'nei': 0.25}
        self.edi_weights = {'speed': 0.5, 'scope': 0.3, 'depth': 0.2}
        self.ndw_weights = {
            'price_divergence': 0.35,  # F1: 叙事-价格背离
            'speed_decay': 0.25,       # F2: 传播速度衰减
            'sentiment_reversal': 0.25, # F3: 情感极性逆转
            'continuity_break': 0.15   # F4: 持续性中断
        }
    
    # ==================== NIS 计算 ====================
    
    def calculate_nis(self, metrics: NarrativeMetrics) -> Tuple[float, Dict]:
        """
        计算叙事强度指标 NIS (Narrative Intensity Score)
        
        公式: NIS = 0.4×NV_norm + 0.35×NP_norm + 0.25×NEI_norm
        
        数据来源:
        - NV: 百度指数/微信指数的环比变化率
        - NP: 搜索指数连续高于均值的天数
        - NEI: NLP情感分析得分
        
        阈值体系:
        - >0.8: 极强（叙事主升浪）
        - 0.6-0.8: 强（发酵期）
        - 0.4-0.6: 中等（启动期）
        - 0.2-0.4: 弱（萌芽期）
        - <0.2: 极弱（衰退期）
        """
        # NV 标准化: 将百分比变化映射到 0-1
        # 100% 增长 = 0.5, 300% = 1.0
        nv_norm = min(max(metrics.nv / 300, 0), 1)
        
        # NP 标准化: 10天以上 = 1.0
        np_norm = min(metrics.np / 10, 1.0)
        
        # NEI 标准化: 从 [-1,1] 映射到 [0,1]
        nei_norm = (metrics.nei + 1) / 2
        
        nis = (
            self.nis_weights['nv'] * nv_norm +
            self.nis_weights['np'] * np_norm +
            self.nis_weights['nei'] * nei_norm
        )
        
        # 计算明细（用于可视化旁注）
        details = {
            'nv_raw': metrics.nv,
            'nv_norm': round(nv_norm, 3),
            'nv_contribution': round(self.nis_weights['nv'] * nv_norm, 3),
            'np_raw': metrics.np,
            'np_norm': round(np_norm, 3),
            'np_contribution': round(self.nis_weights['np'] * np_norm, 3),
            'nei_raw': metrics.nei,
            'nei_norm': round(nei_norm, 3),
            'nei_contribution': round(self.nis_weights['nei'] * nei_norm, 3),
            'formula': 'NIS = 0.4×NV + 0.35×NP + 0.25×NEI',
            'data_source': '百度指数、雪球讨论、NLP情感分析'
        }
        
        return min(max(nis, 0), 1), details
    
    # ==================== EDI 计算 ====================
    
    def calculate_edi(self, diffusion: DiffusionMetrics) -> Tuple[float, Dict]:
        """
        计算情绪扩散指标 EDI (Emotion Diffusion Index)
        
        公式: 
        EDI_base = 0.5×D_speed + 0.3×D_scope + 0.2×D_depth
        EDI_A股 = EDI_base × (1 + 0.3×R_retail)
        
        数据来源:
        - D_speed: 讨论量增速（雪球、股吧）
        - D_scope: 覆盖媒体数量/总媒体数
        - D_depth: 深度互动比例（评论/点赞比）
        - R_retail: 散户参与比例（融资余额变化）
        
        阈值体系:
        - >0.7: 极速扩散（情绪全面爆发）
        - 0.5-0.7: 快速扩散
        - 0.3-0.5: 稳定扩散
        - <0.1: 扩散停滞
        """
        edi_base = (
            self.edi_weights['speed'] * diffusion.speed +
            self.edi_weights['scope'] * diffusion.scope +
            self.edi_weights['depth'] * diffusion.depth
        )
        
        # A股散户调整
        edi_adjusted = edi_base * (1 + 0.3 * diffusion.retail_ratio)
        
        details = {
            'speed': round(diffusion.speed, 3),
            'speed_contribution': round(self.edi_weights['speed'] * diffusion.speed, 3),
            'scope': round(diffusion.scope, 3),
            'scope_contribution': round(self.edi_weights['scope'] * diffusion.scope, 3),
            'depth': round(diffusion.depth, 3),
            'depth_contribution': round(self.edi_weights['depth'] * diffusion.depth, 3),
            'retail_ratio': round(diffusion.retail_ratio, 3),
            'retail_adjustment': round(0.3 * diffusion.retail_ratio, 3),
            'edi_base': round(edi_base, 3),
            'formula': 'EDI = (0.5×速度+0.3×范围+0.2×深度) × (1+0.3×散户比)',
            'data_source': '雪球讨论量、股吧热度、融资余额'
        }
        
        return min(edi_adjusted, 1.0), details
    
    # ==================== NDW 计算 ====================
    
    def calculate_ndw(self, 
                      metrics: NarrativeMetrics,
                      price_change: float,
                      prev_nv: float = None) -> Tuple[float, Dict]:
        """
        计算叙事断裂预警 NDW (Narrative Disruption Warning)
        
        公式: NDW = 0.35×F1 + 0.25×F2 + 0.25×F3 + 0.15×F4
        
        因子定义:
        - F1: 叙事-价格背离度 (NPD > 30% 触发)
        - F2: 传播速度衰减 (ΔNV < -20% 触发)
        - F3: 情感极性逆转 (NEI 由正转负)
        - F4: 持续性中断 (NP < 3 触发)
        
        预警等级:
        - >0.8: 🔴红色预警（立即清仓）
        - 0.6-0.8: 🟠橙色预警（大幅减仓）
        - 0.4-0.6: 🟡黄色预警（开始减仓）
        - 0.2-0.4: 🔵蓝色预警（提高警惕）
        - <0.2: 🟢绿色（叙事健康）
        """
        # F1: 叙事-价格背离
        # NPD = 叙事热度变化率 - 股价变化率
        npd = metrics.npd
        f1 = min(max(npd - 30, 0) / 70, 1) if npd > 30 else 0
        
        # F2: 传播速度衰减
        if prev_nv is not None and prev_nv > 0:
            nv_decay = (metrics.nv - prev_nv) / prev_nv * 100
            f2 = min(max(-nv_decay - 20, 0) / 80, 1) if nv_decay < -20 else 0
        else:
            f2 = 0
        
        # F3: 情感极性逆转
        f3 = 1.0 if metrics.nei < -0.3 else (0.5 if metrics.nei < 0 else 0)
        
        # F4: 持续性中断
        f4 = 1.0 if metrics.np < 3 else 0
        
        ndw = (
            self.ndw_weights['price_divergence'] * f1 +
            self.ndw_weights['speed_decay'] * f2 +
            self.ndw_weights['sentiment_reversal'] * f3 +
            self.ndw_weights['continuity_break'] * f4
        )
        
        # 确定预警等级
        if ndw > 0.8:
            level = NDWLevel.RED
        elif ndw > 0.6:
            level = NDWLevel.ORANGE
        elif ndw > 0.4:
            level = NDWLevel.YELLOW
        elif ndw > 0.2:
            level = NDWLevel.BLUE
        else:
            level = NDWLevel.GREEN
        
        details = {
            'f1_npd': round(npd, 2),
            'f1_value': round(f1, 3),
            'f1_desc': '叙事-价格背离度（NPD>30%触发）',
            'f2_nv_decay': round((metrics.nv - prev_nv) / prev_nv * 100, 2) if prev_nv else 'N/A',
            'f2_value': round(f2, 3),
            'f2_desc': '传播速度衰减（ΔNV<-20%触发）',
            'f3_nei': round(metrics.nei, 2),
            'f3_value': round(f3, 3),
            'f3_desc': '情感极性逆转',
            'f4_np': metrics.np,
            'f4_value': round(f4, 3),
            'f4_desc': '持续性中断（NP<3触发）',
            'warning_level': level.value,
            'formula': 'NDW = 0.35×背离 + 0.25×衰减 + 0.25×逆转 + 0.15×中断',
            'data_source': '价格数据、搜索指数、NLP分析'
        }
        
        return min(ndw, 1.0), details, level
    
    # ==================== SIRS-V 计算（Gemini）====================
    
    def calculate_sirsv(self,
                        metrics: NarrativeMetrics,
                        ashare: AShareSpecificMetrics,
                        price_momentum: float,
                        turnover_rate: float,
                        winner_ratio: float) -> Tuple[SIRSVMetrics, Dict]:
        """
        计算 SIRS-V 模型参数（Gemini）
        
        β (感染率) = f(价格动量, 百度指数斜率, 股吧发帖速率)
        γ (恢复率) = f(换手率, 获利盘比例)
        R0 = β / γ
        
        状态判定:
        - Trending (爆发态): R0 > 1.5 且 β > γ
        - Dormant (休眠态): R0 < 1 但锁仓比例高
        - Dead (死亡态): μ→0, 资金彻底离场
        """
        # β 感染率计算
        # 价格动量贡献 (0-0.4)
        beta_momentum = min(max(price_momentum / 10, 0), 0.4)
        # 媒体热度贡献 (0-0.4): 基于 NV
        beta_media = min(max(metrics.nv / 300, 0), 0.4)
        # 股吧活跃度贡献 (0-0.2): 基于 NRI
        beta_social = min(max(metrics.nri / 100, 0), 0.2)
        
        beta = beta_momentum + beta_media + beta_social
        
        # γ 恢复率计算
        # 基础恢复率 0.1
        gamma = 0.1
        # 换手率贡献: 高换手 = 高离场率
        gamma += min(turnover_rate / 20, 0.3)
        # 获利盘贡献: 获利盘多 = 潜在抛压
        gamma += winner_ratio * 0.3
        # 龙虎榜卖出压力（如果有）
        if ashare.lhasa_ratio > 0.4:
            gamma += 0.1  # 拉萨系高占比 = 散户接盘 = 后续抛压
        
        # R0 计算
        R0 = beta / gamma if gamma > 0 else beta * 10
        
        # 状态判定
        if R0 > SIRSV_THRESHOLDS['R0_trending'] and beta > gamma:
            status = SIRSVStatus.TRENDING
        elif R0 < SIRSV_THRESHOLDS['R0_dormant']:
            # 判断是休眠还是死亡
            if winner_ratio < 0.3 and turnover_rate < 5:
                status = SIRSVStatus.DORMANT  # 缩量横盘，可能蓄势
            else:
                status = SIRSVStatus.DEAD
        else:
            status = SIRSVStatus.DORMANT
        
        sirsv = SIRSVMetrics(
            beta=round(beta, 3),
            gamma=round(gamma, 3),
            status=status
        )
        
        details = {
            'beta_momentum': round(beta_momentum, 3),
            'beta_media': round(beta_media, 3),
            'beta_social': round(beta_social, 3),
            'beta_total': round(beta, 3),
            'gamma_base': 0.1,
            'gamma_turnover': round(min(turnover_rate / 20, 0.3), 3),
            'gamma_winner': round(winner_ratio * 0.3, 3),
            'gamma_total': round(gamma, 3),
            'R0': round(R0, 2),
            'status': status.value,
            'formula_beta': 'β = 动量(0-0.4) + 媒体热度(0-0.4) + 社交活跃(0-0.2)',
            'formula_gamma': 'γ = 0.1 + 换手率/20 + 获利盘×0.3',
            'formula_R0': 'R0 = β / γ',
            'data_source': '行情数据、百度指数、龙虎榜'
        }
        
        return sirsv, details
    
    # ==================== 情绪周期判断 ====================
    
    def determine_market_cycle(self, ashare: AShareSpecificMetrics) -> Tuple[MarketCycle, Dict]:
        """
        判断当前情绪周期（Kimi）
        
        指标阈值:
        - 冰点期: 连板高度≤2板, 涨停<30家
        - 启动期: 连板高度3-4板, 涨停30-50家
        - 发酵期: 连板高度5-6板, 涨停50-100家
        - 高潮期: 连板高度≥7板, 涨停>100家
        - 退潮期: 炸板率>50%, 涨停快速减少
        - 混沌期: 无主线, 指标矛盾
        
        数据来源:
        - 涨停家数: 东方财富/同花顺涨停统计
        - 连板高度: 涨停板统计
        - 炸板率: 炸板家数/(涨停+炸板)
        """
        limit_count = ashare.limit_up_count
        max_limit = ashare.max_consecutive_limit
        ban_rate = ashare.ban_rate
        
        # 退潮期优先判断（炸板率>50%）
        if ban_rate > 0.5:
            cycle = MarketCycle.EBB
            reason = f"炸板率{ban_rate*100:.0f}%>50%，情绪恶化"
        # 冰点期
        elif max_limit <= 2 and limit_count < 30:
            cycle = MarketCycle.ICE
            reason = f"连板高度{max_limit}板，涨停{limit_count}家，市场冰点"
        # 启动期
        elif max_limit in [3, 4] and 30 <= limit_count < 50:
            cycle = MarketCycle.START
            reason = f"连板高度{max_limit}板，涨停{limit_count}家，市场启动"
        # 发酵期
        elif max_limit in [5, 6] and 50 <= limit_count < 100:
            cycle = MarketCycle.FERMENT
            reason = f"连板高度{max_limit}板，涨停{limit_count}家，板块发酵"
        # 高潮期
        elif max_limit >= 7 or limit_count >= 100:
            cycle = MarketCycle.PEAK
            reason = f"连板高度{max_limit}板，涨停{limit_count}家，市场高潮"
        # 混沌期（指标矛盾）
        else:
            cycle = MarketCycle.CHAOS
            reason = f"连板{max_limit}板，涨停{limit_count}家，指标矛盾"
        
        details = {
            'limit_up_count': limit_count,
            'max_consecutive_limit': max_limit,
            'ban_rate': round(ban_rate, 2),
            'yesterday_limit_return': round(ashare.yesterday_limit_return, 2),
            'cycle': cycle.value,
            'cycle_factor': CYCLE_FACTORS[cycle],
            'reason': reason,
            'data_source': '东方财富/同花顺涨停统计'
        }
        
        return cycle, details
    
    # ==================== 第二波判断（双意见）====================
    
    def evaluate_second_wave(self,
                             sirsv: SIRSVMetrics,
                             cycle: MarketCycle,
                             volume_data: Dict) -> SecondWaveSignal:
        """
        第二波判断（双意见模式）
        
        Gemini观点（积极）:
        - VCP完成 + 地量确认 + 倍量突破 + 语义再激活 = 第二波机会
        - "休眠期是主线题材蓄势的关键窗口"
        
        Kimi观点（保守）:
        - 退潮/混沌期风险较高
        - "叙事破裂往往快速且不可逆"
        
        综合建议:
        - 给出两边意见供用户参考
        """
        signal = SecondWaveSignal()
        
        # ===== Gemini 判断 =====
        # VCP 完成度判断
        if volume_data.get('vcp_waves', 0) >= SIRSV_THRESHOLDS['vcp_waves']:
            signal.vcp_complete = True
        
        # 地量确认
        if volume_data.get('current_volume', 0) > 0:
            peak_volume = volume_data.get('peak_volume', 1)
            if volume_data['current_volume'] / peak_volume < SIRSV_THRESHOLDS['volume_shrink_ratio']:
                signal.volume_shrink_confirmed = True
        
        # 倍量突破
        avg_volume = volume_data.get('dormant_avg_volume', 1)
        if volume_data.get('current_volume', 0) > avg_volume * SIRSV_THRESHOLDS['volume_breakout_ratio']:
            signal.volume_breakout = True
        
        # 语义再激活（热度突变）
        if volume_data.get('keyword_spike', False):
            signal.semantic_reactivation = True
        
        # 生成双意见
        signal.generate_dual_opinion()
        
        # ===== Kimi 覆盖判断 =====
        if cycle in [MarketCycle.EBB, MarketCycle.ICE]:
            signal.kimi_recommendation = "当前处于退潮/冰点期，建议空仓观望"
            signal.kimi_confidence = 0.9
        elif cycle == MarketCycle.CHAOS:
            signal.kimi_recommendation = "混沌期方向不明，建议低仓位观察"
            signal.kimi_confidence = 0.7
        
        # 综合建议
        if signal.gemini_confidence > 0.7 and cycle in [MarketCycle.START, MarketCycle.FERMENT]:
            signal.final_recommendation = "Gemini建议介入 + Kimi周期支持 → 可小仓位试探"
        elif signal.gemini_confidence > 0.5:
            signal.final_recommendation = "Gemini看好但Kimi周期不支持 → 观察为主"
        else:
            signal.final_recommendation = "双方均不支持 → 继续等待"
        
        return signal
    
    # ==================== 综合信号计算 ====================
    
    def calculate_unified_signal(self,
                                 narrative: NarrativeMetrics,
                                 diffusion: DiffusionMetrics,
                                 ashare: AShareSpecificMetrics,
                                 price_data: Dict,
                                 volume_data: Dict = None) -> UnifiedSignal:
        """
        计算统一信号
        
        SignalScore = NIS × EDI × (1 - NDW) × M_cycle
        
        返回包含所有指标和建议的 UnifiedSignal 对象
        """
        signal = UnifiedSignal()
        
        # 1. 计算 NIS
        signal.nis, nis_details = self.calculate_nis(narrative)
        
        # 2. 计算 EDI
        signal.edi, edi_details = self.calculate_edi(diffusion)
        
        # 3. 计算 NDW
        signal.ndw, ndw_details, signal.ndw_level = self.calculate_ndw(
            narrative,
            price_data.get('price_change', 0),
            price_data.get('prev_nv', None)
        )
        
        # 4. 判断情绪周期
        signal.market_cycle, cycle_details = self.determine_market_cycle(ashare)
        signal.cycle_factor = CYCLE_FACTORS[signal.market_cycle]
        
        # 5. 计算 SignalScore
        signal.signal_score = (
            signal.nis * signal.edi * 
            (1 - signal.ndw) * 
            signal.cycle_factor
        )
        
        # 6. 确定信号等级
        if signal.signal_score > 0.5:
            signal.signal_level = SignalLevel.STRONG
        elif signal.signal_score > 0.3:
            signal.signal_level = SignalLevel.STANDARD
        elif signal.signal_score > 0.15:
            signal.signal_level = SignalLevel.REFERENCE
        elif signal.signal_score > 0.05:
            signal.signal_level = SignalLevel.WATCH
        else:
            signal.signal_level = SignalLevel.NO_SIGNAL
        
        # 7. 计算 SIRS-V（Gemini）
        signal.sirs_v, sirsv_details = self.calculate_sirsv(
            narrative, ashare,
            price_data.get('price_momentum', 0),
            price_data.get('turnover_rate', 5),
            price_data.get('winner_ratio', 0.5)
        )
        
        # 8. 获取仓位建议（Kimi方案）
        signal.position_pct = get_position_suggestion(
            signal.signal_score, 
            signal.market_cycle
        )
        
        # 9. 风控检查
        signal.ashare_metrics = ashare
        signal = self._apply_risk_control(signal)
        
        # 10. 第二波判断（如果有volume_data）
        if volume_data:
            signal.second_wave = self.evaluate_second_wave(
                signal.sirs_v,
                signal.market_cycle,
                volume_data
            )
        
        # 11. 生成交易建议
        signal.action = self._generate_action(signal)
        
        return signal
    
    def _apply_risk_control(self, signal: UnifiedSignal) -> UnifiedSignal:
        """应用风控规则"""
        ashare = signal.ashare_metrics
        
        # 炸板率检查
        if ashare.ban_rate > RISK_THRESHOLDS['ban_rate_limit']:
            signal.position_pct *= 0.5
            signal.risk_level = RiskLevel.R4
        
        # 拉萨系占比检查
        if ashare.lhasa_ratio > RISK_THRESHOLDS['lhasa_ratio_limit']:
            signal.position_pct *= 0.5
            signal.risk_level = RiskLevel.R4
        
        # NDW 检查
        if signal.ndw > RISK_THRESHOLDS['ndw_danger']:
            signal.position_pct = 0
            signal.risk_level = RiskLevel.R5
        elif signal.ndw > RISK_THRESHOLDS['ndw_warning']:
            signal.position_pct *= 0.5
            signal.risk_level = RiskLevel.R4
        
        # 仓位上限
        signal.position_pct = min(signal.position_pct, RISK_THRESHOLDS['max_position'])
        
        return signal
    
    def _generate_action(self, signal: UnifiedSignal) -> str:
        """生成交易建议"""
        if signal.market_cycle in [MarketCycle.ICE, MarketCycle.EBB]:
            return "空仓观望"
        
        if signal.ndw > RISK_THRESHOLDS['ndw_danger']:
            return "🔴 立即清仓（NDW红色预警）"
        
        if signal.ndw > RISK_THRESHOLDS['ndw_warning']:
            return "🟠 减仓50%（NDW橙色预警）"
        
        if signal.signal_level == SignalLevel.STRONG:
            return f"✅ 建议建仓 {signal.position_pct*100:.0f}%（分批执行：50%-30%-20%）"
        
        if signal.signal_level == SignalLevel.STANDARD:
            return f"✅ 建议建仓 {signal.position_pct*100:.0f}%（分批执行）"
        
        if signal.signal_level == SignalLevel.REFERENCE:
            return f"⚠️ 可小仓位参与 {signal.position_pct*100:.0f}%"
        
        if signal.signal_level == SignalLevel.WATCH:
            return "👀 观察跟踪，暂不操作"
        
        return "❌ 无信号，放弃"


if __name__ == "__main__":
    # 测试
    calc = SignalCalculator()
    
    # 模拟数据
    narrative = NarrativeMetrics(
        nv=150,  # 150% 增速
        np=5,    # 持续5天
        nei=0.3, # 偏正面情绪
        npd=10,  # 叙事略超前价格
        nri=40   # 中等强化
    )
    
    diffusion = DiffusionMetrics(
        speed=0.6,
        scope=0.5,
        depth=0.4,
        retail_ratio=0.3
    )
    
    ashare = AShareSpecificMetrics(
        ban_rate=0.25,
        lhasa_ratio=0.20,
        max_consecutive_limit=5,
        limit_up_count=65,
        yesterday_limit_return=3.5
    )
    
    price_data = {
        'price_change': 8,
        'price_momentum': 5,
        'turnover_rate': 8,
        'winner_ratio': 0.4,
        'prev_nv': 100
    }
    
    signal = calc.calculate_unified_signal(narrative, diffusion, ashare, price_data)
    
    print("=" * 60)
    print("统一信号计算结果")
    print("=" * 60)
    print(f"NIS (叙事强度): {signal.nis:.3f}")
    print(f"EDI (情绪扩散): {signal.edi:.3f}")
    print(f"NDW (断裂预警): {signal.ndw:.3f} {signal.ndw_level.value}")
    print(f"情绪周期: {signal.market_cycle.value} (M={signal.cycle_factor})")
    print(f"SignalScore: {signal.signal_score:.3f}")
    print(f"信号等级: {signal.signal_level.value}")
    print(f"R0 (Gemini): {signal.sirs_v.R0:.2f} ({signal.sirs_v.status.value})")
    print(f"建议仓位: {signal.position_pct*100:.0f}%")
    print(f"风险等级: {signal.risk_level.value}")
    print(f"交易建议: {signal.action}")
