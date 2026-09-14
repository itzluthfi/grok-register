import glob, os, sys
from DrissionPage import Chromium
sys.stdout.reconfigure(encoding='utf-8')

dirs = glob.glob(r'C:\Users\luthf\AppData\Local\Temp\DrissionPage\autoPortData\*')
dirs.sort(key=os.path.getmtime, reverse=True)
for d in dirs[:5]:
    port_str = os.path.basename(d)
    if port_str.isdigit():
        try:
            b = Chromium(int(port_str))
            for tab in b.get_tabs():
                if 'accounts.x.ai' in tab.url:
                    print(f'Port {port_str} Tab URL: {tab.url}')
                    js = """
                    const input = document.querySelector('input[name="cf-turnstile-response"]');
                    const iframe = document.querySelector('iframe');
                    const allIframes = Array.from(document.querySelectorAll('iframe')).map(f => ({src: f.src, title: f.title}));
                    const widget = document.querySelector('div.cf-turnstile, [data-sitekey]');
                    const token = (input && input.value) || (window.turnstile && window.turnstile.getResponse && window.turnstile.getResponse()) || '';
                    return JSON.stringify({input: !!input, iframe: !!iframe, allIframes, widget: !!widget, token});
                    """
                    print('DOM Check:', tab.run_js(js))
        except Exception:
            pass
