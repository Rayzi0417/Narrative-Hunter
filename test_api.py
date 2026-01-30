import network_config
import requests
import urllib.request
import urllib.parse

# 方法 1: 使用 urllib 直接请求
print("=== 方法 1: urllib 直接请求 ===")
url = 'https://79.push2.eastmoney.com/api/qt/clist/get'
params = {
    'pn': '1',
    'pz': '5',
    'fs': 'm:90+t:3+f:!50',
    'fields': 'f12,f14,f3'
}
full_url = url + '?' + urllib.parse.urlencode(params)
print(f"URL: {full_url}")

try:
    # 创建无代理的 opener
    proxy_handler = urllib.request.ProxyHandler({})
    opener = urllib.request.build_opener(proxy_handler)
    
    req = urllib.request.Request(full_url)
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)')
    
    with opener.open(req, timeout=15) as response:
        print(f"Status: {response.status}")
        data = response.read()
        print(f"Response: {data[:500]}")
except Exception as e:
    print(f"FAIL: {type(e).__name__}: {e}")

# 方法 2: 使用 requests 但不带 params
print("\n=== 方法 2: requests 完整 URL ===")
try:
    s = network_config.get_session_direct()
    s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
    r = s.get(full_url, timeout=15)
    print(f"Status: {r.status_code}")
    print(f"Response: {r.text[:500]}")
except Exception as e:
    print(f"FAIL: {type(e).__name__}: {e}")
