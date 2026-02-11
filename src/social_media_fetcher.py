# -*- coding: utf-8 -*-
"""
社交媒体 & 热度数据获取模块
============================
整合国内平台 + Telegram频道 + Twitter/X(via RSS) + 通用RSS源

数据源清单:
  [国内] 雪球热门成交/关注/讨论, 东方财富人气榜, 百度股市通
  [TG]   财经快讯频道 (telethon 异步拉取)
  [X]    KOL推文 (Nitter RSS / feedparser)
  [RSS]  通用财经RSS订阅 (feedparser)

配置文件: src/social_media_config.json
"""

import sys
import os
import json
import asyncio
import logging
import time
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field, asdict

# 路径处理
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, ROOT_DIR)

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

import pandas as pd

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# 可选导入
try:
    import akshare as ak
    HAS_AKSHARE = True
except ImportError:
    HAS_AKSHARE = False

try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    HAS_FEEDPARSER = False

try:
    from telethon import TelegramClient
    from telethon.sessions import StringSession
    HAS_TELETHON = True
except ImportError:
    HAS_TELETHON = False


# ==================== 配置管理 ====================

CONFIG_PATH = os.path.join(SRC_DIR, 'social_media_config.json')

DEFAULT_CONFIG = {
    "telegram": {
        "enabled": False,
        "api_id": "",
        "api_hash": "",
        "session_string": "",
        "channels": [
            {"name": "财联社电报", "username": "cls_telegraph", "lang": "zh"},
            {"name": "金十数据", "username": "jin10_news", "lang": "zh"},
            {"name": "华尔街见闻", "username": "wallstreetcn", "lang": "zh"},
            {"name": "DeepSeek AI", "username": "deepseek_ai", "lang": "en"},
        ],
        "max_messages_per_channel": 50,
        "lookback_hours": 24
    },
    "twitter_rss": {
        "enabled": True,
        "nitter_instances": [
            "https://nitter.privacydev.net",
            "https://nitter.poast.org",
            "https://nitter.woodland.cafe",
        ],
        "accounts": [
            {"handle": "elonmusk", "name": "Elon Musk", "tags": ["AI", "Tesla", "SpaceX", "人形机器人"]},
            {"handle": "sama", "name": "Sam Altman", "tags": ["AI", "OpenAI", "AGI"]},
            {"handle": "JimFan92", "name": "Jim Fan (NVIDIA)", "tags": ["AI", "机器人", "具身智能"]},
            {"handle": "kaboroevsky", "name": "Kaboro", "tags": ["AI", "量化"]},
            {"handle": "RnijapRin", "name": "Rnijap", "tags": ["A股", "叙事交易"]},
        ],
        "max_tweets_per_account": 20,
        "timeout_seconds": 15
    },
    "rss_feeds": {
        "enabled": True,
        "feeds": [
            {"name": "36kr", "url": "https://36kr.com/feed", "lang": "zh", "tags": ["科技", "创投"]},
            {"name": "CoinDesk", "url": "https://www.coindesk.com/arc/outboundfeeds/rss/", "lang": "en", "tags": ["加密", "区块链"]},
            {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "lang": "en", "tags": ["科技", "AI"]},
            {"name": "The Verge", "url": "https://www.theverge.com/rss/index.xml", "lang": "en", "tags": ["科技"]},
        ],
        "max_items_per_feed": 30,
        "timeout_seconds": 15
    }
}


def load_config() -> Dict:
    """加载配置，不存在则创建默认配置"""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            # 合并默认值（防止新字段缺失）
            for key in DEFAULT_CONFIG:
                if key not in cfg:
                    cfg[key] = DEFAULT_CONFIG[key]
            return cfg
        except Exception as e:
            logger.warning(f"配置文件读取失败: {e}, 使用默认配置")
    
    # 创建默认配置文件
    save_config(DEFAULT_CONFIG)
    return DEFAULT_CONFIG.copy()


def save_config(cfg: Dict):
    """保存配置文件"""
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    logger.info(f"配置已保存: {CONFIG_PATH}")


# ==================== 统一消息格式 ====================

@dataclass
class SocialMessage:
    """统一的社交媒体消息格式"""
    source: str = ""          # 来源平台: telegram/twitter/rss/xueqiu/eastmoney
    channel: str = ""         # 频道/账号名
    title: str = ""           # 标题（RSS有标题；TG/Twitter用内容前50字）
    content: str = ""         # 完整内容
    url: str = ""             # 原始链接
    timestamp: str = ""       # ISO格式时间戳
    lang: str = "zh"          # 语言: zh/en
    tags: List[str] = field(default_factory=list)   # 标签
    engagement: Dict = field(default_factory=dict)   # 互动数据 {views, likes, forwards}
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @property
    def short_text(self) -> str:
        """用于关键词匹配的简短文本"""
        return f"{self.title} {self.content[:200]}"


# ==================== Telegram 数据源 ====================

class TelegramFetcher:
    """
    Telegram 频道消息获取器
    
    两种模式（自动选择）:
    1. 网页抓取模式 (默认): 抓取 t.me/s/频道名 的公开网页，零配置
    2. API模式 (可选): 用 telethon + api_id/api_hash，功能更强
    
    对于公开财经频道，网页模式完全够用，不需要配置任何凭据。
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.api_id = config.get('api_id', '')
        self.api_hash = config.get('api_hash', '')
        self.session_string = config.get('session_string', '')
        self.channels = config.get('channels', [])
        self.max_messages = config.get('max_messages_per_channel', 50)
        self.lookback_hours = config.get('lookback_hours', 24)
        
        # 有 API 凭据就用 API 模式，否则用网页抓取模式
        self._has_api = bool(self.api_id and self.api_hash) and HAS_TELETHON
        # 只要有频道列表就启用（网页模式不需要凭据）
        self.enabled = config.get('enabled', True) and bool(self.channels)
    
    def is_configured(self) -> bool:
        """检查是否已配置 (网页模式始终可用)"""
        return bool(self.channels)
    
    async def _fetch_channel_messages(self, client: 'TelegramClient', 
                                       channel_info: Dict) -> List[SocialMessage]:
        """异步获取单个频道的消息"""
        messages = []
        username = channel_info.get('username', '')
        channel_name = channel_info.get('name', username)
        lang = channel_info.get('lang', 'zh')
        
        try:
            entity = await client.get_entity(username)
            cutoff = datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)
            
            async for msg in client.iter_messages(entity, limit=self.max_messages):
                if msg.date and msg.date < cutoff:
                    break
                
                if not msg.text:
                    continue
                
                text = msg.text.strip()
                if len(text) < 10:
                    continue
                
                messages.append(SocialMessage(
                    source='telegram',
                    channel=channel_name,
                    title=text[:80].replace('\n', ' '),
                    content=text,
                    url=f"https://t.me/{username}/{msg.id}" if username else "",
                    timestamp=msg.date.isoformat() if msg.date else "",
                    lang=lang,
                    tags=channel_info.get('tags', []),
                    engagement={
                        'views': getattr(msg, 'views', 0) or 0,
                        'forwards': getattr(msg, 'forwards', 0) or 0,
                    }
                ))
            
            logger.info(f"  ✅ TG [{channel_name}]: {len(messages)} 条消息")
        except Exception as e:
            logger.warning(f"  ❌ TG [{channel_name}]: {e}")
        
        return messages
    
    async def _fetch_all_async(self) -> List[SocialMessage]:
        """异步获取所有频道"""
        all_messages = []
        
        # 创建客户端
        if self.session_string:
            client = TelegramClient(StringSession(self.session_string),
                                   int(self.api_id), self.api_hash)
        else:
            session_path = os.path.join(SRC_DIR, 'data', 'telegram_session')
            client = TelegramClient(session_path, int(self.api_id), self.api_hash)
        
        try:
            await client.start()
            
            # 保存 session string 供后续使用
            new_session = client.session.save()
            if new_session and new_session != self.session_string:
                self.session_string = new_session
                # 更新配置文件中的 session
                cfg = load_config()
                cfg['telegram']['session_string'] = new_session
                save_config(cfg)
            
            for ch in self.channels:
                msgs = await self._fetch_channel_messages(client, ch)
                all_messages.extend(msgs)
        
        finally:
            await client.disconnect()
        
        return all_messages
    
    def _fetch_channel_web(self, channel_info: Dict) -> List[SocialMessage]:
        """
        网页抓取模式: 从 t.me/s/频道名 获取公开频道消息
        不需要任何 API 凭据，适用于所有公开频道。
        """
        import requests
        import re
        
        messages = []
        username = channel_info.get('username', '')
        channel_name = channel_info.get('name', username)
        lang = channel_info.get('lang', 'zh')
        
        if not username:
            return []
        
        url = f"https://t.me/s/{username}"
        
        try:
            resp = requests.get(url, timeout=15, 
                              headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
            
            if resp.status_code != 200:
                logger.warning(f"  ❌ TG [{channel_name}]: HTTP {resp.status_code}")
                return []
            
            html = resp.text
            
            # 提取消息文本 (tgme_widget_message_text 类)
            text_pattern = r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>'
            texts = re.findall(text_pattern, html, re.DOTALL)
            
            # 提取消息链接 (data-post 属性)
            post_pattern = r'data-post="([^"]+)"'
            posts = re.findall(post_pattern, html)
            
            # 提取时间 (datetime 属性)
            time_pattern = r'<time[^>]*datetime="([^"]+)"'
            times = re.findall(time_pattern, html)
            
            # 提取浏览量
            view_pattern = r'<span class="tgme_widget_message_views">([^<]+)</span>'
            views = re.findall(view_pattern, html)
            
            for i, text_html in enumerate(texts):
                # 清理 HTML 标签
                text = re.sub(r'<br\s*/?>', '\n', text_html)
                text = re.sub(r'<[^>]+>', '', text)
                text = text.strip()
                
                if len(text) < 10:
                    continue
                
                # 构建消息链接
                post_id = posts[i] if i < len(posts) else ''
                msg_url = f"https://t.me/{post_id}" if post_id else f"https://t.me/{username}"
                
                # 时间
                ts = times[i] if i < len(times) else ''
                
                # 浏览量
                view_count = 0
                if i < len(views):
                    v = views[i].strip().replace('K', '000').replace('M', '000000').replace('.', '')
                    try:
                        view_count = int(v)
                    except:
                        pass
                
                messages.append(SocialMessage(
                    source='telegram',
                    channel=channel_name,
                    title=text[:80].replace('\n', ' '),
                    content=text[:500],
                    url=msg_url,
                    timestamp=ts,
                    lang=lang,
                    tags=channel_info.get('tags', []),
                    engagement={'views': view_count}
                ))
            
            # 只取最新的N条
            messages = messages[-self.max_messages:]
            
            if messages:
                logger.info(f"  ✅ TG [{channel_name}]: {len(messages)} 条消息 (网页模式)")
            else:
                logger.info(f"  ⚠️ TG [{channel_name}]: 无消息或频道不公开")
                
        except Exception as e:
            logger.warning(f"  ❌ TG [{channel_name}]: {e}")
        
        return messages
    
    def fetch(self) -> List[SocialMessage]:
        """
        获取所有 Telegram 频道消息
        
        自动选择模式:
        - 有 api_id/api_hash → 用 telethon API (功能更强)
        - 没有 → 用网页抓取 (零配置, 适用于公开频道)
        """
        if not self.enabled:
            logger.info("  ⚠️ Telegram: 未启用")
            return []
        
        if not self.channels:
            return []
        
        logger.info(f"📱 拉取 Telegram 频道 ({len(self.channels)} 个)...")
        
        # 优先用 API 模式
        if self._has_api:
            logger.info("  使用 API 模式 (telethon)")
            try:
                try:
                    loop = asyncio.get_running_loop()
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        result = pool.submit(
                            lambda: asyncio.run(self._fetch_all_async())
                        ).result(timeout=120)
                    return result
                except RuntimeError:
                    return asyncio.run(self._fetch_all_async())
            except Exception as e:
                logger.warning(f"  API 模式失败: {e}, 降级到网页模式")
        
        # 网页抓取模式 (不需要 api_id)
        logger.info("  使用网页模式 (零配置)")
        all_messages = []
        for ch in self.channels:
            msgs = self._fetch_channel_web(ch)
            all_messages.extend(msgs)
            time.sleep(0.3)
        
        return all_messages


# ==================== Twitter/X RSS 数据源 ====================

class TwitterRSSFetcher:
    """
    Twitter/X 推文获取器 (通过 Nitter RSS / RSSHub)
    
    获取策略（自动降级）:
    1. RSSHub (rsshub.app) - 稳定性好
    2. Nitter 实例 - 备选
    
    无需 Twitter API key。
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.enabled = config.get('enabled', True) and HAS_FEEDPARSER
        self.nitter_instances = config.get('nitter_instances', [])
        self.rsshub_instances = config.get('rsshub_instances', [
            "https://rsshub.app",
            "https://rsshub.rssforever.com",
        ])
        self.accounts = config.get('accounts', [])
        self.max_tweets = config.get('max_tweets_per_account', 20)
        self.timeout = config.get('timeout_seconds', 15)
        self._working_source = None   # ('rsshub', url) or ('nitter', url)
    
    def _find_working_source(self) -> Optional[Tuple[str, str]]:
        """探测可用的数据源 (RSSHub优先，Nitter备选)"""
        if self._working_source:
            return self._working_source
        
        import requests
        
        # 1. 尝试 RSSHub
        for instance in self.rsshub_instances:
            try:
                test_url = f"{instance}/twitter/user/elonmusk"
                r = requests.get(test_url, timeout=self.timeout,
                               headers={'User-Agent': 'Mozilla/5.0'})
                if r.status_code == 200 and ('<rss' in r.text[:500].lower() or '<feed' in r.text[:500].lower()):
                    self._working_source = ('rsshub', instance)
                    logger.info(f"  ✅ RSSHub 可用: {instance}")
                    return self._working_source
            except:
                continue
        
        # 2. 尝试 Nitter
        for instance in self.nitter_instances:
            try:
                r = requests.get(f"{instance}/elonmusk/rss",
                               timeout=self.timeout,
                               headers={'User-Agent': 'Mozilla/5.0'})
                if r.status_code == 200 and '<rss' in r.text[:500].lower():
                    self._working_source = ('nitter', instance)
                    logger.info(f"  ✅ Nitter 可用: {instance}")
                    return self._working_source
            except:
                continue
        
        return None
    
    def _build_rss_url(self, handle: str, source_type: str, base_url: str) -> str:
        """构建 RSS URL"""
        if source_type == 'rsshub':
            return f"{base_url}/twitter/user/{handle}"
        else:  # nitter
            return f"{base_url}/{handle}/rss"
    
    def _fetch_account(self, account: Dict, source_type: str, base_url: str) -> List[SocialMessage]:
        """获取单个 Twitter 账号的推文"""
        messages = []
        handle = account.get('handle', '')
        name = account.get('name', handle)
        tags = account.get('tags', [])
        
        rss_url = self._build_rss_url(handle, source_type, base_url)
        
        try:
            feed = feedparser.parse(rss_url)
            
            if not feed.entries:
                logger.info(f"  ⚠️ X @{handle}: 无推文或无法访问")
                return []
            
            import re
            for entry in feed.entries[:self.max_tweets]:
                # 提取文本内容
                content = entry.get('title', '') or entry.get('summary', '') or entry.get('description', '')
                # 清理 HTML 标签
                content = re.sub(r'<[^>]+>', '', content).strip()
                
                if len(content) < 5:
                    continue
                
                # 时间处理
                published = entry.get('published', '') or entry.get('updated', '')
                try:
                    from email.utils import parsedate_to_datetime
                    dt = parsedate_to_datetime(published)
                    timestamp = dt.isoformat()
                except:
                    timestamp = published
                
                tweet_url = entry.get('link', '')
                # RSSHub 的 link 可能是相对路径
                if tweet_url and not tweet_url.startswith('http'):
                    tweet_url = f"https://twitter.com/{handle}"
                
                messages.append(SocialMessage(
                    source='twitter',
                    channel=f"@{handle} ({name})",
                    title=content[:80].replace('\n', ' '),
                    content=content,
                    url=tweet_url,
                    timestamp=timestamp,
                    lang='en',
                    tags=tags,
                    engagement={}
                ))
            
            logger.info(f"  ✅ X @{handle}: {len(messages)} 条推文")
        except Exception as e:
            logger.warning(f"  ❌ X @{handle}: {e}")
        
        return messages
    
    def fetch(self) -> List[SocialMessage]:
        """获取所有 Twitter 账号的推文"""
        if not self.enabled:
            if not HAS_FEEDPARSER:
                logger.info("  ⚠️ Twitter RSS: feedparser 未安装 (pip install feedparser)")
            else:
                logger.info("  ⚠️ Twitter RSS: 未启用")
            return []
        
        if not self.accounts:
            return []
        
        logger.info(f"🐦 拉取 Twitter/X 推文 ({len(self.accounts)} 个账号)...")
        
        # 找可用数据源
        source = self._find_working_source()
        if not source:
            logger.warning("  ❌ RSSHub 和 Nitter 实例均不可用")
            logger.info("     提示: 需要代理访问外网。检查 Clash 代理是否开启。")
            return []
        
        source_type, base_url = source
        logger.info(f"  使用 {source_type}: {base_url}")
        
        all_messages = []
        for account in self.accounts:
            msgs = self._fetch_account(account, source_type, base_url)
            all_messages.extend(msgs)
            time.sleep(0.5)  # 避免请求过快
        
        return all_messages


# ==================== 通用 RSS 数据源 ====================

class RSSFetcher:
    """
    通用 RSS 订阅获取器
    
    支持任意 RSS/Atom 源，用于获取财经/科技新闻。
    """
    
    def __init__(self, config: Dict):
        self.config = config
        self.enabled = config.get('enabled', True) and HAS_FEEDPARSER
        self.feeds = config.get('feeds', [])
        self.max_items = config.get('max_items_per_feed', 30)
        self.timeout = config.get('timeout_seconds', 15)
    
    def _fetch_feed(self, feed_info: Dict) -> List[SocialMessage]:
        """获取单个 RSS 源"""
        messages = []
        name = feed_info.get('name', 'Unknown')
        url = feed_info.get('url', '')
        lang = feed_info.get('lang', 'en')
        tags = feed_info.get('tags', [])
        
        try:
            feed = feedparser.parse(url)
            
            if not feed.entries:
                logger.info(f"  ⚠️ RSS [{name}]: 无内容或无法访问")
                return []
            
            for entry in feed.entries[:self.max_items]:
                title = entry.get('title', '').strip()
                summary = entry.get('summary', '') or entry.get('description', '')
                
                # 清理 HTML
                import re
                summary = re.sub(r'<[^>]+>', '', summary).strip()
                
                if not title and not summary:
                    continue
                
                # 时间
                published = entry.get('published', '') or entry.get('updated', '')
                try:
                    from email.utils import parsedate_to_datetime
                    dt = parsedate_to_datetime(published)
                    timestamp = dt.isoformat()
                except:
                    timestamp = published
                
                messages.append(SocialMessage(
                    source='rss',
                    channel=name,
                    title=title[:120],
                    content=f"{title}\n{summary[:500]}",
                    url=entry.get('link', ''),
                    timestamp=timestamp,
                    lang=lang,
                    tags=tags,
                    engagement={}
                ))
            
            logger.info(f"  ✅ RSS [{name}]: {len(messages)} 条")
        except Exception as e:
            logger.warning(f"  ❌ RSS [{name}]: {e}")
        
        return messages
    
    def fetch(self) -> List[SocialMessage]:
        """获取所有 RSS 源"""
        if not self.enabled:
            if not HAS_FEEDPARSER:
                logger.info("  ⚠️ RSS: feedparser 未安装")
            else:
                logger.info("  ⚠️ RSS: 未启用")
            return []
        
        if not self.feeds:
            return []
        
        logger.info(f"📡 拉取 RSS 源 ({len(self.feeds)} 个)...")
        
        all_messages = []
        for feed_info in self.feeds:
            msgs = self._fetch_feed(feed_info)
            all_messages.extend(msgs)
        
        return all_messages


# ==================== 国内平台数据源 (保留原有功能) ====================

class DomesticFetcher:
    """国内平台热度数据获取器 (雪球/东财/百度)"""
    
    def __init__(self):
        self.has_akshare = HAS_AKSHARE
    
    def get_xueqiu_hot_deal(self) -> pd.DataFrame:
        """获取雪球热门成交"""
        if not self.has_akshare:
            return pd.DataFrame()
        try:
            df = ak.stock_hot_deal_xq()
            if df is not None and not df.empty:
                logger.info(f"  ✅ 雪球热门成交: {len(df)} 条")
                return df
        except Exception as e:
            logger.warning(f"  ❌ 雪球热门成交: {e}")
        return pd.DataFrame()
    
    def get_xueqiu_hot_follow(self) -> pd.DataFrame:
        """获取雪球热门关注"""
        if not self.has_akshare:
            return pd.DataFrame()
        try:
            df = ak.stock_hot_follow_xq()
            if df is not None and not df.empty:
                logger.info(f"  ✅ 雪球热门关注: {len(df)} 条")
                return df
        except Exception as e:
            logger.warning(f"  ❌ 雪球热门关注: {e}")
        return pd.DataFrame()
    
    def get_xueqiu_hot_tweet(self) -> pd.DataFrame:
        """获取雪球热门讨论"""
        if not self.has_akshare:
            return pd.DataFrame()
        try:
            df = ak.stock_hot_tweet_xq()
            if df is not None and not df.empty:
                logger.info(f"  ✅ 雪球热门讨论: {len(df)} 条")
                return df
        except Exception as e:
            logger.warning(f"  ❌ 雪球热门讨论: {e}")
        return pd.DataFrame()
    
    def get_eastmoney_hot_rank(self) -> pd.DataFrame:
        """获取东方财富人气榜"""
        if not self.has_akshare:
            return pd.DataFrame()
        try:
            df = ak.stock_hot_rank_em()
            if df is not None and not df.empty:
                logger.info(f"  ✅ 东财人气榜: {len(df)} 条")
                return df
        except Exception as e:
            logger.warning(f"  ❌ 东财人气榜: {e}")
        return pd.DataFrame()
    
    def get_baidu_hot_search(self) -> pd.DataFrame:
        """获取百度股市通热搜"""
        if not self.has_akshare:
            return pd.DataFrame()
        try:
            df = ak.stock_hot_search_baidu()
            if df is not None and not df.empty:
                logger.info(f"  ✅ 百度股市通热搜: {len(df)} 条")
                return df
        except Exception as e:
            logger.warning(f"  ❌ 百度股市通热搜: {e}")
        return pd.DataFrame()
    
    def get_all_hot_data(self) -> Dict:
        """获取全部国内平台热度数据"""
        return {
            'xueqiu_deal': self.get_xueqiu_hot_deal(),
            'xueqiu_follow': self.get_xueqiu_hot_follow(),
            'xueqiu_tweet': self.get_xueqiu_hot_tweet(),
            'eastmoney_hot': self.get_eastmoney_hot_rank(),
            'baidu_hot': self.get_baidu_hot_search(),
        }


# ==================== 统一数据获取器 ====================

class SocialDataFetcher:
    """
    统一社交媒体数据获取器
    
    整合所有数据源，提供统一的消息列表输出。
    支持:
    - 国内: 雪球/东财/百度 (akshare)
    - Telegram: 财经频道 (telethon)
    - Twitter/X: KOL推文 (Nitter RSS)
    - RSS: 通用财经新闻源 (feedparser)
    
    用法:
        fetcher = SocialDataFetcher()
        
        # 获取所有外部消息 (TG + Twitter + RSS)
        messages = fetcher.fetch_all_messages()
        
        # 获取国内热度数据
        hot_data = fetcher.get_domestic_hot_data()
        
        # 转为新闻列表 (兼容 ignition_monitor 格式)
        news_list = fetcher.to_news_list(messages)
    """
    
    def __init__(self, config: Dict = None):
        self.config = config or load_config()
        
        # 初始化各数据源
        self.telegram = TelegramFetcher(self.config.get('telegram', {}))
        self.twitter = TwitterRSSFetcher(self.config.get('twitter_rss', {}))
        self.rss = RSSFetcher(self.config.get('rss_feeds', {}))
        self.domestic = DomesticFetcher()
        
        # 缓存
        self._message_cache: List[SocialMessage] = []
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = 600  # 10分钟缓存
    
    def fetch_telegram(self) -> List[SocialMessage]:
        """仅获取 Telegram 消息"""
        return self.telegram.fetch()
    
    def fetch_twitter(self) -> List[SocialMessage]:
        """仅获取 Twitter 推文"""
        return self.twitter.fetch()
    
    def fetch_rss(self) -> List[SocialMessage]:
        """仅获取 RSS 源"""
        return self.rss.fetch()
    
    def fetch_all_messages(self, use_cache: bool = True) -> List[SocialMessage]:
        """
        获取所有外部消息源 (Telegram + Twitter + RSS)
        
        Args:
            use_cache: 是否使用缓存 (10分钟内有效)
            
        Returns:
            SocialMessage 列表，按时间倒序排列
        """
        # 检查缓存
        if use_cache and self._cache_time:
            elapsed = (datetime.now() - self._cache_time).total_seconds()
            if elapsed < self._cache_ttl and self._message_cache:
                logger.info(f"📦 使用缓存数据 ({len(self._message_cache)} 条, {elapsed:.0f}秒前)")
                return self._message_cache
        
        print("=" * 60)
        print("🌐 获取全球社交媒体数据")
        print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        
        all_messages: List[SocialMessage] = []
        source_stats = {}
        
        # 1. Telegram
        try:
            tg_msgs = self.telegram.fetch()
            all_messages.extend(tg_msgs)
            source_stats['telegram'] = len(tg_msgs)
        except Exception as e:
            logger.error(f"Telegram 获取异常: {e}")
            source_stats['telegram'] = 0
        
        # 2. Twitter/X
        try:
            tw_msgs = self.twitter.fetch()
            all_messages.extend(tw_msgs)
            source_stats['twitter'] = len(tw_msgs)
        except Exception as e:
            logger.error(f"Twitter 获取异常: {e}")
            source_stats['twitter'] = 0
        
        # 3. RSS
        try:
            rss_msgs = self.rss.fetch()
            all_messages.extend(rss_msgs)
            source_stats['rss'] = len(rss_msgs)
        except Exception as e:
            logger.error(f"RSS 获取异常: {e}")
            source_stats['rss'] = 0
        
        # 去重 (基于内容 hash)
        all_messages = self._deduplicate(all_messages)
        
        # 按时间排序
        all_messages.sort(key=lambda m: m.timestamp or '', reverse=True)
        
        # 统计
        total = len(all_messages)
        print(f"\n📊 获取汇总:")
        print(f"  Telegram: {source_stats.get('telegram', 0)} 条")
        print(f"  Twitter/X: {source_stats.get('twitter', 0)} 条")
        print(f"  RSS: {source_stats.get('rss', 0)} 条")
        print(f"  去重后总计: {total} 条")
        
        # 更新缓存
        self._message_cache = all_messages
        self._cache_time = datetime.now()
        
        return all_messages
    
    def get_domestic_hot_data(self) -> Dict:
        """获取国内平台热度数据"""
        print("\n" + "=" * 60)
        print("🇨🇳 获取国内社交热度数据")
        print("=" * 60)
        return self.domestic.get_all_hot_data()
    
    def to_news_list(self, messages: List[SocialMessage] = None) -> List[Dict]:
        """
        将 SocialMessage 转为 ignition_monitor 兼容的新闻列表格式
        
        格式: [{'title': str, 'time': str, 'source': str}]
        """
        if messages is None:
            messages = self.fetch_all_messages()
        
        news_list = []
        for msg in messages:
            news_list.append({
                'title': msg.title,
                'content': msg.content,
                'time': msg.timestamp,
                'source': f"{msg.source}:{msg.channel}",
                'url': msg.url,
                'lang': msg.lang,
                'tags': msg.tags,
            })
        
        return news_list
    
    def get_all_data(self) -> Dict:
        """
        获取所有数据（外部消息 + 国内热度）
        
        Returns:
            {
                'messages': [SocialMessage],
                'news_list': [dict],
                'domestic': {hot data},
                'stats': {source counts},
                'timestamp': str
            }
        """
        messages = self.fetch_all_messages()
        domestic = self.get_domestic_hot_data()
        
        return {
            'messages': messages,
            'news_list': self.to_news_list(messages),
            'domestic': domestic,
            'stats': {
                'telegram': sum(1 for m in messages if m.source == 'telegram'),
                'twitter': sum(1 for m in messages if m.source == 'twitter'),
                'rss': sum(1 for m in messages if m.source == 'rss'),
                'domestic_sources': sum(
                    1 for v in domestic.values() 
                    if isinstance(v, pd.DataFrame) and not v.empty
                ),
            },
            'timestamp': datetime.now().isoformat()
        }
    
    def calculate_narrative_heat(self, narrative_name: str, 
                                  related_stocks: List[str]) -> Dict:
        """
        计算叙事的综合热度（兼容旧接口）
        
        综合国内热度 + 海外消息中的叙事关键词匹配
        """
        # 国内热度
        domestic = self.get_domestic_hot_data()
        
        xueqiu_count = 0
        eastmoney_count = 0
        total_stocks = max(len(related_stocks), 1)
        
        for stock in related_stocks:
            for df_key in ['xueqiu_deal', 'xueqiu_follow', 'xueqiu_tweet']:
                df = domestic.get(df_key, pd.DataFrame())
                if df is not None and not df.empty:
                    for col in df.columns:
                        if '代码' in str(col):
                            if df[col].astype(str).str.contains(stock).any():
                                xueqiu_count += 1
                            break
            
            em_df = domestic.get('eastmoney_hot', pd.DataFrame())
            if em_df is not None and not em_df.empty:
                for col in em_df.columns:
                    if '代码' in str(col):
                        if em_df[col].astype(str).str.contains(stock).any():
                            eastmoney_count += 1
                        break
        
        xueqiu_presence = xueqiu_count / (total_stocks * 3) * 100
        eastmoney_presence = eastmoney_count / total_stocks * 100
        
        # 海外消息匹配
        messages = self._message_cache or []
        global_mentions = 0
        for msg in messages:
            text = msg.short_text.lower()
            if narrative_name.lower() in text:
                global_mentions += 1
        
        global_score = min(global_mentions * 5, 30)  # 最多加30分
        
        heat_score = 0.5 * (0.6 * xueqiu_presence + 0.4 * eastmoney_presence) + 0.5 * global_score
        
        return {
            'narrative': narrative_name,
            'heat_score': round(heat_score, 2),
            'xueqiu_presence': round(xueqiu_presence, 2),
            'eastmoney_presence': round(eastmoney_presence, 2),
            'global_mentions': global_mentions,
            'global_score': global_score,
            'stocks_analyzed': total_stocks,
        }
    
    @staticmethod
    def _deduplicate(messages: List[SocialMessage]) -> List[SocialMessage]:
        """基于内容 hash 去重"""
        seen = set()
        result = []
        for msg in messages:
            # 用内容前100字做hash
            key = hashlib.md5(msg.content[:100].encode('utf-8', errors='ignore')).hexdigest()
            if key not in seen:
                seen.add(key)
                result.append(msg)
        return result
    
    def get_source_status(self) -> Dict:
        """获取各数据源状态"""
        status = {
            'telegram': {
                'installed': HAS_TELETHON,
                'enabled': self.telegram.enabled,
                'configured': self.telegram.is_configured() if HAS_TELETHON else False,
                'channels': len(self.telegram.channels),
            },
            'twitter_rss': {
                'installed': HAS_FEEDPARSER,
                'enabled': self.twitter.enabled,
                'accounts': len(self.twitter.accounts),
                'nitter_instances': len(self.twitter.nitter_instances),
            },
            'rss': {
                'installed': HAS_FEEDPARSER,
                'enabled': self.rss.enabled,
                'feeds': len(self.rss.feeds),
            },
            'domestic': {
                'installed': HAS_AKSHARE,
                'enabled': HAS_AKSHARE,
            }
        }
        return status


# ==================== CLI 测试 ====================

def test_social_media():
    """测试所有社交媒体数据源"""
    # 加载网络配置
    try:
        import network_config
    except:
        pass
    
    print("\n" + "█" * 60)
    print("  社交媒体数据获取测试")
    print("█" * 60)
    
    fetcher = SocialDataFetcher()
    
    # 1. 数据源状态
    print("\n📋 数据源状态:")
    status = fetcher.get_source_status()
    for src_name, src_info in status.items():
        installed = "✅" if src_info.get('installed') else "❌"
        enabled = "🟢" if src_info.get('enabled') else "🔴"
        print(f"  {installed} {enabled} {src_name}: {src_info}")
    
    # 2. 获取外部消息
    messages = fetcher.fetch_all_messages(use_cache=False)
    
    if messages:
        print(f"\n📰 最新消息 TOP 10:")
        for i, msg in enumerate(messages[:10], 1):
            src_icon = {'telegram': '📱', 'twitter': '🐦', 'rss': '📡'}.get(msg.source, '❓')
            print(f"  {i}. {src_icon} [{msg.channel}] {msg.title[:60]}")
            if msg.url:
                print(f"     🔗 {msg.url[:80]}")
    
    # 3. 国内热度
    domestic = fetcher.get_domestic_hot_data()
    
    for key, df in domestic.items():
        if isinstance(df, pd.DataFrame) and not df.empty:
            print(f"\n{key} TOP 5:")
            print(df.head(5).to_string())
    
    # 4. 转为新闻列表
    news_list = fetcher.to_news_list(messages)
    print(f"\n✅ 转换为新闻列表: {len(news_list)} 条")
    
    return fetcher


if __name__ == "__main__":
    test_social_media()
