import glob, os, sys
from DrissionPage import Chromium
sys.stdout.reconfigure(encoding='utf-8')

dirs = glob.glob(r'C:\Users\luthf\AppData\Local\Temp\DrissionPage\autoPortData\*')
dirs.sort(key=os.path.getmtime, reverse=True)
print('Recent autoPort dirs:', [os.path.basename(d) for d in dirs[:5]])
for d in dirs[:5]:
    port_str = os.path.basename(d)
    if port_str.isdigit():
        try:
            browser = Chromium(int(port_str))
            tab = browser.latest_tab
            print('Port:', port_str, 'URL:', tab.url, 'Title:', tab.title)
            text = tab.run_js("return document.body ? document.body.innerText : ''")
            print('Page Text:\n', text[:600])
            cookies = tab.cookies(all_domains=True, all_info=True)
            print('Cookies:', [c.get('name') for c in cookies if isinstance(c, dict)])
            break
        except Exception as e:
            print(f'Port {port_str} error: {e}')
