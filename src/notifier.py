# -*- coding: utf-8 -*-
"""
消息推送模块
============
支持 Telegram Bot / 微信(Server酱+pushplus) 推送分析预警。

配置文件: src/notify_config.json

Telegram Bot 创建步骤:
  1. 在 Telegram 搜索 @BotFather
  2. 发送 /newbot，按提示取名
  3. 获得 Bot Token (形如 123456:ABCdef...)
  4. 与你的 Bot 对话，发一条消息
  5. 访问 https://api.telegram.org/bot<TOKEN>/getUpdates 获取 chat_id

微信推送:
  - Server酱: https://sct.ftqq.com (免费，需微信扫码登录获取 SendKey)
  - pushplus: https://www.pushplus.plus (免费，需获取 token)
"""

import sys
import os
import json
import logging
import requests
from datetime import datetime
from typing import Dict, List, Optional

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
logger = logging.getLogger(__name__)

NOTIFY_CONFIG_PATH = os.path.join(SRC_DIR, 'notify_config.json')

DEFAULT_NOTIFY_CONFIG = {
    "telegram_bot": {
        "enabled": False,
        "bot_token": "",
        "chat_id": "",
        "username": "@Rayzi007",
        "parse_mode": "HTML"
    },
    "wechat_serverchan": {
        "enabled": False,
        "send_key": "",
        "note": "从 https://sct.ftqq.com 获取 SendKey"
    },
    "wechat_pushplus": {
        "enabled": False,
        "token": "",
        "note": "从 https://www.pushplus.plus 获取 token"
    },
    "schedule": {
        "pre_market": "08:30",
        "market": "10:00",
        "post_market": "15:30",
        "enabled": False
    }
}


def load_notify_config() -> Dict:
    """加载推送配置"""
    if os.path.exists(NOTIFY_CONFIG_PATH):
        try:
            with open(NOTIFY_CONFIG_PATH, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            for key in DEFAULT_NOTIFY_CONFIG:
                if key not in cfg:
                    cfg[key] = DEFAULT_NOTIFY_CONFIG[key]
            return cfg
        except:
            pass
    save_notify_config(DEFAULT_NOTIFY_CONFIG)
    return DEFAULT_NOTIFY_CONFIG.copy()


def save_notify_config(cfg: Dict):
    """保存推送配置"""
    with open(NOTIFY_CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ==================== Telegram Bot 推送 ====================

class TelegramBotNotifier:
    """
    Telegram Bot 消息推送
    
    使用 Bot API HTTP 接口，不需要 telethon。
    只需要 bot_token + chat_id 即可推送消息。
    """
    
    BASE_URL = "https://api.telegram.org/bot{token}"
    
    def __init__(self, bot_token: str = "", chat_id: str = ""):
        cfg = load_notify_config().get('telegram_bot', {})
        self.bot_token = bot_token or cfg.get('bot_token', '')
        self.chat_id = chat_id or cfg.get('chat_id', '')
        self.parse_mode = cfg.get('parse_mode', 'HTML')
        self.enabled = cfg.get('enabled', False) and bool(self.bot_token and self.chat_id)
    
    def _api_url(self, method: str) -> str:
        return f"{self.BASE_URL.format(token=self.bot_token)}/{method}"
    
    def send_message(self, text: str, parse_mode: str = None) -> bool:
        """发送文本消息"""
        if not self.enabled:
            logger.info("Telegram Bot 未启用或未配置")
            return False
        
        try:
            resp = requests.post(
                self._api_url("sendMessage"),
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": parse_mode or self.parse_mode,
                    "disable_web_page_preview": True,
                },
                timeout=15
            )
            if resp.status_code == 200 and resp.json().get('ok'):
                logger.info("✅ Telegram 推送成功")
                return True
            else:
                logger.warning(f"❌ Telegram 推送失败: {resp.text[:200]}")
                return False
        except Exception as e:
            logger.error(f"❌ Telegram 推送异常: {e}")
            return False
    
    def get_updates(self) -> List[Dict]:
        """获取最新消息（用于获取 chat_id）"""
        if not self.bot_token:
            return []
        try:
            resp = requests.get(
                self._api_url("getUpdates"),
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json().get('result', [])
        except:
            pass
        return []
    
    def auto_detect_chat_id(self) -> Optional[str]:
        """自动检测 chat_id（需要先和 Bot 发一条消息）"""
        updates = self.get_updates()
        for upd in updates:
            msg = upd.get('message', {})
            chat = msg.get('chat', {})
            chat_id = str(chat.get('id', ''))
            if chat_id:
                return chat_id
        return None
    
    def test_connection(self) -> Dict:
        """测试连接"""
        if not self.bot_token:
            return {'ok': False, 'error': 'bot_token 未设置'}
        
        try:
            resp = requests.get(self._api_url("getMe"), timeout=10)
            if resp.status_code == 200 and resp.json().get('ok'):
                bot_info = resp.json()['result']
                return {
                    'ok': True,
                    'bot_name': bot_info.get('first_name', ''),
                    'bot_username': bot_info.get('username', ''),
                }
            else:
                return {'ok': False, 'error': resp.text[:200]}
        except Exception as e:
            return {'ok': False, 'error': str(e)}


# ==================== 微信推送 - Server酱 ====================

class ServerChanNotifier:
    """
    Server酱微信推送
    
    注册地址: https://sct.ftqq.com
    免费版每天最多5条。
    """
    
    def __init__(self, send_key: str = ""):
        cfg = load_notify_config().get('wechat_serverchan', {})
        self.send_key = send_key or cfg.get('send_key', '')
        self.enabled = cfg.get('enabled', False) and bool(self.send_key)
    
    def send_message(self, title: str, content: str = "") -> bool:
        """推送消息"""
        if not self.enabled:
            logger.info("Server酱未启用或未配置")
            return False
        
        try:
            url = f"https://sctapi.ftqq.com/{self.send_key}.send"
            resp = requests.post(url, json={
                "title": title[:100],
                "desp": content[:32000],
            }, timeout=15)
            
            data = resp.json()
            if data.get('code') == 0:
                logger.info("✅ Server酱推送成功")
                return True
            else:
                logger.warning(f"❌ Server酱推送失败: {data.get('message', '')}")
                return False
        except Exception as e:
            logger.error(f"❌ Server酱推送异常: {e}")
            return False


# ==================== 微信推送 - pushplus ====================

class PushPlusNotifier:
    """
    pushplus 微信推送
    
    注册地址: https://www.pushplus.plus
    免费版每天200条。
    """
    
    def __init__(self, token: str = ""):
        cfg = load_notify_config().get('wechat_pushplus', {})
        self.token = token or cfg.get('token', '')
        self.enabled = cfg.get('enabled', False) and bool(self.token)
    
    def send_message(self, title: str, content: str = "", template: str = "html") -> bool:
        """推送消息"""
        if not self.enabled:
            logger.info("pushplus未启用或未配置")
            return False
        
        try:
            url = "https://www.pushplus.plus/send"
            resp = requests.post(url, json={
                "token": self.token,
                "title": title[:100],
                "content": content[:50000],
                "template": template,
            }, timeout=15)
            
            data = resp.json()
            if data.get('code') == 200:
                logger.info("✅ pushplus推送成功")
                return True
            else:
                logger.warning(f"❌ pushplus推送失败: {data.get('msg', '')}")
                return False
        except Exception as e:
            logger.error(f"❌ pushplus推送异常: {e}")
            return False


# ==================== 统一推送接口 ====================

class Notifier:
    """
    统一消息推送器
    
    同时推送到所有已启用的渠道 (Telegram + 微信)。
    
    用法:
        notifier = Notifier()
        notifier.send("标题", "内容")
        notifier.send_alert("🔥 引爆点预警", "AI算力叙事突变...")
    """
    
    def __init__(self):
        self.telegram = TelegramBotNotifier()
        self.serverchan = ServerChanNotifier()
        self.pushplus = PushPlusNotifier()
    
    @property
    def has_any_channel(self) -> bool:
        """是否有任何可用渠道"""
        return self.telegram.enabled or self.serverchan.enabled or self.pushplus.enabled
    
    def send(self, title: str, content: str = "", level: str = "info") -> Dict:
        """
        发送通知到所有已启用渠道
        
        Args:
            title: 标题
            content: 正文内容 (支持简单 HTML)
            level: 级别 info/warning/critical
            
        Returns:
            {'telegram': bool, 'serverchan': bool, 'pushplus': bool}
        """
        results = {}
        
        level_emoji = {'info': 'ℹ️', 'warning': '⚠️', 'critical': '🔥'}.get(level, '')
        timestamp = datetime.now().strftime('%H:%M:%S')
        
        # Telegram (支持 HTML)
        if self.telegram.enabled:
            tg_text = f"{level_emoji} <b>{title}</b>\n⏰ {timestamp}\n\n{content}"
            results['telegram'] = self.telegram.send_message(tg_text)
        
        # Server酱 (Markdown)
        if self.serverchan.enabled:
            sc_content = f"**{level_emoji} {title}**\n\n{content}\n\n---\n*{timestamp}*"
            results['serverchan'] = self.serverchan.send_message(title, sc_content)
        
        # pushplus (HTML)
        if self.pushplus.enabled:
            pp_content = f"<h3>{level_emoji} {title}</h3><p>{content}</p><hr><small>{timestamp}</small>"
            results['pushplus'] = self.pushplus.send_message(title, pp_content)
        
        return results
    
    def send_alert(self, title: str, content: str) -> Dict:
        """发送预警通知"""
        return self.send(title, content, level="critical")
    
    def send_daily_report(self, report: Dict) -> Dict:
        """发送每日分析报告摘要"""
        title = f"📊 叙事猎人日报 {datetime.now().strftime('%m/%d')}"
        
        lines = []
        
        # 遍历各阶段
        for phase_name, phase_data in report.get('phases', {}).items():
            phase_label = {'pre': '🌅 盘前', 'market': '📈 盘中', 'post': '🌙 盘后'}.get(phase_name, phase_name)
            
            if isinstance(phase_data, dict) and 'modules' in phase_data:
                modules = phase_data['modules']
                ok_count = sum(1 for m in modules.values() if isinstance(m, dict) and m.get('status') == 'ok')
                err_count = sum(1 for m in modules.values() if isinstance(m, dict) and m.get('status') == 'error')
                lines.append(f"\n<b>{phase_label}</b>: {ok_count}✅ {err_count}❌")
                
                # 关键数据
                for mod_name, mod_data in modules.items():
                    if not isinstance(mod_data, dict) or mod_data.get('status') != 'ok':
                        continue
                    
                    if mod_name == 'ignition_monitor':
                        signals = mod_data.get('signals', [])
                        if signals:
                            lines.append(f"  🔥 引爆点: {len(signals)} 个信号")
                            for s in signals[:3]:
                                lines.append(f"    • {s.get('narrative', '?')}: 评分{s.get('score', 0):.0f}")
                    
                    elif mod_name == 'leader_detector':
                        leaders = mod_data.get('top_leaders', [])
                        if leaders:
                            lines.append(f"  🏆 龙头: {len(leaders)} 只")
                            for l in leaders[:3]:
                                lines.append(f"    • {l.get('name', '?')} [{l.get('narrative', '')}] 评分{l.get('score', 0):.0f}")
                    
                    elif mod_name == 'portfolio':
                        pnl = mod_data.get('total_pnl_pct', 0)
                        val = mod_data.get('total_value', 0)
                        alerts = mod_data.get('alerts_count', 0)
                        lines.append(f"  💼 持仓: 总资产¥{val:,.0f} 收益{pnl:+.1f}% 预警{alerts}个")
                    
                    elif mod_name == 'second_wave':
                        candidates = mod_data.get('candidates', [])
                        if candidates:
                            lines.append(f"  🐉 龙回头: {len(candidates)} 个候选")
                            for c in candidates[:3]:
                                lines.append(f"    • {c.get('name', '?')} {c.get('recommendation', '')}")
                    
                    elif mod_name == 'social_media':
                        total = mod_data.get('total_messages', 0)
                        stats = mod_data.get('source_stats', {})
                        lines.append(f"  🌐 社交: {total}条 (TG:{stats.get('telegram', 0)} X:{stats.get('twitter', 0)} RSS:{stats.get('rss', 0)})")
        
        content = '\n'.join(lines)
        return self.send(title, content, level="info")
    
    def send_ignition_alerts(self, signals: list) -> Dict:
        """发送引爆点预警"""
        if not signals:
            return {}
        
        critical = [s for s in signals if hasattr(s, 'severity') and s.severity == 'critical']
        warnings = [s for s in signals if hasattr(s, 'severity') and s.severity == 'warning']
        
        if not critical and not warnings:
            return {}
        
        title = f"🔥 引爆点预警 {len(critical)}严重 {len(warnings)}警告"
        
        lines = []
        for s in (critical + warnings)[:5]:
            icon = '🔴' if s.severity == 'critical' else '🟠'
            lines.append(f"{icon} <b>{s.narrative}</b> 评分{s.score:.0f}")
            lines.append(f"  触发: {s.trigger_detail}")
            if s.related_stocks:
                lines.append(f"  标的: {', '.join(s.related_stocks[:3])}")
            lines.append("")
        
        content = '\n'.join(lines)
        return self.send(title, content, level="critical")
    
    def send_risk_alerts(self, alerts: list) -> Dict:
        """发送风控预警"""
        if not alerts:
            return {}
        
        title = f"⚠️ 风控预警 {len(alerts)} 个"
        lines = []
        for a in alerts[:5]:
            lines.append(f"• <b>{a.get('name', '?')}</b>: {a.get('reason', '')}")
        
        content = '\n'.join(lines)
        return self.send(title, content, level="warning")
    
    def get_status(self) -> Dict:
        """获取各渠道状态"""
        return {
            'telegram': {
                'enabled': self.telegram.enabled,
                'configured': bool(self.telegram.bot_token and self.telegram.chat_id),
                'bot_token_set': bool(self.telegram.bot_token),
                'chat_id_set': bool(self.telegram.chat_id),
            },
            'serverchan': {
                'enabled': self.serverchan.enabled,
                'configured': bool(self.serverchan.send_key),
            },
            'pushplus': {
                'enabled': self.pushplus.enabled,
                'configured': bool(self.pushplus.token),
            }
        }


# ==================== Windows 定时任务 ====================

def create_windows_scheduled_tasks():
    """
    创建 Windows 定时任务
    
    创建3个计划任务:
    - 叙事猎人-盘前 (08:30)
    - 叙事猎人-盘中 (10:00)  
    - 叙事猎人-盘后 (15:30)
    """
    import subprocess
    
    python_exe = sys.executable
    script_path = os.path.join(SRC_DIR, 'daily_runner.py')
    
    cfg = load_notify_config()
    schedule = cfg.get('schedule', {})
    
    tasks = [
        {
            'name': '叙事猎人-盘前',
            'time': schedule.get('pre_market', '08:30'),
            'args': f'"{python_exe}" "{script_path}" --mode pre',
        },
        {
            'name': '叙事猎人-盘中',
            'time': schedule.get('market', '10:00'),
            'args': f'"{python_exe}" "{script_path}" --mode market',
        },
        {
            'name': '叙事猎人-盘后',
            'time': schedule.get('post_market', '15:30'),
            'args': f'"{python_exe}" "{script_path}" --mode post',
        },
    ]
    
    results = []
    for task in tasks:
        cmd = (
            f'schtasks /Create /TN "{task["name"]}" '
            f'/TR "{task["args"]}" '
            f'/SC DAILY /ST {task["time"]} '
            f'/F'  # 强制覆盖
        )
        
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8')
            success = result.returncode == 0
            results.append({
                'task': task['name'],
                'time': task['time'],
                'success': success,
                'output': result.stdout or result.stderr,
            })
        except Exception as e:
            results.append({
                'task': task['name'],
                'time': task['time'],
                'success': False,
                'output': str(e),
            })
    
    return results


def remove_windows_scheduled_tasks():
    """移除叙事猎人定时任务"""
    import subprocess
    
    names = ['叙事猎人-盘前', '叙事猎人-盘中', '叙事猎人-盘后']
    results = []
    for name in names:
        try:
            result = subprocess.run(
                f'schtasks /Delete /TN "{name}" /F',
                shell=True, capture_output=True, text=True, encoding='utf-8'
            )
            results.append({'task': name, 'success': result.returncode == 0})
        except Exception as e:
            results.append({'task': name, 'success': False, 'error': str(e)})
    
    return results


# ==================== CLI 测试 ====================

def test_notifier():
    """测试推送"""
    print("=" * 50)
    print("消息推送测试")
    print("=" * 50)
    
    notifier = Notifier()
    status = notifier.get_status()
    
    print("\n渠道状态:")
    for ch, info in status.items():
        enabled = "🟢" if info.get('enabled') else "🔴"
        configured = "已配置" if info.get('configured') else "未配置"
        print(f"  {enabled} {ch}: {configured}")
    
    if notifier.has_any_channel:
        print("\n发送测试消息...")
        results = notifier.send(
            "🧪 测试消息",
            "叙事猎人推送功能测试\n如果你收到这条消息，说明配置成功！",
            level="info"
        )
        print(f"结果: {results}")
    else:
        print("\n⚠️ 没有已启用的推送渠道")
        print("请编辑 src/notify_config.json 配置推送渠道")


if __name__ == "__main__":
    test_notifier()
