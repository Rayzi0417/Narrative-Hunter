# -*- coding: utf-8 -*-
"""
盘前全球映射简报模块
====================
分析昨夜全球市场异动，映射至A股投资机会

流程:
1. 获取美股/港股/大宗商品/汇率等数据
2. 识别异动标的（涨跌幅>2%的）
3. LLM分析异动→A股映射
4. 生成盘前简报

数据来源:
- 美股主要指数和个股（akshare）
- 港股主要指数（akshare）
- 大宗商品（akshare）
- 全球宏观数据（akshare）
"""

import sys
import os
import json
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

from data_cache import get_cache

logger = logging.getLogger(__name__)


@dataclass
class GlobalMove:
    """全球市场异动"""
    market: str = ""         # 市场: US/HK/commodity/forex
    name: str = ""           # 标的名称
    symbol: str = ""         # 代码
    change_pct: float = 0.0  # 涨跌幅
    price: float = 0.0       # 当前价格
    is_significant: bool = False  # 是否显著异动


@dataclass
class BriefingItem:
    """简报条目"""
    category: str = ""       # 分类: 美股/港股/商品/宏观
    title: str = ""          # 标题
    detail: str = ""         # 详细说明
    ashare_impact: str = ""  # A股影响
    ashare_sectors: List[str] = field(default_factory=list)  # 受影响A股板块
    ashare_stocks: List[str] = field(default_factory=list)   # 受影响A股标的
    sentiment: str = ""      # 利好/利空/中性
    importance: str = ""     # 高/中/低


class GlobalBriefing:
    """盘前全球映射简报生成器"""
    
    def __init__(self, use_llm: bool = True):
        self.cache = get_cache()
        self.use_llm = use_llm
        self._llm = None
        self.trade_date = datetime.now().strftime('%Y%m%d')
        
        # A股映射关系（手动维护的核心映射）
        self.us_to_a_mapping = {
            'NVDA': {'name': '英伟达', 'a_sectors': ['AI算力', '半导体'], 'a_stocks': ['寒武纪', '海光信息', '中科曙光']},
            'TSLA': {'name': '特斯拉', 'a_sectors': ['新能源车', '人形机器人'], 'a_stocks': ['比亚迪', '宁德时代', '拓普集团']},
            'AAPL': {'name': '苹果', 'a_sectors': ['消费电子', '果链'], 'a_stocks': ['立讯精密', '歌尔股份', '蓝思科技']},
            'MSFT': {'name': '微软', 'a_sectors': ['AI应用', '云计算'], 'a_stocks': ['金山办公', '用友网络']},
            'GOOGL': {'name': '谷歌', 'a_sectors': ['AI应用', '搜索'], 'a_stocks': ['百度集团', '科大讯飞']},
            'META': {'name': 'Meta', 'a_sectors': ['元宇宙', 'VR'], 'a_stocks': ['歌尔股份', '利亚德']},
            'AMD': {'name': 'AMD', 'a_sectors': ['半导体', 'AI算力'], 'a_stocks': ['海光信息', '景嘉微']},
            'SMCI': {'name': '超微电脑', 'a_sectors': ['服务器', 'AI算力'], 'a_stocks': ['浪潮信息', '中科曙光']},
            'ASML': {'name': 'ASML', 'a_sectors': ['光刻机', '半导体设备'], 'a_stocks': ['北方华创', '中微公司']},
        }
        
        # 大宗商品→A股映射
        self.commodity_mapping = {
            '黄金': {'a_sectors': ['黄金'], 'a_stocks': ['山东黄金', '紫金矿业', '中金黄金']},
            '原油': {'a_sectors': ['石油石化'], 'a_stocks': ['中国石油', '中国海油', '中曼石油']},
            '铜': {'a_sectors': ['有色金属'], 'a_stocks': ['紫金矿业', '江西铜业', '铜陵有色']},
            '铝': {'a_sectors': ['有色金属'], 'a_stocks': ['中国铝业', '云铝股份']},
            '锂': {'a_sectors': ['锂电池'], 'a_stocks': ['天齐锂业', '赣锋锂业']},
            '白银': {'a_sectors': ['贵金属'], 'a_stocks': ['盛达资源', '兴业矿业']},
            '天然气': {'a_sectors': ['天然气'], 'a_stocks': ['新奥股份', '广汇能源']},
        }
    
    @property
    def llm(self):
        """懒加载LLM"""
        if self._llm is None and self.use_llm:
            try:
                from llm_interface import get_llm
                self._llm = get_llm()
                if not self._llm.is_available():
                    self._llm = None
            except:
                self._llm = None
        return self._llm
    
    # ==================== 数据获取 ====================
    
    def fetch_us_market(self) -> List[GlobalMove]:
        """获取美股数据"""
        print("🇺🇸 获取美股数据...")
        moves = []
        
        # 美股主要指数
        try:
            index_list = [
                ('道琼斯', '.DJI'), ('纳斯达克', '.IXIC'), ('标普500', '.INX')
            ]
            for name, symbol in index_list:
                try:
                    df = ak.index_us_stock_sina(symbol=symbol)
                    if df is not None and not df.empty:
                        latest = df.iloc[-1]
                        close = float(latest.get('close', latest.get('收盘', 0)))
                        prev_close = float(df.iloc[-2].get('close', df.iloc[-2].get('收盘', close)))
                        chg = ((close - prev_close) / prev_close * 100) if prev_close > 0 else 0
                        moves.append(GlobalMove(
                            market='US_INDEX', name=name, symbol=symbol,
                            change_pct=round(chg, 2), price=close,
                            is_significant=abs(chg) > 1.0
                        ))
                except:
                    continue
        except Exception as e:
            print(f"  ⚠️ 美股指数获取部分失败: {e}")
        
        # 美股热门中概/科技股
        try:
            hot_symbols = {
                '英伟达': 'NVDA', '特斯拉': 'TSLA', '苹果': 'AAPL',
                '微软': 'MSFT', '谷歌': 'GOOGL', 'AMD': 'AMD',
            }
            for name, symbol in hot_symbols.items():
                try:
                    df = ak.stock_us_daily(symbol=symbol, adjust="")
                    if df is not None and not df.empty:
                        latest = df.iloc[-1]
                        close = float(latest.get('close', 0))
                        prev = float(df.iloc[-2].get('close', close))
                        chg = ((close - prev) / prev * 100) if prev > 0 else 0
                        moves.append(GlobalMove(
                            market='US_STOCK', name=name, symbol=symbol,
                            change_pct=round(chg, 2), price=close,
                            is_significant=abs(chg) > 3.0
                        ))
                except:
                    continue
        except Exception as e:
            print(f"  ⚠️ 美股个股获取失败: {e}")
        
        print(f"  ✅ 获取到 {len(moves)} 条美股数据")
        return moves
    
    def fetch_hk_market(self) -> List[GlobalMove]:
        """获取港股数据"""
        print("🇭🇰 获取港股数据...")
        moves = []
        
        try:
            # 恒生指数
            df = ak.stock_hk_index_daily_em(symbol="HSI")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                close = float(latest.get('收盘', 0))
                prev = float(df.iloc[-2].get('收盘', close))
                chg = ((close - prev) / prev * 100) if prev > 0 else 0
                moves.append(GlobalMove(
                    market='HK_INDEX', name='恒生指数', symbol='HSI',
                    change_pct=round(chg, 2), price=close,
                    is_significant=abs(chg) > 1.0
                ))
        except Exception as e:
            print(f"  ⚠️ 恒生指数获取失败: {e}")
        
        try:
            # 恒生科技指数
            df = ak.stock_hk_index_daily_em(symbol="HSTECH")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                close = float(latest.get('收盘', 0))
                prev = float(df.iloc[-2].get('收盘', close))
                chg = ((close - prev) / prev * 100) if prev > 0 else 0
                moves.append(GlobalMove(
                    market='HK_INDEX', name='恒生科技', symbol='HSTECH',
                    change_pct=round(chg, 2), price=close,
                    is_significant=abs(chg) > 1.5
                ))
        except Exception as e:
            print(f"  ⚠️ 恒生科技获取失败: {e}")
        
        print(f"  ✅ 获取到 {len(moves)} 条港股数据")
        return moves
    
    def fetch_commodities(self) -> List[GlobalMove]:
        """获取大宗商品数据"""
        print("📦 获取大宗商品数据...")
        moves = []
        
        commodity_list = [
            ('黄金', 'AU0'), ('白银', 'AG0'), ('原油', 'SC0'),
            ('铜', 'CU0'), ('铝', 'AL0'),
        ]
        
        for name, symbol in commodity_list:
            try:
                df = ak.futures_main_sina(symbol=symbol)
                if df is not None and not df.empty:
                    latest = df.iloc[-1]
                    close = float(latest.get('收盘价', latest.get('close', 0)))
                    prev = float(df.iloc[-2].get('收盘价', df.iloc[-2].get('close', close)))
                    chg = ((close - prev) / prev * 100) if prev > 0 else 0
                    moves.append(GlobalMove(
                        market='COMMODITY', name=name, symbol=symbol,
                        change_pct=round(chg, 2), price=close,
                        is_significant=abs(chg) > 2.0
                    ))
            except:
                continue
        
        print(f"  ✅ 获取到 {len(moves)} 条商品数据")
        return moves
    
    # ==================== 异动识别 ====================
    
    def identify_significant_moves(self, all_moves: List[GlobalMove]) -> List[GlobalMove]:
        """筛选显著异动"""
        significant = [m for m in all_moves if m.is_significant]
        significant.sort(key=lambda x: abs(x.change_pct), reverse=True)
        return significant
    
    # ==================== A股映射 ====================
    
    def map_to_ashare(self, moves: List[GlobalMove]) -> List[BriefingItem]:
        """将全球异动映射到A股"""
        items = []
        
        for move in moves:
            item = BriefingItem()
            
            # 美股映射
            if move.market in ('US_STOCK', 'US_INDEX'):
                item.category = '美股'
                direction = '大涨' if move.change_pct > 3 else ('上涨' if move.change_pct > 0 else ('大跌' if move.change_pct < -3 else '下跌'))
                item.title = f"{move.name}({move.symbol}) {direction}{abs(move.change_pct):.1f}%"
                
                # 查找映射
                mapping = self.us_to_a_mapping.get(move.symbol, {})
                if mapping:
                    item.ashare_sectors = mapping.get('a_sectors', [])
                    item.ashare_stocks = mapping.get('a_stocks', [])
                    item.sentiment = '利好' if move.change_pct > 0 else '利空'
                    item.importance = '高' if abs(move.change_pct) > 5 else ('中' if abs(move.change_pct) > 2 else '低')
                    item.ashare_impact = f"A股{', '.join(item.ashare_sectors)}板块可能{'受益' if move.change_pct > 0 else '承压'}"
                elif move.market == 'US_INDEX':
                    item.sentiment = '利好' if move.change_pct > 0 else '利空'
                    item.importance = '中'
                    item.ashare_impact = f"美股{'走强' if move.change_pct > 0 else '走弱'}，A股开盘情绪{'偏多' if move.change_pct > 0 else '偏空'}"
            
            # 港股映射
            elif move.market == 'HK_INDEX':
                item.category = '港股'
                item.title = f"{move.name} {'上涨' if move.change_pct > 0 else '下跌'}{abs(move.change_pct):.1f}%"
                item.sentiment = '利好' if move.change_pct > 0 else '利空'
                item.importance = '中'
                item.ashare_impact = f"港股{'走强' if move.change_pct > 0 else '走弱'}，关注AH溢价收敛/扩大"
            
            # 大宗商品映射
            elif move.market == 'COMMODITY':
                item.category = '大宗商品'
                direction = '上涨' if move.change_pct > 0 else '下跌'
                item.title = f"{move.name} {direction}{abs(move.change_pct):.1f}%"
                
                mapping = self.commodity_mapping.get(move.name, {})
                if mapping:
                    item.ashare_sectors = mapping.get('a_sectors', [])
                    item.ashare_stocks = mapping.get('a_stocks', [])
                    item.sentiment = '利好' if move.change_pct > 0 else '利空'
                    item.importance = '高' if abs(move.change_pct) > 3 else '中'
                    item.ashare_impact = f"A股{', '.join(item.ashare_sectors)}板块{'受益' if move.change_pct > 0 else '承压'}"
            
            item.detail = f"价格: {move.price:.2f}, 涨跌幅: {move.change_pct:+.2f}%"
            items.append(item)
        
        return items
    
    # ==================== LLM增强映射 ====================
    
    def llm_enhance_briefing(self, items: List[BriefingItem],
                               moves: List[GlobalMove]) -> List[BriefingItem]:
        """用LLM增强映射分析"""
        if self.llm is None:
            return items
        
        # 只对重要异动做LLM分析
        significant_moves = [m for m in moves if m.is_significant]
        if not significant_moves:
            return items
        
        # 构造事件描述
        events = []
        for m in significant_moves[:5]:
            direction = '大涨' if m.change_pct > 3 else ('上涨' if m.change_pct > 0 else ('大跌' if m.change_pct < -3 else '下跌'))
            events.append(f"{m.name}({m.symbol}) {direction}{abs(m.change_pct):.1f}%")
        
        event_text = "昨夜全球市场异动: " + "; ".join(events)
        
        try:
            print("  🤖 LLM分析全球异动→A股映射...")
            result = self.llm.global_event_to_ashare(event_text)
            
            if result:
                # 创建LLM分析条目
                llm_item = BriefingItem(
                    category='LLM综合分析',
                    title='全球异动A股映射（AI分析）',
                    importance='高'
                )
                
                # 直接影响
                impacts = []
                for impact in result.get('direct_impact', []):
                    sector = impact.get('sector', '')
                    direction = impact.get('direction', '')
                    stocks = impact.get('stocks', [])
                    impacts.append(f"{direction} {sector}: {', '.join(stocks[:3])}")
                    llm_item.ashare_sectors.append(sector)
                    llm_item.ashare_stocks.extend(stocks[:3])
                
                llm_item.detail = " | ".join(impacts[:5])
                
                # A/H映射
                ah_maps = result.get('ah_mapping', [])
                if ah_maps:
                    ah_str = ", ".join([f"{m.get('hk_stock','?')}→{m.get('a_stock','?')}" for m in ah_maps[:3]])
                    llm_item.ashare_impact = f"A/H映射: {ah_str}"
                
                items.append(llm_item)
        except Exception as e:
            print(f"  ⚠️ LLM分析失败: {e}")
        
        return items
    
    # ==================== 生成简报 ====================
    
    def generate_briefing(self) -> Dict:
        """
        生成完整的盘前全球映射简报
        
        Returns:
            简报字典
        """
        print("=" * 60)
        print("🌍 盘前全球映射简报")
        print(f"📅 {self.trade_date}  ⏰ {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 60)
        
        # 获取各市场数据
        all_moves = []
        
        us_moves = self.fetch_us_market()
        all_moves.extend(us_moves)
        
        hk_moves = self.fetch_hk_market()
        all_moves.extend(hk_moves)
        
        commodity_moves = self.fetch_commodities()
        all_moves.extend(commodity_moves)
        
        # 识别异动
        significant = self.identify_significant_moves(all_moves)
        
        print(f"\n📊 全球市场概览 (共{len(all_moves)}个标的, {len(significant)}个显著异动)")
        print("─" * 50)
        
        # 按市场分组显示
        for market_label, market_type in [('🇺🇸 美股', ('US_STOCK', 'US_INDEX')), 
                                           ('🇭🇰 港股', ('HK_INDEX',)),
                                           ('📦 商品', ('COMMODITY',))]:
            market_moves = [m for m in all_moves if m.market in market_type]
            if market_moves:
                print(f"\n  {market_label}:")
                for m in market_moves:
                    emoji = '🔺' if m.change_pct > 0 else '🔻'
                    flag = ' ⚡' if m.is_significant else ''
                    print(f"    {emoji} {m.name}: {m.change_pct:+.2f}%{flag}")
        
        # 映射到A股
        print(f"\n{'─' * 50}")
        print("🔄 A股映射分析")
        print("─" * 50)
        
        items = self.map_to_ashare(significant)
        items = self.llm_enhance_briefing(items, significant)
        
        for item in items:
            if item.ashare_impact or item.ashare_sectors:
                importance_emoji = {'高': '🔴', '中': '🟡', '低': '⚪'}.get(item.importance, '⚪')
                sentiment_emoji = {'利好': '🟢', '利空': '🔴', '中性': '⚪'}.get(item.sentiment, '⚪')
                
                print(f"\n  {importance_emoji} [{item.category}] {item.title}")
                if item.ashare_impact:
                    print(f"    {sentiment_emoji} 影响: {item.ashare_impact}")
                if item.ashare_sectors:
                    print(f"    📌 相关板块: {', '.join(item.ashare_sectors)}")
                if item.ashare_stocks:
                    print(f"    🎯 关注标的: {', '.join(item.ashare_stocks[:5])}")
        
        # 构造结果
        briefing = {
            'date': self.trade_date,
            'timestamp': datetime.now().isoformat(),
            'global_moves': [
                {'name': m.name, 'symbol': m.symbol, 'market': m.market,
                 'change_pct': m.change_pct, 'price': m.price, 
                 'is_significant': m.is_significant}
                for m in all_moves
            ],
            'significant_count': len(significant),
            'ashare_briefing': [
                {'category': i.category, 'title': i.title, 'detail': i.detail,
                 'impact': i.ashare_impact, 'sectors': i.ashare_sectors,
                 'stocks': i.ashare_stocks, 'sentiment': i.sentiment,
                 'importance': i.importance}
                for i in items if i.ashare_impact or i.ashare_sectors
            ]
        }
        
        # 缓存简报
        df = pd.DataFrame(briefing['ashare_briefing']) if briefing['ashare_briefing'] else pd.DataFrame()
        if not df.empty:
            self.cache.save_cached_data('global_briefing', self.trade_date, df,
                                       expire_hours=12, source='global_briefing')
        
        print(f"\n{'=' * 60}")
        print("✅ 盘前简报生成完成")
        print(f"{'=' * 60}")
        
        return briefing


def main():
    """生成盘前简报"""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import network_config
    
    briefing = GlobalBriefing(use_llm=True)
    result = briefing.generate_briefing()
    
    # 保存到文件
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
    os.makedirs(output_dir, exist_ok=True)
    
    output_path = os.path.join(output_dir, f"global_briefing_{datetime.now().strftime('%Y%m%d')}.json")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n📄 简报已保存: {output_path}")


if __name__ == "__main__":
    main()
