import json
from DrissionPage import Chromium, ChromiumOptions

opt = ChromiumOptions()
opt.auto_port()
browser = Chromium(opt)
page = browser.latest_tab

# Check where Webshare stores auth token / session in dashboard
page.get('https://dashboard.webshare.io/proxy/list')
cookies = page.cookies()
print("Cookies count:", len(cookies))
for c in cookies:
    if 'token' in c['name'].lower() or 'auth' in c['name'].lower() or 'session' in c['name'].lower():
        print("Cookie match:", c['name'], c['value'][:15])

browser.quit()
