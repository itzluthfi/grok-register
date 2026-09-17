import time
from DrissionPage import Chromium

b = Chromium(36131)
tab = b.latest_tab
print('Current URL:', tab.url)
res = tab.run_js("""
    const btns = Array.from(document.querySelectorAll('button[type="submit"], button'));
    const btn = btns.find(b => (b.innerText || '').toLowerCase().includes('complete sign up'));
    if (btn) {
        btn.focus();
        btn.click();
        return 'clicked: ' + btn.innerText;
    }
    return 'not-found';
""")
print('Click result:', res)
for i in range(10):
    time.sleep(1)
    cookies = tab.cookies(all_domains=True, all_info=True) or []
    sso = [c for c in cookies if isinstance(c, dict) and c.get('name') in ('sso', 'sso-rw', '__Secure-next-auth.session-token')]
    if sso:
        print('SUCCESS! SSO Cookie found:', sso[0]['name'], '=', sso[0]['value'][:20] + '...')
        break
    print(f'Waiting sso... {i+1}s | URL: {tab.url}')
