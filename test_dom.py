import sys
from DrissionPage import Chromium
sys.stdout.reconfigure(encoding='utf-8')

b = Chromium()
for tab in b.get_tabs():
    if 'accounts.x.ai' in tab.url:
        print('Tab URL:', tab.url)
        js = """
        const input = document.querySelector('input[name="cf-turnstile-response"]');
        const iframe = document.querySelector('iframe');
        const allIframes = Array.from(document.querySelectorAll('iframe')).map(f => ({src: f.src, title: f.title}));
        const widget = document.querySelector('div.cf-turnstile, [data-sitekey]');
        const token = (input && input.value) || (window.turnstile && window.turnstile.getResponse && window.turnstile.getResponse()) || '';
        return JSON.stringify({input: !!input, iframe: !!iframe, allIframes, widget: !!widget, token});
        """
        print('DOM Check:', tab.run_js(js))
