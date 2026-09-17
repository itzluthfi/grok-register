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
                    const btns = Array.from(document.querySelectorAll('button')).map(b => ({
                        text: b.innerText,
                        disabled: b.disabled,
                        ariaDisabled: b.getAttribute('aria-disabled'),
                        type: b.type
                    }));
                    const inputs = Array.from(document.querySelectorAll('input')).map(i => ({
                        name: i.name,
                        type: i.type,
                        val: i.value ? i.value.slice(0, 15) : '',
                        checked: i.checked
                    }));
                    return JSON.stringify({btns, inputs});
                    """
                    print('DOM Details:', tab.run_js(js))
        except Exception:
            pass
