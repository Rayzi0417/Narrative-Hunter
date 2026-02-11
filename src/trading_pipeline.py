# -*- coding: utf-8 -*-
"""
完整交易流水线 v2.0
====================
叙事发现 → 阶段判断 → 标的映射 → 交易决策 → 模拟持仓

v2.0 变更:
- 桥接 NarrativeDataEngine 获取 NIS/EDI/NDW 真实计算值
- 保留旧版 NarrativeDiscovery 作为 fallback
- 叙事发现优先使用 NDE 的 discover_narratives_from_news

流程:
1. 发现叙事: NDE热点聚合 + 概念板块 + 新闻流
2. 阶段判断: NDE真实NIS/EDI/NDW + SignalCalculator
3. 标的映射: NarrativeKnowledgeGraph + akshare
4. 交易决策: 根据阶段和信号决定建仓/持有/卖出
5. 模拟执行: 在模拟账户中执行交易
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 网络配置（国内站点直连）
import network_config

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

from datetime import datetime
from typing import Dict, List, Optional
import logging

# 导入各模块
from src.narrative_discovery import NarrativeDiscovery
from src.signal_calculator import SignalCalculator
from src.data_hub import DataHub
from src.portfolio_simulator import PortfolioSimulator
from src.unified_indicators import (
    NarrativeMetrics, DiffusionMetrics, AShareSpecificMetrics,
    MarketCycle, SignalLevel, CYCLE_FACTORS
)
from src.visualize_unified import generate_html_report, save_report

# v2.0: 桥接 NarrativeDataEngine
try:
    from src.narrative_data_engine import NarrativeDataEngine
    HAS_NDE = True
except ImportError:
    HAS_NDE = False

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


class TradingPipeline:
    """
    完整交易流水线 v2.0
    """
    
    def __init__(self, initial_capital: float = 1000000):
        self.discovery = NarrativeDiscovery()
        self.calculator = SignalCalculator()
        self.data_hub = DataHub()
        self.portfolio = PortfolioSimulator(initial_capital=initial_capital)
        
        # v2.0: 叙事数据引擎（真实NIS/EDI/NDW计算）
        self._nde = None
        
        self.narratives = []
        self.signals = []
        self.market_metrics = {}
    
    @property
    def nde(self):
        """懒加载NarrativeDataEngine"""
        if self._nde is None and HAS_NDE:
            try:
                self._nde = NarrativeDataEngine()
            except Exception as e:
                logger.warning(f"NarrativeDataEngine初始化失败: {e}")
        return self._nde
    
    # ==================== Step 1: 叙事发现 ====================
    
    def step1_discover_narratives(self, max_narratives: int = 10) -> List[Dict]:
        """
        Step 1: 发现叙事 (v2.0: 优先NDE)
        
        优先用NDE的discover_narratives_from_news (14平台热点聚合)
        fallback到旧版NarrativeDiscovery
        """
        logger.info("\n" + "=" * 60)
        logger.info("Step 1: 叙事发现 (v2.0)")
        logger.info("=" * 60)
        
        # v2.0: 尝试NDE发现
        nde_narratives = []
        if self.nde is not None:
            try:
                nde_result = self.nde.discover_narratives_from_news()
                if nde_result:
                    for name, info in nde_result.items():
                        nde_narratives.append({
                            'name': name,
                            'sources': ['NDE_热点聚合'],
                            'change_pct': 0,
                            'heat_score': info.get('count', 1),
                            'nde_info': info
                        })
                    logger.info(f"  NDE发现 {len(nde_narratives)} 个叙事")
            except Exception as e:
                logger.warning(f"  NDE叙事发现失败: {e}")
        
        # 旧版发现 (概念板块)
        old_narratives = []
        try:
            old_narratives = self.discovery.discover_all_narratives(max_narratives=max_narratives)
            logger.info(f"  概念板块发现 {len(old_narratives)} 个叙事")
        except Exception as e:
            logger.warning(f"  概念板块发现失败: {e}")
        
        # 合并去重: NDE优先
        seen = set()
        self.narratives = []
        for n in nde_narratives + old_narratives:
            name = n['name']
            if name not in seen:
                seen.add(name)
                self.narratives.append(n)
        
        self.narratives = self.narratives[:max_narratives]
        
        logger.info(f"\n发现 {len(self.narratives)} 个叙事:")
        for i, n in enumerate(self.narratives[:5], 1):
            sources = ', '.join(n.get('sources', []))
            change = n.get('change_pct', 0)
            heat = n.get('heat_score', 0)
            logger.info(f"  {i}. {n['name']} (来源: {sources}, 热度: {heat})")
        
        return self.narratives
    
    # ==================== Step 2: 阶段判断 ====================
    
    def step2_analyze_stages(self) -> List[Dict]:
        """
        Step 2: 阶段判断 (v2.0: 优先使用NDE真实NIS/EDI/NDW)
        """
        logger.info("\n" + "=" * 60)
        logger.info("Step 2: 阶段判断 (v2.0)")
        logger.info("=" * 60)
        
        # 获取市场整体数据（通过 DataHub）
        try:
            market_data = self.data_hub.get_all_market_metrics()
            ashare = AShareSpecificMetrics(
                ban_rate=market_data.get('ban_rate', 0.25),
                lhasa_ratio=market_data.get('lhasa_ratio', 0.20),
                max_consecutive_limit=market_data.get('max_consecutive_limit', 5),
                limit_up_count=market_data.get('limit_up_count', 65),
                yesterday_limit_return=market_data.get('yesterday_limit_return', 3.0)
            )
            self.market_metrics['trader_signal'] = market_data.get('trader_signal', '')
            self.market_metrics['traders_found'] = market_data.get('traders_found', {})
            self.market_metrics['xueqiu_tweet_count'] = market_data.get('xueqiu_tweet_count', 0)
            self.market_metrics['risk_level'] = market_data.get('risk_level', 'unknown')
        except Exception as e:
            logger.warning(f"获取市场数据失败，使用默认值: {e}")
            ashare = AShareSpecificMetrics(
                ban_rate=0.25, lhasa_ratio=0.20,
                max_consecutive_limit=5, limit_up_count=65,
                yesterday_limit_return=3.0
            )
        
        # 判断市场周期
        cycle, cycle_details = self.calculator.determine_market_cycle(ashare)
        
        self.market_metrics = {
            'cycle': cycle.value,
            'cycle_factor': CYCLE_FACTORS[cycle],
            'limit_up_count': ashare.limit_up_count,
            'max_consecutive_limit': ashare.max_consecutive_limit,
            'ban_rate': ashare.ban_rate,
            'lhasa_ratio': ashare.lhasa_ratio,
            'yesterday_return': ashare.yesterday_limit_return
        }
        
        logger.info(f"市场周期: {cycle.value}")
        logger.info(f"  涨停家数: {ashare.limit_up_count}")
        logger.info(f"  连板高度: {ashare.max_consecutive_limit}板")
        logger.info(f"  炸板率: {ashare.ban_rate*100:.1f}%")
        
        # v2.0: 尝试用NDE获取真实NIS/EDI/NDW
        nde_nis_cache = {}
        nde_edi_cache = {}
        nde_ndw_cache = {}
        if self.nde is not None:
            try:
                self.nde.collect_market_heat()
                for narrative in self.narratives:
                    name = narrative['name']
                    try:
                        nis_result = self.nde.calculate_nis(name)
                        edi_result = self.nde.calculate_edi(name)
                        ndw_result = self.nde.calculate_ndw(name)
                        if nis_result:
                            nde_nis_cache[name] = nis_result
                        if edi_result:
                            nde_edi_cache[name] = edi_result
                        if ndw_result:
                            nde_ndw_cache[name] = ndw_result
                    except Exception:
                        pass
                if nde_nis_cache:
                    logger.info(f"  NDE真实NIS: {len(nde_nis_cache)} 个叙事")
            except Exception as e:
                logger.warning(f"  NDE数据采集失败: {e}")
        
        # 对每个叙事计算信号
        self.signals = []
        
        for narrative in self.narratives:
            name = narrative['name']
            change_pct = narrative.get('change_pct', 0)
            heat_score = narrative.get('heat_score', 1)
            
            # v2.0: 优先使用NDE真实值
            real_nis = nde_nis_cache.get(name, {})
            real_edi = nde_edi_cache.get(name, {})
            real_ndw = nde_ndw_cache.get(name, {})
            
            if real_nis:
                nv = real_nis.get('nv', 0) * 300  # NDE的nv是0-1，映射到绝对值
                np_val = real_nis.get('np', 0)
                nei = real_nis.get('nei', 0.1)
            else:
                nv = min(change_pct * 20, 300)
                np_val = min(heat_score * 2, 10)
                nei = 0.3 if change_pct > 2 else (0.1 if change_pct > 0 else -0.1)
            
            narrative_metrics = NarrativeMetrics(
                nv=nv, np=np_val, nei=nei,
                npd=max(nv/10 - change_pct, 0),
                nri=heat_score * 10
            )
            
            if real_edi:
                diffusion = DiffusionMetrics(
                    speed=real_edi.get('speed', 0.3),
                    scope=real_edi.get('scope', 0.3),
                    depth=real_edi.get('depth', 0.3),
                    retail_ratio=real_edi.get('depth', 0.3)
                )
            else:
                diffusion = DiffusionMetrics(
                    speed=min(change_pct / 10, 1),
                    scope=min(heat_score / 5, 1),
                    depth=0.4, retail_ratio=0.3
                )
            
            price_data = {
                'price_change': change_pct,
                'price_momentum': change_pct / 2,
                'turnover_rate': 8,
                'winner_ratio': 0.4 if change_pct > 0 else 0.6,
                'prev_nv': nv * 0.8
            }
            
            signal = self.calculator.calculate_unified_signal(
                narrative_metrics, diffusion, ashare, price_data
            )
            
            sig_dict = {
                'name': name,
                'nis': signal.nis,
                'edi': signal.edi,
                'ndw': signal.ndw,
                'signal_score': signal.signal_score,
                'signal_level': signal.signal_level.value,
                'market_cycle': signal.market_cycle.value,
                'position_pct': signal.position_pct,
                'action': signal.action,
                'R0': signal.sirs_v.R0,
                'sirs_status': signal.sirs_v.status.value,
                'risk_level': signal.risk_level.value,
                'change_pct': change_pct,
                'stocks': [],
                'data_source': 'NDE' if real_nis else 'estimated'
            }
            
            # 如果NDE有真实NDW，覆盖
            if real_ndw and real_ndw.get('ndw', 0) > 0:
                sig_dict['ndw_real'] = real_ndw.get('ndw', 0)
                sig_dict['ndw_level'] = real_ndw.get('level', 'normal')
            
            self.signals.append(sig_dict)
        
        self.signals.sort(key=lambda x: x['signal_score'], reverse=True)
        
        logger.info(f"\n各叙事信号分析:")
        for sig in self.signals[:5]:
            src_tag = f"[{sig.get('data_source', '?')}]"
            logger.info(f"  {src_tag} [{sig['name']}] Score={sig['signal_score']:.3f} "
                       f"({sig['signal_level']}) R0={sig['R0']:.2f}")
        
        return self.signals
    
    # ==================== Step 3: 标的映射 ====================
    
    def step3_map_stocks(self, max_stocks_per_narrative: int = 5) -> List[Dict]:
        """
        Step 3: 标的映射
        
        为每个叙事获取相关股票标的
        """
        logger.info("\n" + "=" * 60)
        logger.info("Step 3: 标的映射")
        logger.info("=" * 60)
        
        for sig in self.signals:
            name = sig['name']
            try:
                stocks = self.discovery.get_narrative_stocks(name, max_stocks=max_stocks_per_narrative)
                sig['stocks'] = stocks
                
                if stocks:
                    stock_names = [s['name'] for s in stocks[:3]]
                    logger.info(f"  [{name}] -> {', '.join(stock_names)}...")
            except Exception as e:
                logger.warning(f"  [{name}] 获取股票失败: {e}")
                sig['stocks'] = []
        
        return self.signals
    
    # ==================== Step 4: 交易决策 ====================
    
    def step4_make_decisions(self) -> List[Dict]:
        """
        Step 4: 交易决策
        
        根据阶段和信号决定建仓/持有/卖出
        """
        logger.info("\n" + "=" * 60)
        logger.info("Step 4: 交易决策")
        logger.info("=" * 60)
        
        decisions = []
        
        # 1. 检查现有持仓的止损
        stop_loss_list = self.portfolio.check_stop_loss()
        for sl in stop_loss_list:
            decisions.append({
                'action': 'SELL',
                'code': sl['code'],
                'name': sl['name'],
                'reason': sl['reason'],
                'priority': 1  # 最高优先级
            })
            logger.info(f"[止损] {sl['name']}: {sl['reason']}")
        
        # 2. 检查现有持仓是否需要减仓（NDW预警）
        for code, pos in self.portfolio.positions.items():
            # 查找对应叙事的信号
            for sig in self.signals:
                if pos.narrative == sig['name']:
                    if sig['ndw'] > 0.6:
                        decisions.append({
                            'action': 'REDUCE',
                            'code': code,
                            'name': pos.name,
                            'reason': f"NDW预警: {sig['ndw']:.2f}",
                            'reduce_ratio': 0.5,
                            'priority': 2
                        })
                        logger.info(f"[减仓] {pos.name}: NDW预警")
                    break
        
        # 3. 寻找建仓机会
        for sig in self.signals:
            # 只在启动期/发酵期且信号足够时建仓
            if sig['signal_level'] in ['一级信号（强）', '一级信号（标准）', '二级信号']:
                if sig['market_cycle'] in ['启动期', '发酵期']:
                    if sig['stocks']:
                        # 选择板块内涨幅居中的股票（避免追高）
                        stocks = sig['stocks']
                        target_stock = stocks[min(1, len(stocks)-1)]  # 第2只或最后1只
                        
                        decisions.append({
                            'action': 'BUY',
                            'code': target_stock['code'],
                            'name': target_stock['name'],
                            'price': target_stock['price'],
                            'narrative': sig['name'],
                            'position_pct': sig['position_pct'],
                            'reason': f"{sig['name']}{sig['market_cycle']}，Score={sig['signal_score']:.2f}",
                            'priority': 3
                        })
                        logger.info(f"[建仓] {target_stock['name']}: {sig['name']}，仓位{sig['position_pct']*100:.0f}%")
        
        # 按优先级排序
        decisions.sort(key=lambda x: x['priority'])
        
        return decisions
    
    # ==================== Step 5: 模拟执行 ====================
    
    def step5_execute_trades(self, decisions: List[Dict], dry_run: bool = False):
        """
        Step 5: 模拟执行
        
        在模拟账户中执行交易决策
        """
        logger.info("\n" + "=" * 60)
        logger.info("Step 5: 模拟执行" + (" (Dry Run)" if dry_run else ""))
        logger.info("=" * 60)
        
        if dry_run:
            logger.info("Dry Run 模式，不实际执行")
            for d in decisions:
                logger.info(f"  [{d['action']}] {d.get('name', '')} - {d.get('reason', '')}")
            return
        
        for d in decisions:
            action = d['action']
            
            if action == 'SELL':
                # 全部卖出
                self.portfolio.sell(
                    code=d['code'],
                    price=d.get('price', 0),  # 需要实时价格
                    reason=d['reason']
                )
            
            elif action == 'REDUCE':
                # 减仓
                if d['code'] in self.portfolio.positions:
                    pos = self.portfolio.positions[d['code']]
                    sell_shares = int(pos.shares * d['reduce_ratio'] / 100) * 100
                    self.portfolio.sell(
                        code=d['code'],
                        price=pos.current_price,
                        shares=sell_shares,
                        reason=d['reason']
                    )
            
            elif action == 'BUY':
                # 建仓
                if d['price'] > 0:
                    amount = self.portfolio.total_value * d['position_pct']
                    self.portfolio.buy(
                        code=d['code'],
                        name=d['name'],
                        price=d['price'],
                        amount=amount,
                        narrative=d['narrative'],
                        reason=d['reason']
                    )
        
        # 打印持仓汇总
        self.portfolio.print_summary()
    
    # ==================== 完整运行 ====================
    
    def run(self, dry_run: bool = False, open_report: bool = True):
        """
        运行完整流水线
        """
        logger.info("\n" + "=" * 70)
        logger.info("       叙事经济学 A股交易系统 - 完整流水线")
        logger.info("=" * 70)
        logger.info(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Step 1: 叙事发现
        self.step1_discover_narratives()
        
        # Step 2: 阶段判断
        self.step2_analyze_stages()
        
        # Step 3: 标的映射
        self.step3_map_stocks()
        
        # Step 4: 交易决策
        decisions = self.step4_make_decisions()
        
        # Step 5: 模拟执行
        self.step5_execute_trades(decisions, dry_run=dry_run)
        
        # 生成报告
        logger.info("\n正在生成可视化报告...")
        html = generate_html_report(self.signals, self.market_metrics)
        filepath = save_report(html, f"pipeline_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
        
        if open_report:
            import webbrowser
            webbrowser.open('file://' + os.path.abspath(filepath))
        
        logger.info("\n" + "=" * 70)
        logger.info("流水线运行完成！")
        logger.info(f"报告路径: {filepath}")
        logger.info("=" * 70)
        
        return {
            'narratives': self.narratives,
            'signals': self.signals,
            'decisions': decisions,
            'portfolio': self.portfolio.get_summary()
        }


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='叙事经济学交易流水线')
    parser.add_argument('--dry-run', action='store_true', help='Dry Run模式，不实际执行交易')
    parser.add_argument('--no-open', action='store_true', help='不自动打开报告')
    args = parser.parse_args()
    
    pipeline = TradingPipeline(initial_capital=1000000)
    pipeline.run(dry_run=args.dry_run, open_report=not args.no_open)


if __name__ == "__main__":
    main()
