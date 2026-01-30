import network_config
import requests

s = network_config.get_session_direct()
s.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})

nodes = ['', '29', '79', '91']
for node in nodes:
    prefix = f"{node}." if node else ""
    url = f'https://{prefix}push2.eastmoney.com/'
    try:
        r = s.get(url, timeout=5)
        print(f'{node or "main"}: OK ({r.status_code})')
    except Exception as e:
        print(f'{node or "main"}: FAIL - {type(e).__name__}')
