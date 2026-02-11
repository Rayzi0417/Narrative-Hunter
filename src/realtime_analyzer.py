"""
实时数据分析器 v2.0 - 获取今日真实数据并按叙事分组分析（LLM增强版）

v2.0 变更:
- 从 NARRATIVE_KNOWLEDGE (60叙事) 自动加载关键词
- 不再硬编码12个叙事
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import json
import logging

from data_cache import get_cache, DataCache

logger = logging.getLogger(__name__)

# 从 NARRATIVE_KNOWLEDGE 加载60叙事关键词
try:
    from narrative_data_engine import NARRATIVE_KNOWLEDGE
    _HAS_NK = True
except ImportError:
    _HAS_NK = False
    NARRATIVE_KNOWLEDGE = {}


def _build_narrative_keywords() -> Dict[str, List[str]]:
    """从 NARRATIVE_KNOWLEDGE 自动构建关键词字典"""
    if _HAS_NK and NARRATIVE_KNOWLEDGE:
        kw_dict = {}
        for name, info in NARRATIVE_KNOWLEDGE.items():
            keywords = list(info.get('keywords', []))
            if name not in keywords:
                keywords.append(name)
            kw_dict[name] = keywords
        return kw_dict
    # fallback
    return {
        '黄金避险': ['黄金', '金矿', '贵金属', '金价', '避险'],
        'AI硬件-算力芯片': ['算力', 'GPU', 'AI芯片', '训练芯片'],
        '人形机器人-整机': ['机器人', '人形', '具身智能'],
        '半导体': ['芯片', '半导体', '晶圆', '封测', '光刻'],
        '新能源车': ['新能源车', '电动车', '充电桩'],
        '军工装备': ['军工', '国防', '航空', '航天'],
        '医药创新': ['创新药', '生物医药', 'GLP-1'],
        '低空经济': ['低空', '无人机', 'eVTOL'],
    }


class RealtimeAnalyzer:
    """实时数据分析器 v2.0（LLM增强版, 60叙事覆盖）"""
    
    def __init__(self, use_llm: bool = True):
        self.cache = get_cache()
        self.use_llm = use_llm
        self._llm = None
        self.trade_date = datetime.now().strftime('%Y%m%d')
        self.narratives = {}  # 存储发现的叙事
        
        # 叙事关键词映射 (v2.0: 自动从60叙事知识加载)
        self.narrative_keywords = _build_narrative_keywords()
        logger.info(f"RealtimeAnalyzer: 加载 {len(self.narrative_keywords)} 个叙事关键词")
        
        # 知名游资席位
        self.famous_traders = {
            '赵老哥': ['国泰君安上海江苏路', '中信证券上海溧阳路'],
            '炒股养家': ['国信证券深圳泰然九路', '中信建投杭州凤起路'],
            '章盟主': ['国泰君安成都北一环路', '中信证券杭州延安路'],
            '作手新一': ['华鑫证券上海宛平南路', '华鑫证券上海分公司'],
            '方新侠': ['光大证券宁波解放南路', '东方财富拉萨金珠西路'],
            '小鳄鱼': ['东方证券上海浦东新区银城中路'],
            '乔帮主': ['中信建投北京朝阳门北大街'],
        }
        
        # 拉萨系营业部
        self.lhasa_branches = ['拉萨', '西藏', '东方财富拉萨']
    
    @property
    def llm(self):
        """懒加载LLM接口"""
        if self._llm is None and self.use_llm:
            try:
                from llm_interface import get_llm
                self._llm = get_llm()
                if not self._llm.is_available():
                    logger.info("LLM不可用，将使用纯规则模式")
                    self._llm = None
            except Exception as e:
                logger.warning(f"LLM加载失败: {e}")
                self._llm = None
        return self._llm
    
    def fetch_limit_up_stocks(self) -> pd.DataFrame:
        """获取今日涨停股（带缓存）"""
        print(f"\n📈 获取涨停股数据 [{self.trade_date}]...")
        
        # 尝试从缓存获取
        cached = self.cache.get_cached_data('limit_up', self.trade_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取 {len(cached)} 只涨停股")
            return cached
        
        # 从网络获取
        try:
            df = ak.stock_zt_pool_em(date=self.trade_date)
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 只涨停股")
                # 保存到缓存
                self.cache.save_cached_data('limit_up', self.trade_date, df, 
                                           expire_hours=12, source='akshare')
                return df
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame()
    
    def get_latest_lhb_date(self) -> str:
        """获取最近可用的龙虎榜日期"""
        now = datetime.now()
        # 如果是下午17:30之后，尝试获取当天的
        if now.hour >= 17 and now.minute >= 30:
            return self.trade_date
        
        # 否则获取前一天的（简单处理，实际应考虑交易日历）
        # 这里先简单回溯，直到获取到数据
        dt = datetime.strptime(self.trade_date, '%Y%m%d')
        for i in range(1, 10):
            prev_date = (dt - timedelta(days=i)).strftime('%Y%m%d')
            # 周末跳过
            if datetime.strptime(prev_date, '%Y%m%d').weekday() >= 5:
                continue
            return prev_date
        return self.trade_date

    def fetch_lhb_data(self) -> Tuple[pd.DataFrame, str]:
        """获取龙虎榜数据（智能匹配日期）"""
        target_date = self.get_latest_lhb_date()
        print(f"\n🐉 获取龙虎榜数据 [{target_date}]...")
        
        cached = self.cache.get_cached_data('lhb', target_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取")
            return cached, target_date
        
        try:
            # 龙虎榜明细
            df = ak.stock_lhb_detail_em(
                start_date=target_date, 
                end_date=target_date
            )
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 条龙虎榜记录")
                self.cache.save_cached_data('lhb', target_date, df,
                                           expire_hours=24, source='akshare')
                return df, target_date
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame(), target_date
    
    def fetch_active_branches(self, target_date: str) -> pd.DataFrame:
        """获取活跃营业部数据"""
        print(f"\n🏢 获取活跃营业部数据 [{target_date}]...")
        
        cached = self.cache.get_cached_data('active_branches', target_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取")
            return cached
        
        try:
            df = ak.stock_lhb_hyyyb_em(start_date=target_date, end_date=target_date)
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 个活跃营业部")
                self.cache.save_cached_data('active_branches', target_date, df,
                                           expire_hours=24, source='akshare')
                return df
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame()
    
    def fetch_continuous_limit_up(self) -> pd.DataFrame:
        """获取连板股数据"""
        print(f"\n🔥 获取连板股数据...")
        
        cached = self.cache.get_cached_data('continuous_limit', self.trade_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取")
            return cached
        
        try:
            df = ak.stock_zt_pool_strong_em(date=self.trade_date)
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 只强势股")
                self.cache.save_cached_data('continuous_limit', self.trade_date, df,
                                           expire_hours=12, source='akshare')
                return df
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame()
    
    def fetch_hot_stocks(self) -> pd.DataFrame:
        """获取东财人气榜"""
        print(f"\n🔥 获取人气榜数据...")
        
        cached = self.cache.get_cached_data('hot_stocks', self.trade_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取")
            return cached
        
        try:
            df = ak.stock_hot_rank_em()
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 只热门股")
                self.cache.save_cached_data('hot_stocks', self.trade_date, df,
                                           expire_hours=1, source='akshare')
                return df
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame()
    
    def fetch_xueqiu_hot(self) -> pd.DataFrame:
        """获取雪球热股"""
        print(f"\n❄️ 获取雪球热股数据...")
        
        cached = self.cache.get_cached_data('xueqiu_hot', self.trade_date)
        if cached is not None and not cached.empty:
            print(f"  ✅ 从缓存获取")
            return cached
        
        try:
            df = ak.stock_hot_follow_xq(symbol="最热门")
            if df is not None and not df.empty:
                print(f"  ✅ 从网络获取 {len(df)} 只雪球热股")
                self.cache.save_cached_data('xueqiu_hot', self.trade_date, df,
                                           expire_hours=1, source='akshare')
                return df
        except Exception as e:
            print(f"  ❌ 获取失败: {e}")
        
        return pd.DataFrame()
    
    def identify_narratives_from_stocks(self, limit_up_df: pd.DataFrame) -> Dict[str, List]:
        """从涨停股中识别叙事（基于行业分类）"""
        print(f"\n🔍 从涨停股识别叙事...")
        
        narratives = {}
        
        if limit_up_df.empty:
            return narratives
        
        # 获取列名
        name_col = '名称' if '名称' in limit_up_df.columns else None
        code_col = '代码' if '代码' in limit_up_df.columns else None
        industry_col = '所属行业' if '所属行业' in limit_up_df.columns else None
        continuous_col = '连板数' if '连板数' in limit_up_df.columns else None
        
        if name_col is None:
            print("  ⚠️ 无法识别股票名称列")
            return narratives
        
        # 行业到叙事的映射（更准确）
        industry_narrative_map = {
            '农牧饲渔': '农业种业',
            '通信设备': '通信设备',
            '文化传媒': '文化传媒',
            '消费电子': '消费电子',
            '酿酒行业': '白酒消费',
            '煤炭行业': '煤炭能源',
            '化学制品': '化工材料',
            '化学原料': '化工材料',
            '半导体': '半导体芯片',
            '电子元件': '电子元件',
            '计算机': '人工智能',
            '软件服务': '软件信息',
            '互联网服': '互联网',
            '汽车零部': '汽车零部件',
            '新能源': '新能源',
            '光伏设备': '光伏新能源',
            '锂电池': '锂电新能源',
            '军工': '军工国防',
            '航空航天': '航空航天',
            '医药生物': '医药生物',
            '贵金属': '黄金贵金属',
            '石油石化': '石油能源',
        }
        
        # 方法1: 基于行业分类统计
        if industry_col:
            industry_counts = limit_up_df[industry_col].value_counts()
            
            for industry, count in industry_counts.items():
                if count >= 2:  # 至少2只涨停才算叙事
                    # 映射到叙事名称
                    narrative_name = industry_narrative_map.get(industry, industry)
                    
                    # 获取该行业的股票
                    industry_stocks = limit_up_df[limit_up_df[industry_col] == industry]
                    matched_stocks = []
                    
                    for idx, row in industry_stocks.iterrows():
                        stock_info = {
                            'code': str(row[code_col]) if code_col else '',
                            'name': str(row[name_col]),
                            'industry': industry,
                            'continuous': int(row[continuous_col]) if continuous_col and pd.notna(row[continuous_col]) else 1
                        }
                        matched_stocks.append(stock_info)
                    
                    # 按连板数排序
                    matched_stocks.sort(key=lambda x: x['continuous'], reverse=True)
                    
                    if narrative_name in narratives:
                        narratives[narrative_name].extend(matched_stocks)
                    else:
                        narratives[narrative_name] = matched_stocks
                    
                    max_cont = max(s['continuous'] for s in matched_stocks)
                    print(f"  📌 {narrative_name}: {len(matched_stocks)}只涨停 (最高{max_cont}连板) - {[s['name'] for s in matched_stocks[:3]]}")
        
        # 方法2: 补充检查股票名称关键词
        for narrative, keywords in self.narrative_keywords.items():
            if narrative in narratives:
                continue  # 已经通过行业识别到了
            
            matched_stocks = []
            for idx, row in limit_up_df.iterrows():
                stock_name = str(row[name_col])
                
                for keyword in keywords:
                    if keyword in stock_name:
                        matched_stocks.append({
                            'code': str(row[code_col]) if code_col else '',
                            'name': stock_name,
                            'keyword': keyword,
                            'continuous': int(row[continuous_col]) if continuous_col and pd.notna(row[continuous_col]) else 1
                        })
                        break
            
            if len(matched_stocks) >= 2:
                narratives[narrative] = matched_stocks
                print(f"  📌 {narrative}: {len(matched_stocks)}只 (关键词匹配) - {[s['name'] for s in matched_stocks[:3]]}")
        
        return narratives
    
    def analyze_lhasa_ratio(self, lhb_df: pd.DataFrame, branches_df: pd.DataFrame) -> Dict:
        """分析拉萨系占比"""
        result = {
            'total_amount': 0,
            'lhasa_amount': 0,
            'lhasa_ratio': 0,
            'lhasa_branches': [],
            'interpretation': ''
        }
        
        # 从活跃营业部分析
        if branches_df is not None and not branches_df.empty:
            # 找营业部名称列
            branch_col = None
            for col in ['营业部名称', '营业部', 'branch_name']:
                if col in branches_df.columns:
                    branch_col = col
                    break
            
            amount_col = None
            for col in ['买入金额', '成交金额', 'amount']:
                if col in branches_df.columns:
                    amount_col = col
                    break
            
            if branch_col and amount_col:
                total = branches_df[amount_col].sum()
                lhasa_mask = branches_df[branch_col].str.contains('|'.join(self.lhasa_branches), na=False)
                lhasa_amount = branches_df[lhasa_mask][amount_col].sum()
                
                result['total_amount'] = float(total)
                result['lhasa_amount'] = float(lhasa_amount)
                result['lhasa_ratio'] = float(lhasa_amount / total * 100) if total > 0 else 0
                result['lhasa_branches'] = branches_df[lhasa_mask][branch_col].tolist()
        
        # 解读
        ratio = result['lhasa_ratio']
        if ratio > 30:
            result['interpretation'] = '🔴 拉萨系占比极高，散户情绪过热，需警惕风险'
        elif ratio > 15:
            result['interpretation'] = '🟡 拉萨系占比较高，市场情绪活跃'
        elif ratio > 5:
            result['interpretation'] = '🟢 拉萨系占比适中，散户参与度正常'
        else:
            result['interpretation'] = '⚪ 拉萨系占比低，机构主导行情'
        
        return result
    
    def identify_famous_traders(self, lhb_df: pd.DataFrame, branches_df: pd.DataFrame) -> List[Dict]:
        """识别知名游资动向"""
        famous_moves = []
        
        # 合并两个数据源
        dfs_to_check = []
        if lhb_df is not None and not lhb_df.empty:
            dfs_to_check.append(lhb_df)
        if branches_df is not None and not branches_df.empty:
            dfs_to_check.append(branches_df)
        
        for df in dfs_to_check:
            branch_col = None
            for col in ['营业部名称', '买方营业部', '营业部']:
                if col in df.columns:
                    branch_col = col
                    break
            
            if branch_col is None:
                continue
            
            for trader_name, branches in self.famous_traders.items():
                for branch in branches:
                    mask = df[branch_col].str.contains(branch, na=False)
                    if mask.any():
                        for idx, row in df[mask].iterrows():
                            move = {
                                'trader': trader_name,
                                'branch': row[branch_col],
                                'stock_name': row.get('名称', row.get('股票名称', '')),
                                'stock_code': row.get('代码', row.get('股票代码', '')),
                            }
                            
                            # 判断买卖方向
                            if '买入' in str(row.get('买入金额', 0)) or float(row.get('买入金额', 0) or 0) > 0:
                                move['direction'] = '买入'
                                move['amount'] = float(row.get('买入金额', 0) or 0)
                            else:
                                move['direction'] = '卖出'
                                move['amount'] = float(row.get('卖出金额', 0) or 0)
                            
                            famous_moves.append(move)
        
        return famous_moves
    
    def calculate_narrative_indicators(self, narrative: str, stocks: List[Dict], 
                                       limit_up_df: pd.DataFrame, hot_df: pd.DataFrame) -> Dict:
        """计算单个叙事的各项指标"""
        indicators = {
            'stock_count': len(stocks),
            'heat_score': 0,
            'nis_score': 0,  # 叙事强度
            'edi_score': 0,  # 情绪扩散
            'ndw_score': 0,  # 叙事瓦解预警
            'r0_value': 0,   # 传播系数
            'stage': '',     # 阶段判断
            'risk_level': '',
            'action': '',
            'details': {}
        }
        
        # 基础热度 = 涨停股数量 × 10
        indicators['heat_score'] = len(stocks) * 10
        
        # 检查是否有连板股
        continuous_count = 0
        max_continuous = 0
        if not limit_up_df.empty:
            for col in ['连板数', '涨停统计', '连续涨停天数']:
                if col in limit_up_df.columns:
                    stock_codes = [s['code'] for s in stocks]
                    code_col = None
                    for c in ['代码', '股票代码']:
                        if c in limit_up_df.columns:
                            code_col = c
                            break
                    if code_col:
                        for code in stock_codes:
                            mask = limit_up_df[code_col].astype(str).str.contains(str(code).replace('.', ''))
                            if mask.any():
                                cont = limit_up_df[mask][col].max()
                                if pd.notna(cont):
                                    continuous_count += 1
                                    max_continuous = max(max_continuous, int(cont))
                    break
        
        indicators['details']['continuous_count'] = continuous_count
        indicators['details']['max_continuous'] = max_continuous
        
        # 热度加成
        if max_continuous >= 5:
            indicators['heat_score'] += 50
        elif max_continuous >= 3:
            indicators['heat_score'] += 30
        
        # NIS计算（简化版）
        # NIS = 涨停数 × 0.3 + 连板高度 × 0.4 + 热度排名加分 × 0.3
        nis_base = len(stocks) * 0.3 + max_continuous * 0.4
        
        # 检查人气榜
        if hot_df is not None and not hot_df.empty:
            stock_names = [s['name'] for s in stocks]
            name_col = None
            for col in ['股票名称', '名称']:
                if col in hot_df.columns:
                    name_col = col
                    break
            if name_col:
                hot_count = sum(1 for name in stock_names 
                              if any(name in str(n) for n in hot_df[name_col].tolist()[:50]))
                nis_base += hot_count * 0.3
        
        indicators['nis_score'] = min(100, nis_base * 10)
        
        # EDI计算（情绪扩散）
        # 简化：涨停股数量越多，扩散越广
        indicators['edi_score'] = min(100, len(stocks) * 8)
        
        # R0计算（传播系数）
        # R0 = β/γ，这里简化为：涨停数/历史平均涨停数
        indicators['r0_value'] = len(stocks) / 3.0  # 假设平均每个叙事3只涨停
        
        # 阶段判断
        if indicators['r0_value'] > 3:
            indicators['stage'] = '高潮期'
            indicators['risk_level'] = 'high'
        elif indicators['r0_value'] > 1.5:
            indicators['stage'] = '发酵期'
            indicators['risk_level'] = 'medium'
        elif indicators['r0_value'] > 0.8:
            indicators['stage'] = '启动期'
            indicators['risk_level'] = 'low'
        else:
            indicators['stage'] = '萌芽期'
            indicators['risk_level'] = 'low'
        
        # NDW计算（瓦解预警）
        # 简化：高潮期后期警惕
        if indicators['stage'] == '高潮期' and max_continuous > 5:
            indicators['ndw_score'] = 70  # 高预警
        elif indicators['stage'] == '高潮期':
            indicators['ndw_score'] = 50
        else:
            indicators['ndw_score'] = 20
        
        # 交易建议
        if indicators['stage'] == '启动期' and indicators['ndw_score'] < 40:
            indicators['action'] = '可建仓'
        elif indicators['stage'] == '发酵期' and indicators['ndw_score'] < 50:
            indicators['action'] = '持有/轻仓加'
        elif indicators['stage'] == '高潮期' and indicators['ndw_score'] < 60:
            indicators['action'] = '谨慎持有'
        elif indicators['ndw_score'] >= 60:
            indicators['action'] = '减仓/观望'
        else:
            indicators['action'] = '观察中'
        
        # ===== LLM增强：叙事阶段精确分类 =====
        if self.llm is not None:
            try:
                stage_result = self.llm.classify_narrative_stage(narrative, {
                    '涨停家数': len(stocks),
                    '最高连板': max_continuous,
                    '热度评分': indicators['heat_score'],
                    '龙头股': stocks[0]['name'] if stocks else '无',
                })
                
                if stage_result.stage:
                    indicators['llm_stage'] = stage_result.stage
                    indicators['llm_evidence'] = stage_result.evidence
                    indicators['llm_risk_factors'] = stage_result.risk_factors
                    indicators['llm_next_trigger'] = stage_result.next_stage_trigger
                    indicators['llm_confidence'] = stage_result.confidence
                    
                    # 如果LLM判断与规则判断不一致，记录差异
                    if stage_result.stage != indicators['stage']:
                        indicators['stage_divergence'] = True
                        indicators['stage_note'] = f"规则: {indicators['stage']} vs LLM: {stage_result.stage}"
            except Exception as e:
                logger.debug(f"LLM阶段分类失败: {e}")
        
        return indicators
    
    def run_analysis(self) -> Dict:
        """运行完整分析"""
        print("=" * 60)
        print(f"📊 Narrative Hunter 实时分析")
        print(f"📅 交易日期: {self.trade_date}")
        print(f"⏰ 分析时间: {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 60)
        
        results = {
            'trade_date': self.trade_date,
            'analysis_time': datetime.now().isoformat(),
            'narratives': {},
            'market_overview': {},
            'famous_traders': [],
            'lhasa_analysis': {},
            'raw_data': {}
        }
        
        # 1. 获取基础数据
        limit_up_df = self.fetch_limit_up_stocks()
        lhb_df, lhb_date = self.fetch_lhb_data()  # 获取最近可用的龙虎榜及日期
        branches_df = self.fetch_active_branches(lhb_date)
        continuous_df = self.fetch_continuous_limit_up()
        hot_df = self.fetch_hot_stocks()
        xueqiu_df = self.fetch_xueqiu_hot()
        
        # 保存原始数据引用
        results['raw_data'] = {
            'limit_up_count': len(limit_up_df) if not limit_up_df.empty else 0,
            'lhb_count': len(lhb_df) if not lhb_df.empty else 0,
            'lhb_date': lhb_date,
            'hot_count': len(hot_df) if not hot_df.empty else 0,
        }
        
        # 2. 市场概览
        print("\n" + "=" * 60)
        print("📈 市场概览")
        print("=" * 60)
        
        market_overview = {
            'limit_up_count': len(limit_up_df) if not limit_up_df.empty else 0,
            'interpretation': ''
        }
        
        if market_overview['limit_up_count'] > 100:
            market_overview['interpretation'] = '🔥 市场极度活跃，涨停潮'
        elif market_overview['limit_up_count'] > 60:
            market_overview['interpretation'] = '🟢 市场活跃，做多情绪浓'
        elif market_overview['limit_up_count'] > 30:
            market_overview['interpretation'] = '🟡 市场正常，结构性机会'
        else:
            market_overview['interpretation'] = '⚪ 市场清淡，宜观望'
        
        print(f"  涨停家数: {market_overview['limit_up_count']}")
        print(f"  市场解读: {market_overview['interpretation']}")
        results['market_overview'] = market_overview
        
        # 3. 拉萨系分析
        print("\n" + "=" * 60)
        print(f"🏢 拉萨系资金分析 (数据日期: {lhb_date})")
        print("=" * 60)
        
        lhasa_result = self.analyze_lhasa_ratio(lhb_df, branches_df)
        lhasa_result['date'] = lhb_date  # 记录数据日期
        print(f"  总成交额: {lhasa_result['total_amount']/1e8:.2f}亿")
        print(f"  拉萨系金额: {lhasa_result['lhasa_amount']/1e8:.2f}亿")
        print(f"  拉萨系占比: {lhasa_result['lhasa_ratio']:.2f}%")
        print(f"  解读: {lhasa_result['interpretation']}")
        results['lhasa_analysis'] = lhasa_result
        
        # 4. 知名游资动向
        print("\n" + "=" * 60)
        print(f"🎯 知名游资动向 (数据日期: {lhb_date})")
        print("=" * 60)
        
        famous_moves = self.identify_famous_traders(lhb_df, branches_df)
        
        # 关联今日表现
        print("  正在关联今日表现...")
        limit_up_codes = set()
        if not limit_up_df.empty:
            code_col = '代码' if '代码' in limit_up_df.columns else None
            if code_col:
                limit_up_codes = set(limit_up_df[code_col].astype(str).tolist())

        for move in famous_moves:
            stock_code = str(move.get('stock_code', ''))
            is_limit_up = stock_code in limit_up_codes
            move['today_performance'] = '涨停🔥' if is_limit_up else '未涨停'
            move['data_date'] = lhb_date

        if famous_moves:
            for move in famous_moves[:10]:
                direction_emoji = '🟢' if move['direction'] == '买入' else '🔴'
                perf_str = f" -> 今日{move['today_performance']}" if move['today_performance'] == '涨停🔥' else ""
                print(f"  {direction_emoji} {move['trader']}: {move['direction']} {move['stock_name']} ({move['amount']/1e4:.0f}万){perf_str}")
        else:
            print("  未发现知名游资席位活动")
        results['famous_traders'] = famous_moves
        
        # 5. 叙事识别与分析
        print("\n" + "=" * 60)
        print("🎭 叙事识别与分析")
        print("=" * 60)
        
        narratives = self.identify_narratives_from_stocks(limit_up_df)
        
        if narratives:
            for narrative, stocks in narratives.items():
                print(f"\n{'─' * 50}")
                print(f"📌 叙事: {narrative}")
                print(f"{'─' * 50}")
                
                # 计算该叙事的各项指标
                indicators = self.calculate_narrative_indicators(
                    narrative, stocks, limit_up_df, hot_df
                )
                
                # 显示股票列表
                print(f"  相关股票 ({len(stocks)}只):")
                for s in stocks[:5]:
                    print(f"    • {s['name']} ({s['code']})")
                if len(stocks) > 5:
                    print(f"    ... 还有 {len(stocks)-5} 只")
                
                # 显示指标
                print(f"\n  📊 指标分析:")
                print(f"    • 热度评分: {indicators['heat_score']:.0f}")
                print(f"    • NIS(叙事强度): {indicators['nis_score']:.1f}")
                print(f"    • EDI(情绪扩散): {indicators['edi_score']:.1f}")
                print(f"    • R0(传播系数): {indicators['r0_value']:.2f}")
                print(f"    • NDW(瓦解预警): {indicators['ndw_score']:.0f}")
                print(f"    • 连板高度: {indicators['details'].get('max_continuous', 0)}板")
                
                # 阶段判断
                stage_emoji = {'萌芽期': '🌱', '启动期': '🚀', '发酵期': '🔥', '高潮期': '💥'}.get(indicators['stage'], '❓')
                print(f"\n  🎯 阶段判断: {stage_emoji} {indicators['stage']}")
                print(f"  ⚠️ 风险等级: {indicators['risk_level'].upper()}")
                print(f"  💡 操作建议: {indicators['action']}")
                
                # 保存到结果
                results['narratives'][narrative] = {
                    'stocks': stocks,
                    'indicators': indicators
                }
                
                # 保存到数据库
                self.cache.save_narrative(self.trade_date, {
                    'name': narrative,
                    'source': 'limit_up_analysis',
                    'heat_score': indicators['heat_score'],
                    'stock_count': len(stocks),
                    'stocks': stocks,
                    'indicators': indicators,
                    'stage': indicators['stage']
                })
                
                self.cache.save_trading_signal(self.trade_date, narrative, indicators)
        else:
            print("  未从涨停股中识别出明显叙事")
        
        # 6. LLM增强分析
        if self.llm is not None and narratives:
            print("\n" + "=" * 60)
            print("🤖 LLM深度分析")
            print("=" * 60)
            
            # 6a. 产业链推理（对热度最高的叙事）
            top_narratives = sorted(
                results['narratives'].items(),
                key=lambda x: x[1]['indicators']['heat_score'],
                reverse=True
            )[:3]
            
            for name, data in top_narratives:
                try:
                    print(f"\n  🔗 [{name}] 产业链分析:")
                    mapping = self.llm.narrative_to_stocks(name)
                    if mapping.supply_chain:
                        for chain in mapping.supply_chain:
                            layer = chain.get('layer', '?')
                            desc = chain.get('description', '')
                            companies = chain.get('companies', [])
                            print(f"    {layer}: {desc} → {companies}")
                        data['llm_supply_chain'] = mapping.supply_chain
                        data['llm_top_picks'] = mapping.top_picks
                        data['llm_logic'] = mapping.logic
                except Exception as e:
                    print(f"    分析失败: {e}")
            
            results['llm_available'] = True
        else:
            results['llm_available'] = False
        
        # 7. 缓存统计
        print("\n" + "=" * 60)
        print("💾 数据缓存状态")
        print("=" * 60)
        stats = self.cache.get_cache_stats()
        print(f"  数据缓存条数: {stats.get('data_cache', 0)}")
        print(f"  叙事记录数: {stats.get('narratives', 0)}")
        print(f"  交易信号数: {stats.get('trading_signals', 0)}")
        print(f"  最后更新: {stats.get('last_update', 'Never')}")
        
        return results


def main():
    """主函数"""
    analyzer = RealtimeAnalyzer()
    results = analyzer.run_analysis()
    
    # 保存分析结果到JSON
    output_path = f"output/analysis_{analyzer.trade_date}.json"
    import os
    os.makedirs("output", exist_ok=True)
    
    # 转换结果为可序列化格式
    def convert_to_serializable(obj):
        if isinstance(obj, pd.DataFrame):
            return obj.to_dict('records')
        elif isinstance(obj, (pd.Timestamp, datetime)):
            return obj.isoformat()
        elif isinstance(obj, dict):
            return {k: convert_to_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_to_serializable(i) for i in obj]
        return obj
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(convert_to_serializable(results), f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ 分析结果已保存至: {output_path}")
    
    return results


if __name__ == "__main__":
    main()
