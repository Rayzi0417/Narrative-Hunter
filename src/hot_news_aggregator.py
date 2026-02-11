# -*- coding: utf-8 -*-
"""
多平台热点聚合器 (DailyHot风格)
================================
仿照 TrendRadar / DailyHotApi 的思路，直接通过公开API/页面
聚合 10+ 个平台的热搜/快讯/热点数据。

覆盖平台:
  [财经专业] 华尔街见闻快讯, 财联社电报, 东方财富快讯, 同花顺概念异动
  [综合热搜] 微博热搜, 百度热搜, 今日头条, 知乎热榜
  [科技资讯] 36氪, IT之家
  [社区讨论] 雪球热帖, 东财股吧热门

输出: 统一格式 [{title, content, source, url, hot, timestamp}]
纯 requests 实现，无需额外依赖（除 requests/beautifulsoup4 外）。

使用方法:
    from hot_news_aggregator import HotNewsAggregator
    agg = HotNewsAggregator()
    results = agg.fetch_all()         # 全部平台
    results = agg.fetch_finance()     # 仅财经
    results = agg.fetch_trending()    # 仅热搜

作者: Narrative Hunter System
"""

import sys
import os
import json
import re
import time
import logging
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, ROOT_DIR)

# 尝试加载网络配置
try:
    import network_config
except:
    pass

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# 通用 headers
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/html, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}

TIMEOUT = 15


# ==================== 统一数据结构 ====================

class HotItem:
    """统一的热点条目"""
    __slots__ = ['title', 'content', 'source', 'platform', 'url', 'hot', 'timestamp', 'tags']
    
    def __init__(self, title='', content='', source='', platform='',
                 url='', hot=0, timestamp='', tags=None):
        self.title = title
        self.content = content or title
        self.source = source
        self.platform = platform
        self.url = url
        self.hot = hot  # 热度值
        self.timestamp = timestamp or datetime.now().isoformat()
        self.tags = tags or []
    
    def to_dict(self) -> Dict:
        return {
            'title': self.title,
            'content': self.content,
            'source': self.source,
            'platform': self.platform,
            'url': self.url,
            'hot': self.hot,
            'timestamp': self.timestamp,
            'tags': self.tags,
        }
    
    def __repr__(self):
        return f"HotItem({self.source}: {self.title[:40]})"


# ==================== 各平台抓取函数 ====================

def fetch_wallstreetcn() -> List[HotItem]:
    """
    华尔街见闻 - 7x24快讯
    API: https://api-one.wallstcn.com/apiv1/content/lives
    """
    items = []
    try:
        url = "https://api-one.wallstcn.com/apiv1/content/lives"
        params = {'channel': 'global-channel', 'limit': 50}
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('items', []):
            content_text = item.get('content_text', '') or item.get('content', '')
            # 清理HTML标签
            content_text = re.sub(r'<[^>]+>', '', content_text).strip()
            
            if len(content_text) < 10:
                continue
            
            title = content_text[:80].replace('\n', ' ')
            ts = item.get('display_time', 0)
            timestamp = datetime.fromtimestamp(ts).isoformat() if ts else ''
            
            items.append(HotItem(
                title=title,
                content=content_text[:500],
                source='华尔街见闻',
                platform='wallstreetcn',
                url=f"https://wallstreetcn.com/live/{item.get('id', '')}",
                hot=0,
                timestamp=timestamp,
                tags=['财经', '快讯'],
            ))
        
        logger.info(f"  ✅ 华尔街见闻: {len(items)} 条快讯")
    except Exception as e:
        logger.warning(f"  ❌ 华尔街见闻: {e}")
    return items


def fetch_cls_telegraph() -> List[HotItem]:
    """
    财联社 - 电报快讯
    API: https://www.cls.cn/nodeapi/updateTelegraph
    """
    items = []
    try:
        url = "https://www.cls.cn/nodeapi/updateTelegraph"
        params = {'app': 'CailianpressWeb', 'os': 'web', 'sv': '8.4.6'}
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            'Referer': 'https://www.cls.cn/telegraph',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('roll_data', []):
            content = item.get('content', '') or item.get('title', '')
            content = re.sub(r'<[^>]+>', '', content).strip()
            
            if len(content) < 10:
                continue
            
            title = item.get('title', '') or content[:80]
            ts = item.get('ctime', 0)
            timestamp = datetime.fromtimestamp(ts).isoformat() if ts else ''
            
            items.append(HotItem(
                title=title.replace('\n', ' ')[:120],
                content=content[:500],
                source='财联社',
                platform='cls',
                url=f"https://www.cls.cn/detail/{item.get('id', '')}",
                hot=0,
                timestamp=timestamp,
                tags=['财经', '电报'],
            ))
        
        logger.info(f"  ✅ 财联社电报: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 财联社电报: {e}")
    return items


def fetch_eastmoney_news() -> List[HotItem]:
    """
    东方财富 - 全球财经快讯
    API: https://np-listapi.eastmoney.com/comm/web/getNewsByColumns
    """
    items = []
    try:
        url = "https://np-listapi.eastmoney.com/comm/web/getNewsByColumns"
        params = {
            'column': 'important',
            'pageSize': 50,
            'pageNo': 1,
            'appName': 'NorthFund',
        }
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('list', []):
            title = item.get('title', '').strip()
            content = item.get('digest', '') or item.get('content', '') or title
            content = re.sub(r'<[^>]+>', '', content).strip()
            
            if len(title) < 5:
                continue
            
            items.append(HotItem(
                title=title[:120],
                content=content[:500],
                source='东方财富',
                platform='eastmoney',
                url=item.get('url', '') or f"https://finance.eastmoney.com/a/{item.get('art_code', '')}.html",
                hot=0,
                timestamp=item.get('showtime', ''),
                tags=['财经', '快讯'],
            ))
        
        logger.info(f"  ✅ 东方财富快讯: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 东方财富快讯: {e}")
    return items


def fetch_eastmoney_stock_news() -> List[HotItem]:
    """
    东方财富 - 个股/概念要闻 (财经新闻频道)
    """
    items = []
    try:
        url = "https://np-anotice-stock.eastmoney.com/api/security/ann"
        params = {
            'cb': '',
            'sr': -1,
            'page_size': 30,
            'page_index': 1,
            'ann_type': 'A',
            'client_source': 'web',
            'f_node': 0,
            's_node': 0,
        }
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        # 备用: 东财要闻快讯
        url2 = "https://push2ex.eastmoney.com/getAllComment"
        
        # 尝试抓取东财财经首页快讯
        resp2 = requests.get("https://finance.eastmoney.com/a/cywjh.html",
                            headers=HEADERS, timeout=TIMEOUT)
        
        titles = re.findall(r'<a[^>]*href="(https?://finance\.eastmoney\.com/a/\d+\.html)"[^>]*>([^<]+)</a>', 
                           resp2.text)
        for link, title in titles[:30]:
            title = title.strip()
            if len(title) < 8:
                continue
            items.append(HotItem(
                title=title,
                content=title,
                source='东方财富要闻',
                platform='eastmoney',
                url=link,
                tags=['财经', '要闻'],
            ))
        
        logger.info(f"  ✅ 东方财富要闻: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 东方财富要闻: {e}")
    return items


def fetch_sina_finance() -> List[HotItem]:
    """
    新浪财经 - 要闻快讯
    """
    items = []
    try:
        url = "https://feed.mix.sina.com.cn/api/roll/get"
        params = {
            'pageid': '153',
            'lid': '2516',
            'k': '',
            'num': 50,
            'page': 1,
            'r': '0.1',
        }
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('result', {}).get('data', []):
            title = item.get('title', '').strip()
            if len(title) < 5:
                continue
            
            ts = item.get('ctime', '')
            
            items.append(HotItem(
                title=title[:120],
                content=item.get('intro', title)[:500],
                source='新浪财经',
                platform='sina',
                url=item.get('url', ''),
                timestamp=ts,
                tags=['财经'],
            ))
        
        logger.info(f"  ✅ 新浪财经: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 新浪财经: {e}")
    return items


def fetch_weibo_hot() -> List[HotItem]:
    """
    微博热搜榜
    API: https://weibo.com/ajax/side/hotSearch
    """
    items = []
    try:
        url = "https://weibo.com/ajax/side/hotSearch"
        resp = requests.get(url, headers={
            **HEADERS,
            'Referer': 'https://weibo.com/',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('realtime', []):
            word = item.get('word', '') or item.get('note', '')
            if not word:
                continue
            
            hot_num = item.get('num', 0) or item.get('raw_hot', 0)
            label = item.get('label_name', '')
            
            items.append(HotItem(
                title=word,
                content=f"{word} {label}".strip(),
                source='微博热搜',
                platform='weibo',
                url=f"https://s.weibo.com/weibo?q=%23{word}%23",
                hot=hot_num,
                tags=['社交', '热搜'] + ([label] if label else []),
            ))
        
        logger.info(f"  ✅ 微博热搜: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 微博热搜: {e}")
    return items


def fetch_baidu_hot() -> List[HotItem]:
    """
    百度热搜
    """
    items = []
    try:
        url = "https://top.baidu.com/api/board?platform=wise&tab=realtime"
        resp = requests.get(url, headers={
            **HEADERS,
            'Referer': 'https://top.baidu.com/',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('cards', [{}])[0].get('content', []):
            word = item.get('word', '') or item.get('query', '')
            if not word:
                continue
            
            desc = item.get('desc', '')
            hot_score = item.get('hotScore', 0)
            
            items.append(HotItem(
                title=word,
                content=f"{word}: {desc}" if desc else word,
                source='百度热搜',
                platform='baidu',
                url=item.get('url', f"https://www.baidu.com/s?wd={word}"),
                hot=int(hot_score) if hot_score else 0,
                tags=['热搜'],
            ))
        
        logger.info(f"  ✅ 百度热搜: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 百度热搜: {e}")
    return items


def fetch_toutiao_hot() -> List[HotItem]:
    """
    今日头条热榜
    """
    items = []
    try:
        url = "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc"
        resp = requests.get(url, headers={
            **HEADERS,
            'Referer': 'https://www.toutiao.com/',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', []):
            title = item.get('Title', '') or item.get('title', '')
            if not title:
                continue
            
            hot_value = item.get('HotValue', 0) or item.get('hot_value', 0)
            
            items.append(HotItem(
                title=title,
                content=title,
                source='今日头条',
                platform='toutiao',
                url=item.get('Url', '') or item.get('url', ''),
                hot=int(hot_value) if hot_value else 0,
                tags=['热搜'],
            ))
        
        logger.info(f"  ✅ 今日头条热榜: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 今日头条热榜: {e}")
    return items


def fetch_zhihu_hot() -> List[HotItem]:
    """
    知乎热榜
    """
    items = []
    try:
        url = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total"
        params = {'limit': 50}
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            'Referer': 'https://www.zhihu.com/hot',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', []):
            target = item.get('target', {})
            title = target.get('title', '') or item.get('title', '')
            if not title:
                continue
            
            excerpt = target.get('excerpt', '')
            detail_text = item.get('detail_text', '')
            
            # 从 detail_text 提取热度数字
            hot_num = 0
            if detail_text:
                m = re.search(r'([\d.]+)\s*万', detail_text)
                if m:
                    hot_num = int(float(m.group(1)) * 10000)
            
            items.append(HotItem(
                title=title,
                content=f"{title}: {excerpt[:200]}" if excerpt else title,
                source='知乎热榜',
                platform='zhihu',
                url=f"https://www.zhihu.com/question/{target.get('id', '')}",
                hot=hot_num,
                tags=['社区', '知乎'],
            ))
        
        logger.info(f"  ✅ 知乎热榜: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 知乎热榜: {e}")
    return items


def fetch_36kr() -> List[HotItem]:
    """
    36氪 - 快讯
    """
    items = []
    try:
        url = "https://36kr.com/api/newsflash"
        params = {'per_page': 50}
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            'Referer': 'https://36kr.com/newsflashes',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('items', []):
            title = item.get('title', '').strip()
            content = item.get('description', '') or title
            content = re.sub(r'<[^>]+>', '', content).strip()
            
            if len(title) < 5:
                continue
            
            items.append(HotItem(
                title=title[:120],
                content=content[:500],
                source='36氪',
                platform='36kr',
                url=f"https://36kr.com/newsflashes/{item.get('id', '')}",
                timestamp=item.get('published_at', ''),
                tags=['科技', '快讯'],
            ))
        
        logger.info(f"  ✅ 36氪快讯: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 36氪快讯: {e}")
    return items


def fetch_ithome() -> List[HotItem]:
    """
    IT之家 - 热榜
    """
    items = []
    try:
        url = "https://m.ithome.com/api/news/newslistpageget"
        params = {'type': 0, 'page': 1}
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('Result', []):
            title = item.get('Title', '').strip()
            desc = item.get('Description', '') or title
            
            if len(title) < 5:
                continue
            
            items.append(HotItem(
                title=title[:120],
                content=desc[:500],
                source='IT之家',
                platform='ithome',
                url=item.get('Url', ''),
                timestamp=item.get('PostDate', ''),
                tags=['科技'],
            ))
        
        logger.info(f"  ✅ IT之家: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ IT之家: {e}")
    return items


def fetch_thepaper() -> List[HotItem]:
    """
    澎湃新闻 - 热榜
    """
    items = []
    try:
        url = "https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar"
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('hotNews', []):
            title = item.get('name', '').strip()
            if not title:
                continue
            
            items.append(HotItem(
                title=title[:120],
                content=title,
                source='澎湃新闻',
                platform='thepaper',
                url=f"https://www.thepaper.cn/newsDetail_forward_{item.get('contId', '')}",
                tags=['新闻'],
            ))
        
        logger.info(f"  ✅ 澎湃新闻: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 澎湃新闻: {e}")
    return items


def fetch_gelonghui() -> List[HotItem]:
    """
    格隆汇 - 快讯
    """
    items = []
    try:
        url = "https://www.gelonghui.com/api/channels/list"
        params = {'page': 1, 'pageSize': 30, 'channelId': 1}
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            'Referer': 'https://www.gelonghui.com/',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('result', []):
            title = item.get('title', '').strip()
            content = item.get('summary', '') or item.get('content', '') or title
            content = re.sub(r'<[^>]+>', '', content).strip()
            
            if len(title) < 5 and len(content) < 10:
                continue
            
            if not title:
                title = content[:80]
            
            items.append(HotItem(
                title=title[:120],
                content=content[:500],
                source='格隆汇',
                platform='gelonghui',
                url=f"https://www.gelonghui.com/p/{item.get('id', '')}",
                timestamp=item.get('timestamp', '') or item.get('createAt', ''),
                tags=['财经'],
            ))
        
        logger.info(f"  ✅ 格隆汇: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 格隆汇: {e}")
    return items


def fetch_xuangubao() -> List[HotItem]:
    """
    选股宝 - 快讯 (同花顺旗下)
    https://flash-api.xuangubao.cn/api/flash/list
    """
    items = []
    try:
        url = "https://flash-api.xuangubao.cn/api/flash/list"
        params = {'platform': 'pcweb', 'page': 1, 'pageSize': 30}
        resp = requests.get(url, params=params, headers={
            **HEADERS,
            'Referer': 'https://xuangubao.cn/',
        }, timeout=TIMEOUT)
        data = resp.json()
        
        for item in data.get('data', {}).get('list', []):
            title = item.get('title', '').strip()
            content = item.get('content', '') or title
            content = re.sub(r'<[^>]+>', '', content).strip()
            
            if not title and not content:
                continue
            if not title:
                title = content[:80]
            
            # 提取相关股票
            stocks = []
            for s in item.get('stocks', []):
                stocks.append(s.get('name', ''))
            
            # 提取概念板块
            subjects = [s.get('name', '') for s in item.get('subjects', [])]
            
            items.append(HotItem(
                title=title[:120],
                content=content[:500],
                source='选股宝',
                platform='xuangubao',
                url=f"https://xuangubao.cn/article/{item.get('id', '')}",
                timestamp=item.get('createdAt', ''),
                tags=['A股', '快讯'] + subjects[:3],
            ))
        
        logger.info(f"  ✅ 选股宝快讯: {len(items)} 条")
    except Exception as e:
        logger.warning(f"  ❌ 选股宝快讯: {e}")
    return items


# ==================== 聚合器 ====================

class HotNewsAggregator:
    """
    多平台热点聚合器
    
    并行抓取 10+ 个平台的热点/快讯，输出统一格式。
    
    用法:
        agg = HotNewsAggregator()
        all_items = agg.fetch_all()
        finance_items = agg.fetch_finance()
        
        # 转为新闻列表格式（兼容 narrative_data_engine）
        news_list = agg.to_text_list(all_items)
    """
    
    # 平台分组
    FINANCE_SOURCES = [
        ('华尔街见闻', fetch_wallstreetcn),
        ('财联社', fetch_cls_telegraph),
        ('东方财富快讯', fetch_eastmoney_news),
        ('东方财富要闻', fetch_eastmoney_stock_news),
        ('新浪财经', fetch_sina_finance),
        ('格隆汇', fetch_gelonghui),
        ('选股宝', fetch_xuangubao),
    ]
    
    TRENDING_SOURCES = [
        ('微博热搜', fetch_weibo_hot),
        ('百度热搜', fetch_baidu_hot),
        ('今日头条', fetch_toutiao_hot),
        ('知乎热榜', fetch_zhihu_hot),
    ]
    
    TECH_SOURCES = [
        ('36氪', fetch_36kr),
        ('IT之家', fetch_ithome),
        ('澎湃新闻', fetch_thepaper),
    ]
    
    ALL_SOURCES = FINANCE_SOURCES + TRENDING_SOURCES + TECH_SOURCES
    
    def __init__(self, max_workers: int = 6):
        self.max_workers = max_workers
        self._cache: List[HotItem] = []
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = 300  # 5分钟缓存
    
    def _fetch_parallel(self, sources: List[Tuple]) -> List[HotItem]:
        """并行抓取多个数据源"""
        all_items = []
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_map = {}
            for name, func in sources:
                future = executor.submit(func)
                future_map[future] = name
            
            for future in as_completed(future_map):
                name = future_map[future]
                try:
                    items = future.result(timeout=30)
                    all_items.extend(items)
                except Exception as e:
                    logger.warning(f"  ⏱️ {name} 超时或异常: {e}")
        
        return all_items
    
    def fetch_all(self, use_cache: bool = True) -> List[HotItem]:
        """
        获取所有平台的热点数据
        
        并行抓取，5分钟缓存。
        """
        if use_cache and self._cache_time:
            elapsed = (datetime.now() - self._cache_time).total_seconds()
            if elapsed < self._cache_ttl and self._cache:
                logger.info(f"📦 使用聚合器缓存 ({len(self._cache)} 条, {elapsed:.0f}s前)")
                return self._cache
        
        print("\n" + "=" * 60)
        print("🔥 多平台热点聚合器 — 并行抓取")
        print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📡 数据源: {len(self.ALL_SOURCES)} 个平台")
        print("=" * 60)
        
        items = self._fetch_parallel(self.ALL_SOURCES)
        
        # 去重
        items = self._deduplicate(items)
        
        # 按时间排序
        items.sort(key=lambda x: x.timestamp or '', reverse=True)
        
        # 统计
        platform_counts = {}
        for item in items:
            p = item.source
            platform_counts[p] = platform_counts.get(p, 0) + 1
        
        print(f"\n📊 聚合结果: 共 {len(items)} 条 (去重后)")
        for p, c in sorted(platform_counts.items(), key=lambda x: x[1], reverse=True):
            print(f"  {p}: {c} 条")
        
        # 更新缓存
        self._cache = items
        self._cache_time = datetime.now()
        
        return items
    
    def fetch_finance(self) -> List[HotItem]:
        """仅获取财经专业数据源"""
        print("\n💰 获取财经快讯...")
        items = self._fetch_parallel(self.FINANCE_SOURCES)
        items = self._deduplicate(items)
        items.sort(key=lambda x: x.timestamp or '', reverse=True)
        logger.info(f"  💰 财经快讯: {len(items)} 条")
        return items
    
    def fetch_trending(self) -> List[HotItem]:
        """仅获取社交热搜"""
        print("\n🔥 获取社交热搜...")
        items = self._fetch_parallel(self.TRENDING_SOURCES)
        items = self._deduplicate(items)
        items.sort(key=lambda x: x.hot or 0, reverse=True)
        logger.info(f"  🔥 热搜: {len(items)} 条")
        return items
    
    def to_text_list(self, items: List[HotItem] = None) -> List[str]:
        """
        转为纯文本列表（用于叙事发现的关键词分析）
        """
        if items is None:
            items = self.fetch_all()
        return [item.title for item in items if item.title]
    
    def to_news_list(self, items: List[HotItem] = None) -> List[Dict]:
        """
        转为新闻列表格式（兼容 ignition_monitor / narrative_data_engine）
        格式: [{'title': str, 'content': str, 'time': str, 'source': str}]
        """
        if items is None:
            items = self.fetch_all()
        
        return [
            {
                'title': item.title,
                'content': item.content,
                'time': item.timestamp,
                'source': item.source,
                'url': item.url,
                'hot': item.hot,
                'tags': item.tags,
            }
            for item in items
        ]
    
    @staticmethod
    def _deduplicate(items: List[HotItem]) -> List[HotItem]:
        """基于标题相似度去重"""
        seen = set()
        result = []
        for item in items:
            # 用标题前30字的hash去重
            key = hashlib.md5(item.title[:30].encode('utf-8', errors='ignore')).hexdigest()
            if key not in seen:
                seen.add(key)
                result.append(item)
        return result
    
    def get_stats(self) -> Dict:
        """获取各平台状态"""
        return {
            'total_sources': len(self.ALL_SOURCES),
            'finance_sources': len(self.FINANCE_SOURCES),
            'trending_sources': len(self.TRENDING_SOURCES),
            'tech_sources': len(self.TECH_SOURCES),
            'cached_items': len(self._cache),
            'cache_age_seconds': (datetime.now() - self._cache_time).total_seconds() if self._cache_time else None,
        }


# ==================== CLI 测试 ====================

def main():
    """测试聚合器"""
    print("█" * 60)
    print("  多平台热点聚合器 — 测试")
    print("█" * 60)
    
    agg = HotNewsAggregator()
    items = agg.fetch_all(use_cache=False)
    
    # 显示各平台TOP3
    from collections import defaultdict
    by_source = defaultdict(list)
    for item in items:
        by_source[item.source].append(item)
    
    for source, source_items in by_source.items():
        print(f"\n🏷️ {source} (共{len(source_items)}条):")
        for item in source_items[:3]:
            hot_str = f" 🔥{item.hot}" if item.hot else ""
            print(f"  • {item.title[:60]}{hot_str}")
    
    print(f"\n✅ 总计: {len(items)} 条热点")
    
    # 统计
    texts = agg.to_text_list(items)
    print(f"📝 文本列表: {len(texts)} 条 (用于叙事发现)")
    
    return agg


if __name__ == "__main__":
    main()
