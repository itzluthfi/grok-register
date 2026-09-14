import glob, os, sys
from DrissionPage import Chromium
sys.stdout.reconfigure(encoding='utf-8')

dirs = glob.glob(r'C:\Users\luthf\AppData\Local\Temp\DrissionPage\autoPortData\*')
dirs.sort(key=os.path.getmtime, reverse=True)
for d in dirs[:5]:
    port_str = os.path.basename(d)
    if port_str.isdigit():
        try:
            browser = Chromium(int(port_str))
            for i, tab in enumerate(browser.get_tabs()):
                print(f'Port {port_str} Tab {i}: URL={tab.url}, Title={tab.title}')
                text = tab.run_js("return document.body ? document.body.innerText : ''")
                print(f'Text preview: {text[:200].strip()}')
        except Exception as e:
            pass
