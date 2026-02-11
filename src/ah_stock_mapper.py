# -*- coding: utf-8 -*-
"""
A/H股映射选股模块
=================
核心功能:
1. 获取AH双重上市股票列表及实时价格
2. 计算AH溢价率 (A股相对H股的溢/折价比例)
3. 识别深度折价的港股标的 (套利/估值修复机会)
4. 将活跃叙事映射到AH标的 (叙事+低估双重驱动)
5. 美股产业链→A股映射

数据来源:
- AH港股实时: akshare stock_zh_ah_spot()
- A股实时: akshare stock_zh_a_spot_em()
- 汇率: akshare currency_boc_sina() 或硬编码

AH溢价公式:
  AH溢价率(%) = (A股价格 / (H股价格 × 港币/人民币汇率) - 1) × 100
  正值 = A股贵(H股折价); 负值 = H股贵(A股折价)
"""

import sys
import os
import logging
from datetime import datetime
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


# ==================== AH股代码映射表 ====================
# 港股代码 -> A股代码 (手动维护的核心映射)
# 按行业分类，便于叙事关联

AH_CODE_MAPPING = {
    # 半导体/科技
    '00981': {'a_code': '688981', 'name': '中芯国际', 'sector': '半导体'},
    '01347': {'a_code': '688347', 'name': '华虹半导体', 'sector': '半导体'},
    '03986': {'a_code': '603986', 'name': '兆易创新', 'sector': '半导体'},
    '06809': {'a_code': '688008', 'name': '澜起科技', 'sector': '半导体'},
    '01385': {'a_code': '688126', 'name': '上海复旦', 'sector': '半导体'},
    '00501': {'a_code': '688518', 'name': '豪威集团', 'sector': '半导体'},
    '01304': {'a_code': '688036', 'name': '峰岹科技', 'sector': '半导体'},
    '02676': {'a_code': '688052', 'name': '纳芯微', 'sector': '半导体'},
    '02631': {'a_code': '688234', 'name': '天岳先进', 'sector': '半导体'},
    
    # 新能源/汽车
    '03750': {'a_code': '300750', 'name': '宁德时代', 'sector': '新能源'},
    '01211': {'a_code': '002594', 'name': '比亚迪', 'sector': '新能源车'},
    '09927': {'a_code': '601127', 'name': '赛力斯', 'sector': '新能源车'},
    '02333': {'a_code': '601633', 'name': '长城汽车', 'sector': '新能源车'},
    '02238': {'a_code': '601238', 'name': '广汽集团', 'sector': '新能源车'},
    '01772': {'a_code': '002460', 'name': '赣锋锂业', 'sector': '锂电池'},
    '09696': {'a_code': '002466', 'name': '天齐锂业', 'sector': '锂电池'},
    '02208': {'a_code': '002202', 'name': '金风科技', 'sector': '风电'},
    '06865': {'a_code': '601865', 'name': '福莱特玻璃', 'sector': '光伏'},
    '02865': {'a_code': '002865', 'name': '钧达股份', 'sector': '光伏'},
    '02402': {'a_code': '688339', 'name': '亿华通', 'sector': '氢能'},
    
    # 医药
    '02359': {'a_code': '603259', 'name': '药明康德', 'sector': '医药'},
    '01276': {'a_code': '600276', 'name': '恒瑞医药', 'sector': '医药'},
    '06160': {'a_code': '688235', 'name': '百济神州', 'sector': '创新药'},
    '03347': {'a_code': '300347', 'name': '泰格医药', 'sector': '医药'},
    '03759': {'a_code': '300759', 'name': '康龙化成', 'sector': '医药'},
    '06821': {'a_code': '688366', 'name': '凯莱英', 'sector': '医药'},
    '02196': {'a_code': '600196', 'name': '复星医药', 'sector': '医药'},
    '01877': {'a_code': '688180', 'name': '君实生物', 'sector': '创新药'},
    '06185': {'a_code': '688185', 'name': '康希诺生物', 'sector': '疫苗'},
    
    # 消费
    '09980': {'a_code': '605499', 'name': '东鹏饮料', 'sector': '消费'},
    '02648': {'a_code': '603345', 'name': '安井食品', 'sector': '食品'},
    '03288': {'a_code': '603288', 'name': '海天味业', 'sector': '食品'},
    '00168': {'a_code': '600600', 'name': '青岛啤酒', 'sector': '食品'},
    '01880': {'a_code': '601888', 'name': '中国中免', 'sector': '免税'},
    
    # 金融
    '02318': {'a_code': '601318', 'name': '中国平安', 'sector': '保险'},
    '03968': {'a_code': '600036', 'name': '招商银行', 'sector': '银行'},
    '02628': {'a_code': '601628', 'name': '中国人寿', 'sector': '保险'},
    '02601': {'a_code': '601601', 'name': '中国太保', 'sector': '保险'},
    '01336': {'a_code': '601336', 'name': '新华保险', 'sector': '保险'},
    '06030': {'a_code': '600030', 'name': '中信证券', 'sector': '券商'},
    '06886': {'a_code': '601688', 'name': '华泰证券', 'sector': '券商'},
    '02611': {'a_code': '601211', 'name': '国泰海通', 'sector': '券商'},
    '03908': {'a_code': '601995', 'name': '中金公司', 'sector': '券商'},
    
    # 资源/能源
    '02899': {'a_code': '601899', 'name': '紫金矿业', 'sector': '有色金属'},
    '01787': {'a_code': '600547', 'name': '山东黄金', 'sector': '黄金'},
    '06693': {'a_code': '600988', 'name': '赤峰黄金', 'sector': '黄金'},
    '00358': {'a_code': '600362', 'name': '江西铜业', 'sector': '有色金属'},
    '02600': {'a_code': '601600', 'name': '中国铝业', 'sector': '有色金属'},
    '03993': {'a_code': '603993', 'name': '洛阳钼业', 'sector': '有色金属'},
    '01088': {'a_code': '601088', 'name': '中国神华', 'sector': '煤炭'},
    '01898': {'a_code': '601898', 'name': '中煤能源', 'sector': '煤炭'},
    '00883': {'a_code': '600938', 'name': '中国海油', 'sector': '石油'},
    '00857': {'a_code': '601857', 'name': '中国石油', 'sector': '石油'},
    '00386': {'a_code': '600028', 'name': '中国石化', 'sector': '石油'},
    
    # 制造/工业
    '00300': {'a_code': '000333', 'name': '美的集团', 'sector': '家电'},
    '06690': {'a_code': '600690', 'name': '海尔智家', 'sector': '家电'},
    '00921': {'a_code': '000921', 'name': '海信家电', 'sector': '家电'},
    '03606': {'a_code': '600660', 'name': '福耀玻璃', 'sector': '汽车零部件'},
    '02338': {'a_code': '000338', 'name': '潍柴动力', 'sector': '机械'},
    '06031': {'a_code': '600031', 'name': '三一重工', 'sector': '工程机械'},
    '01157': {'a_code': '000157', 'name': '中联重科', 'sector': '工程机械'},
    '01766': {'a_code': '601766', 'name': '中国中车', 'sector': '轨交'},
    '02050': {'a_code': '002050', 'name': '三花智控', 'sector': '汽车零部件'},
    '00763': {'a_code': '000063', 'name': '中兴通讯', 'sector': '通信'},
    '06613': {'a_code': '300433', 'name': '蓝思科技', 'sector': '消费电子'},
    '06869': {'a_code': '601869', 'name': '长飞光纤', 'sector': '通信'},
    '01072': {'a_code': '600875', 'name': '东方电气', 'sector': '电力设备'},
    
    # 物流/交运
    '06936': {'a_code': '002352', 'name': '顺丰控股', 'sector': '物流'},
    '00753': {'a_code': '601111', 'name': '中国国航', 'sector': '航空'},
    '01919': {'a_code': '601919', 'name': '中远海控', 'sector': '航运'},
}

# 美股→A股产业链映射
US_TO_A_CHAIN_MAPPING = {
    'NVDA': {
        'name': '英伟达', 'sector': 'AI算力',
        'a_stocks': ['寒武纪(688256)', '海光信息(688041)', '中科曙光(603019)', '浪潮信息(000977)'],
        'ah_stocks': ['中芯国际(00981)', '华虹半导体(01347)'],
        'logic': 'GPU算力龙头→国产替代→封测/设计/制造'
    },
    'TSLA': {
        'name': '特斯拉', 'sector': '新能源车+机器人',
        'a_stocks': ['比亚迪(002594)', '拓普集团(601689)', '三花智控(002050)'],
        'ah_stocks': ['比亚迪股份(01211)', '赛力斯(09927)', '宁德时代(03750)'],
        'logic': '整车+人形机器人→产业链零部件→电池'
    },
    'AAPL': {
        'name': '苹果', 'sector': '消费电子',
        'a_stocks': ['立讯精密(002475)', '歌尔股份(002241)', '蓝思科技(300433)'],
        'ah_stocks': ['蓝思科技(06613)', '豪威集团(00501)'],
        'logic': '果链→代工/光学/组装→MR设备'
    },
    'ASML': {
        'name': 'ASML', 'sector': '半导体设备',
        'a_stocks': ['北方华创(002371)', '中微公司(688012)', '拓荆科技(688072)'],
        'ah_stocks': ['中芯国际(00981)', '华虹半导体(01347)'],
        'logic': '光刻机→半导体设备国产化→晶圆代工'
    },
    'AMD': {
        'name': 'AMD', 'sector': 'AI芯片',
        'a_stocks': ['海光信息(688041)', '景嘉微(300474)', '龙芯中科(688047)'],
        'ah_stocks': ['中芯国际(00981)'],
        'logic': 'x86/GPU→国产CPU/GPU替代'
    },
}


@dataclass
class AHPremiumResult:
    """AH溢价率结果"""
    hk_code: str = ""
    a_code: str = ""
    name: str = ""
    sector: str = ""
    
    hk_price: float = 0.0              # 港股价格(HKD)
    a_price: float = 0.0               # A股价格(CNY)
    exchange_rate: float = 0.905       # HKD/CNY汇率 (1HKD≈0.905CNY)
    
    hk_price_cny: float = 0.0         # 港股折算人民币价格
    ah_premium: float = 0.0            # AH溢价率(%)
    
    hk_change_pct: float = 0.0         # 港股涨跌幅
    a_change_pct: float = 0.0          # A股涨跌幅
    
    is_deep_discount: bool = False     # H股是否深度折价
    opportunity_type: str = ""          # 机会类型
    
    def calculate_premium(self):
        """计算AH溢价"""
        self.hk_price_cny = self.hk_price * self.exchange_rate
        if self.hk_price_cny > 0:
            self.ah_premium = (self.a_price / self.hk_price_cny - 1) * 100
        
        # 深度折价判定 (A股贵50%以上 即 H股便宜33%以上)
        self.is_deep_discount = self.ah_premium > 50
        
        if self.ah_premium > 100:
            self.opportunity_type = "极度折价"
        elif self.ah_premium > 50:
            self.opportunity_type = "深度折价"
        elif self.ah_premium > 20:
            self.opportunity_type = "中度折价"
        elif self.ah_premium > 0:
            self.opportunity_type = "轻度折价"
        elif self.ah_premium > -10:
            self.opportunity_type = "接近平价"
        else:
            self.opportunity_type = "H股溢价"
    
    def summary_line(self) -> str:
        direction = "A贵" if self.ah_premium > 0 else "H贵"
        emoji = "🔴" if self.ah_premium > 50 else "🟠" if self.ah_premium > 20 else "🟡" if self.ah_premium > 0 else "🟢"
        return (
            f"{emoji} {self.name:8s} | A:{self.a_price:8.2f}  H:{self.hk_price_cny:8.2f}(HK${self.hk_price:.2f}) | "
            f"溢价{self.ah_premium:+.1f}% ({direction}) | {self.opportunity_type}"
        )


class AHStockMapper:
    """
    A/H股映射选股器
    
    功能:
    1. 批量获取AH股价格并计算溢价率
    2. 按溢价率排序，找出深度折价标的
    3. 将叙事映射到AH标的
    4. 美股异动→A股产业链映射
    """
    
    DEFAULT_EXCHANGE_RATE = 0.905  # 1 HKD ≈ 0.905 CNY
    
    def __init__(self):
        self.cache = get_cache()
        self.trade_date = datetime.now().strftime('%Y%m%d')
        self.exchange_rate = self.DEFAULT_EXCHANGE_RATE
        self._a_share_prices = None  # 缓存A股价格数据
    
    # ==================== 汇率获取 ====================
    
    def fetch_exchange_rate(self) -> float:
        """获取最新港币/人民币汇率"""
        try:
            df = ak.currency_boc_sina(symbol="港币", date=self.trade_date[:4] + "-01-01")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                # 中行牌价通常是100港币=xx人民币
                rate_col = None
                for col in df.columns:
                    if '中间' in str(col) or '卖出' in str(col):
                        rate_col = col
                        break
                if rate_col:
                    rate = float(latest[rate_col]) / 100  # 100港币→人民币
                    self.exchange_rate = rate
                    logger.info(f"汇率: 1 HKD = {rate:.4f} CNY")
                    return rate
        except Exception as e:
            logger.warning(f"获取汇率失败，使用默认值: {e}")
        
        return self.exchange_rate
    
    # ==================== AH溢价计算 ====================
    
    def fetch_ah_premiums(self) -> List[AHPremiumResult]:
        """
        获取所有AH股的溢价率
        
        流程:
        1. 获取港股端实时价格 (stock_zh_ah_spot)
        2. 获取A股端实时价格
        3. 计算溢价率
        """
        print("\n📊 获取AH股溢价数据...")
        
        # 获取汇率
        self.fetch_exchange_rate()
        print(f"  💱 汇率: 1 HKD = {self.exchange_rate:.4f} CNY")
        
        results = []
        
        # 1. 获取港股端价格
        hk_prices = {}
        try:
            df_hk = ak.stock_zh_ah_spot()
            if df_hk is not None and not df_hk.empty:
                for _, row in df_hk.iterrows():
                    code = str(row.get('代码', '')).zfill(5)
                    price = float(row.get('最新价', 0))
                    change = float(row.get('涨跌幅', 0))
                    if price > 0:
                        hk_prices[code] = {'price': price, 'change_pct': change}
                print(f"  ✅ 获取 {len(hk_prices)} 只港股价格")
        except Exception as e:
            print(f"  ❌ 获取港股价格失败: {e}")
            return results
        
        # 2. 遍历映射表，获取A股价格并计算溢价
        mapped_count = 0
        for hk_code, info in AH_CODE_MAPPING.items():
            a_code = info['a_code']
            name = info['name']
            sector = info['sector']
            
            hk_data = hk_prices.get(hk_code)
            if not hk_data:
                continue
            
            # 获取A股实时价格
            a_price = self._get_a_share_price(a_code, name)
            if a_price is None or a_price <= 0:
                continue
            
            result = AHPremiumResult(
                hk_code=hk_code,
                a_code=a_code,
                name=name,
                sector=sector,
                hk_price=hk_data['price'],
                a_price=a_price,
                exchange_rate=self.exchange_rate,
                hk_change_pct=hk_data['change_pct']
            )
            result.calculate_premium()
            results.append(result)
            mapped_count += 1
        
        print(f"  ✅ 成功计算 {mapped_count} 只AH股溢价")
        
        # 按溢价率排序（从高到低）
        results.sort(key=lambda x: x.ah_premium, reverse=True)
        
        return results
    
    def _code_to_sina_symbol(self, code: str) -> str:
        """将A股代码转为新浪格式 (sh/sz前缀)"""
        code_6 = code[-6:]  # 取后6位
        if code_6.startswith(('6', '9')):
            return f"sh{code_6}"
        elif code_6.startswith(('0', '2', '3')):
            return f"sz{code_6}"
        elif code_6.startswith('68'):
            return f"sh{code_6}"
        else:
            return f"sh{code_6}"
    
    def _load_a_share_prices(self):
        """一次性加载AH股对应的A股价格 (Sina源, 更稳定)"""
        if self._a_share_prices is not None:
            return
        
        self._a_share_prices = {}
        print("  📡 批量获取A股价格(Sina源)...")
        
        # 获取所有需要查询的A股代码
        a_codes = {}
        for hk_code, info in AH_CODE_MAPPING.items():
            a_codes[info['a_code']] = info['name']
        
        success = 0
        fail = 0
        for code, name in a_codes.items():
            try:
                sina_symbol = self._code_to_sina_symbol(code)
                df = ak.stock_zh_a_daily(symbol=sina_symbol, adjust="qfq")
                if df is not None and not df.empty:
                    latest = df.iloc[-1]
                    close = float(latest['close'])
                    prev_close = float(df.iloc[-2]['close']) if len(df) >= 2 else close
                    change_pct = ((close - prev_close) / prev_close * 100) if prev_close > 0 else 0
                    self._a_share_prices[code] = {
                        'price': close,
                        'change_pct': round(change_pct, 2)
                    }
                    success += 1
            except Exception as e:
                fail += 1
                if fail <= 3:
                    logger.debug(f"获取{name}({code})K线失败: {e}")
        
        print(f"  ✅ 成功获取 {success}/{len(a_codes)} 只A股价格")
    
    def _get_a_share_price(self, code: str, name: str = "") -> Optional[float]:
        """获取A股最新价格"""
        self._load_a_share_prices()
        
        if self._a_share_prices:
            if code in self._a_share_prices:
                return self._a_share_prices[code]['price']
        
        # 实时备用：单独获取
        try:
            sina_symbol = self._code_to_sina_symbol(code)
            df = ak.stock_zh_a_daily(symbol=sina_symbol, adjust="qfq")
            if df is not None and not df.empty:
                return float(df.iloc[-1]['close'])
        except:
            pass
        
        return None
    
    # ==================== 叙事映射 ====================
    
    def map_narrative_to_ah(self, narrative: str, 
                             premiums: List[AHPremiumResult] = None) -> List[AHPremiumResult]:
        """
        将叙事映射到AH标的
        
        找出与叙事相关的AH股，按溢价率排序
        
        Args:
            narrative: 叙事名称 (如 "半导体", "新能源车")
            premiums: 已计算的溢价列表(可选)
        """
        if premiums is None:
            premiums = self.fetch_ah_premiums()
        
        # 叙事→行业关键词映射
        narrative_sectors = {
            'AI算力': ['半导体', '通信'],
            '人工智能': ['半导体', '通信', '消费电子'],
            '半导体': ['半导体'],
            '新能源车': ['新能源车', '锂电池', '汽车零部件'],
            '新能源': ['新能源', '光伏', '风电', '锂电池', '氢能'],
            '医药': ['医药', '创新药', '疫苗'],
            '创新药': ['医药', '创新药'],
            '消费': ['消费', '食品', '免税'],
            '黄金': ['黄金', '有色金属'],
            '有色金属': ['有色金属'],
            '券商': ['券商'],
            '保险': ['保险'],
            '银行': ['银行'],
            '石油石化': ['石油'],
            '煤炭': ['煤炭'],
            '家电': ['家电'],
            '工程机械': ['工程机械', '机械'],
            '光伏': ['光伏'],
            '人形机器人': ['新能源车', '汽车零部件'],
            '低空经济': ['通信', '消费电子'],
            '军工': ['轨交'],
        }
        
        # 匹配叙事关键词
        target_sectors = narrative_sectors.get(narrative, [])
        if not target_sectors:
            # 尝试模糊匹配
            for key, sectors in narrative_sectors.items():
                if key in narrative or narrative in key:
                    target_sectors = sectors
                    break
        
        if not target_sectors:
            # 直接用叙事名称做行业名匹配
            target_sectors = [narrative]
        
        # 筛选
        matched = [
            p for p in premiums
            if any(s in p.sector for s in target_sectors)
        ]
        
        return matched
    
    # ==================== 美股映射 ====================
    
    def map_us_to_ashare(self, us_symbol: str, us_change_pct: float = 0) -> Dict:
        """
        将美股异动映射到A股/AH股
        
        Args:
            us_symbol: 美股代码 (如 'NVDA')
            us_change_pct: 涨跌幅
            
        Returns:
            映射结果
        """
        mapping = US_TO_A_CHAIN_MAPPING.get(us_symbol, {})
        if not mapping:
            return {}
        
        direction = '利好' if us_change_pct > 0 else '利空'
        
        return {
            'us_symbol': us_symbol,
            'us_name': mapping['name'],
            'us_change_pct': us_change_pct,
            'sector': mapping['sector'],
            'direction': direction,
            'a_stocks': mapping.get('a_stocks', []),
            'ah_stocks': mapping.get('ah_stocks', []),
            'logic': mapping.get('logic', ''),
        }
    
    # ==================== 综合分析 ====================
    
    def run_analysis(self, narratives: List[str] = None) -> Dict:
        """
        运行完整的AH映射分析
        
        Args:
            narratives: 当前活跃叙事列表 (可选)
            
        Returns:
            分析结果
        """
        print("\n" + "=" * 60)
        print("🔄 A/H股映射分析")
        print("=" * 60)
        
        # 1. 获取AH溢价
        premiums = self.fetch_ah_premiums()
        
        if not premiums:
            print("  ⚠️ 未获取到AH溢价数据")
            return {'premiums': [], 'narratives': {}, 'deep_discount': []}
        
        # 2. 显示溢价排行
        print(f"\n{'─' * 80}")
        print("📈 AH溢价排行 (A贵→H便宜)")
        print(f"{'─' * 80}")
        
        for i, p in enumerate(premiums[:15]):
            print(f"  {i+1:2d}. {p.summary_line()}")
        
        print(f"\n  ... 共 {len(premiums)} 只AH股")
        
        # 3. 深度折价标的
        deep = [p for p in premiums if p.is_deep_discount]
        print(f"\n{'─' * 80}")
        print(f"💎 深度折价标的 ({len(deep)} 只, AH溢价>50%)")
        print(f"{'─' * 80}")
        
        for p in deep:
            print(f"  {p.summary_line()}")
            print(f"      → H股可能存在估值修复机会")
        
        # 4. 叙事映射
        narrative_results = {}
        if narratives:
            print(f"\n{'─' * 80}")
            print("🔗 叙事→AH标的映射")
            print(f"{'─' * 80}")
            
            for narrative in narratives:
                matched = self.map_narrative_to_ah(narrative, premiums)
                if matched:
                    narrative_results[narrative] = matched
                    print(f"\n  📌 [{narrative}] ({len(matched)} 只AH标的):")
                    for m in matched[:5]:
                        flag = " 🔥折价!" if m.is_deep_discount else ""
                        print(f"    • {m.name}(A:{m.a_code}/H:{m.hk_code}) 溢价{m.ah_premium:+.1f}%{flag}")
        
        # 5. 统计
        avg_premium = np.mean([p.ah_premium for p in premiums]) if premiums else 0
        
        print(f"\n{'=' * 60}")
        print(f"📊 AH溢价统计:")
        print(f"  平均溢价率: {avg_premium:.1f}%")
        print(f"  深度折价(>50%): {len(deep)} 只")
        print(f"  中度折价(20-50%): {len([p for p in premiums if 20 < p.ah_premium <= 50])} 只")
        print(f"  轻度折价(0-20%): {len([p for p in premiums if 0 < p.ah_premium <= 20])} 只")
        print(f"  H股溢价(<0%): {len([p for p in premiums if p.ah_premium <= 0])} 只")
        print(f"{'=' * 60}")
        
        return {
            'premiums': [
                {
                    'hk_code': p.hk_code, 'a_code': p.a_code, 'name': p.name,
                    'sector': p.sector, 'hk_price': p.hk_price, 'a_price': p.a_price,
                    'ah_premium': p.ah_premium, 'opportunity_type': p.opportunity_type,
                    'is_deep_discount': p.is_deep_discount
                }
                for p in premiums
            ],
            'narratives': {
                n: [{'name': m.name, 'ah_premium': m.ah_premium} for m in matches]
                for n, matches in narrative_results.items()
            },
            'deep_discount': [
                {'name': p.name, 'ah_premium': p.ah_premium, 'sector': p.sector}
                for p in deep
            ],
            'avg_premium': avg_premium,
            'timestamp': datetime.now().isoformat()
        }


# ==================== 测试 ====================

def test_ah_mapper():
    """测试AH映射"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import network_config
    
    mapper = AHStockMapper()
    
    # 测试美股映射
    print("\n🇺🇸 美股→A股映射测试:")
    for symbol in ['NVDA', 'TSLA', 'AAPL']:
        result = mapper.map_us_to_ashare(symbol, 5.0)
        if result:
            print(f"  {result['us_name']}({symbol}) +{result['us_change_pct']}%")
            print(f"    行业: {result['sector']}")
            print(f"    A股: {', '.join(result['a_stocks'][:3])}")
            print(f"    AH股: {', '.join(result['ah_stocks'][:3])}")
            print(f"    逻辑: {result['logic']}")
    
    # 运行完整分析
    result = mapper.run_analysis(narratives=['半导体', '新能源车', '医药'])


if __name__ == "__main__":
    test_ah_mapper()
