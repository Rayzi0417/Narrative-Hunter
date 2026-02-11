"""
网络配置模块 v7 - 终极版
- 设置代理环境变量让 HuggingFace/OpenAI 可以访问
- 国内财经站点：禁用 SSL 验证（解决 Clash 证书问题）
"""

import os
import warnings

# ==================== 设置代理环境变量 ====================
# Clash 代理地址
PROXY_URL = "http://127.0.0.1:7897"

os.environ['HTTP_PROXY'] = PROXY_URL
os.environ['HTTPS_PROXY'] = PROXY_URL
os.environ['http_proxy'] = PROXY_URL
os.environ['https_proxy'] = PROXY_URL

# 国内站点不走代理（直连）
NO_PROXY_DOMAINS = (
    "eastmoney.com,push2.eastmoney.com,push2his.eastmoney.com,"
    "sina.com,sina.com.cn,sinaimg.cn,"
    "10jqka.com.cn,hexun.com,cninfo.com.cn,"
    "xueqiu.com,cls.cn,futunn.com,"
    "baidu.com,index.baidu.com,miao.baidu.com,"
    "*.eastmoney.com,*.sina.com,*.sina.com.cn,*.baidu.com"
)
os.environ['NO_PROXY'] = NO_PROXY_DOMAINS
os.environ['no_proxy'] = NO_PROXY_DOMAINS

# ==================== HuggingFace 离线模式 ====================
# 如果模型已缓存，使用离线模式避免网络请求
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

# ==================== 禁用警告 ====================
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore', message='Unverified HTTPS request')

# ==================== Patch requests ====================
# 对国内财经网站禁用 SSL 验证

import requests
from requests.adapters import HTTPAdapter

# 需要禁用 SSL 验证的域名
CHINA_DOMAINS = [
    'eastmoney.com', 'push2.eastmoney.com',
    'sina.com', 'sina.com.cn', 'sinaimg.cn',
    '10jqka.com.cn',  # 同花顺
    'hexun.com',
    'cninfo.com.cn',
    'xueqiu.com',  # 雪球
    'cls.cn',  # 财联社
    'futunn.com',  # 富途
    'baidu.com', 'index.baidu.com', 'miao.baidu.com',  # 百度指数
]

def _is_china_domain(url):
    """检查是否是国内财经网站"""
    for domain in CHINA_DOMAINS:
        if domain in url:
            return True
    return False

_original_adapter_send = HTTPAdapter.send

def _patched_adapter_send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
    """智能 SSL 验证和代理：国内站点直连且禁用SSL验证，国外站点走代理"""
    url = str(request.url) if hasattr(request, 'url') else ''
    
    if _is_china_domain(url):
        # 国内站点：禁用 SSL 验证，不走代理（直连更稳定）
        return _original_adapter_send(self, request, stream=stream, timeout=timeout, 
                                       verify=False, cert=cert, proxies={})
    else:
        # 国外站点：保持原设置
        return _original_adapter_send(self, request, stream=stream, timeout=timeout, 
                                       verify=verify, cert=cert, proxies=proxies)

HTTPAdapter.send = _patched_adapter_send

# 配置加载完成（静默）

# ==================== 辅助函数 ====================

def get_session_direct():
    """获取直连 Session（用于国内站点，绕过代理）"""
    session = requests.Session()
    session.trust_env = False
    session.proxies = {}
    session.verify = False
    return session

def get_session_with_proxy():
    """获取代理 Session（用于外网）"""
    session = requests.Session()
    session.proxies = {'http': PROXY_URL, 'https': PROXY_URL}
    return session
