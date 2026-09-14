from DrissionPage import Chromium, ChromiumOptions
import time

opt = ChromiumOptions()
opt.auto_port()
browser = Chromium(opt)
page = browser.latest_tab

page.get('https://dashboard.webshare.io/proxy/list')
time.sleep(3)

# Cari elemen tabel proxy
rows = page.eles('tag:tr')
print("Total rows found:", len(rows))
for r in rows[:5]:
    print("Row text:", r.text.replace('\n', ' | '))

# Coba ambil link Download
download_btn = page.ele('text:Download') or page.ele('@aria-label=Download')
print("Download button found:", bool(download_btn))

browser.quit()
