import time
from DrissionPage import Chromium

b = Chromium(39087)
tab = b.latest_tab

# Enable CDP Network domain
tab.run_cdp('Network.enable')
requests = []

def on_request(params):
    req = params.get('request', {})
    url = req.get('url', '')
    if 'x.ai' in url or 'grok' in url:
        requests.append((req.get('method'), url, req.get('postData', '')))

# Click submit via CDP
btn = tab.ele('@type=submit')
print('Clicking button:', btn.text if btn else 'not found')
if btn:
    btn.click()

time.sleep(4)
print('Current URL:', tab.url)
print('Page Title:', tab.title)

# Check if there is an error element on the page
errors = tab.run_js("""
    return Array.from(document.querySelectorAll('*')).filter(el => {
        const style = window.getComputedStyle(el);
        const color = style.color;
        // Red color often indicates validation error (rgb(239, 68, 68), rgb(220, 38, 38), etc.)
        const isRed = color.includes('239,') || color.includes('220,') || color.includes('255, 0,') || color.includes('red');
        return isRed && el.innerText && el.innerText.length < 100;
    }).map(el => el.innerText);
""")
print('Red/Error elements:', errors)
