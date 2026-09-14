import datetime
import json
import random
import re
import sqlite3
import string
import sys
import time
import requests
from DrissionPage import Chromium, ChromiumOptions

ROUTER_DB = r'd:\FREELANCE\9router-mibp-version\data\db\data.sqlite'
PROXIES_TXT = r'd:\FREELANCE\grok-register\proxies.txt'

def sync_to_9router(proxy_list):
    try:
        conn = sqlite3.connect(ROUTER_DB)
        cur = conn.cursor()
        now = datetime.datetime.utcnow().isoformat() + 'Z'
        cur.execute('SELECT data FROM proxyPools')
        existing_urls = set()
        for r in cur.fetchall():
            try:
                d = json.loads(r[0])
                existing_urls.add(d.get('proxyUrl'))
            except:
                pass

        added = 0
        import uuid
        for p in proxy_list:
            if p in existing_urls:
                continue
            m = re.match(r'http://([^:]+):([^@]+)@([^:]+):(\d+)', p)
            if m:
                u, pw, host, port = m.groups()
                p_id = str(uuid.uuid4())
                data_json = json.dumps({
                    'name': f'Webshare ({host}:{port})',
                    'proxyUrl': p,
                    'noProxy': '',
                    'type': 'http',
                    'strictProxy': False,
                    'lastTestedAt': None,
                    'lastError': None
                })
                cur.execute('INSERT INTO proxyPools (id, isActive, testStatus, data, createdAt, updatedAt) VALUES (?, 1, "unknown", ?, ?, ?)',
                            (p_id, data_json, now, now))
                existing_urls.add(p)
                added += 1
        conn.commit()
        conn.close()
        print(f'[9Router] +{added} Proxy baru berhasil disinkronkan ke 9Router!', flush=True)
    except Exception as e:
        print(f'[9Router] Gagal sinkron: {e}', flush=True)

def append_to_proxies_txt(new_proxies):
    existing = set()
    try:
        with open(PROXIES_TXT, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    existing.add(line.strip())
    except:
        pass
    
    added = 0
    with open(PROXIES_TXT, 'a', encoding='utf-8') as f:
        for p in new_proxies:
            if p not in existing:
                f.write(p + '\n')
                existing.add(p)
                added += 1
    print(f'[MBG GROK] +{added} Proxy baru ditambahkan ke proxies.txt (Total aktif: {len(existing)})', flush=True)

def live_run():
    print('='*60, flush=True)
    print('  [ANTIGRAVITY LIVE SESSION] WEBSHARE PROXY HUNTER', flush=True)
    print('='*60, flush=True)

    user_rnd = 'ws' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    email = f'{user_rnd}@niceground.shop'
    password = 'Passw0rd!' + ''.join(random.choices(string.ascii_letters + string.digits, k=6)) + '@#'

    print(f'[*] Email disiapkan   : {email}', flush=True)
    print(f'[*] Password disiapkan: {password}', flush=True)
    print('[*] Meluncurkan browser Chrome...', flush=True)

    opt = ChromiumOptions()
    opt.auto_port()
    browser = Chromium(opt)
    page = browser.latest_tab

    try:
        page.get('https://proxy.webshare.io/register')
        time.sleep(3)

        # Isi form pendaftaran
        try:
            page.run_js(f'''
                const e = document.querySelector("input[name='email'], input[type='email']");
                if (e) {{ e.value = "{email}"; e.dispatchEvent(new Event('input', {{bubbles: true}})); }}
                const p = document.querySelector("input[name='password'], input[type='password']");
                if (p) {{ p.value = "{password}"; p.dispatchEvent(new Event('input', {{bubbles: true}})); }}
                const c = document.querySelector("input[name='tos_accepted']");
                if (c && !c.checked) {{ c.click(); }}
            ''')
            print('[OK] Email, password, & ToS terisi otomatis.', flush=True)
        except Exception as exc:
            print(f'[Debug] Form input: {exc}', flush=True)

        print('\n' + '#'*60, flush=True)
        print('>> [TUGAS ANDA]: Buka jendela Chrome yang baru muncul,', flush=True)
        print('   centang kotak reCAPTCHA lalu klik tombol Sign Up!', flush=True)
        print('#'*60 + '\n', flush=True)

        logged_in = False
        last_reported_url = ''
        for sec in range(1, 150):
            url = page.url or ''
            if url != last_reported_url:
                print(f'[*] [Status {sec*2}s] URL saat ini: {url}', flush=True)
                last_reported_url = url
            
            # Cek apakah sudah tembus ke dashboard
            if 'register' not in url and ('dashboard.webshare.io' in url or 'proxy' in url):
                logged_in = True
                print('\n[SUKSES] Selamat! Anda sudah lolos registrasi & masuk Dashboard!', flush=True)
                break
            time.sleep(2)

        if not logged_in:
            print('\n[!] Waktu tunggu habis (300 detik).', flush=True)
            return

        # Ambil proxy
        print('[*] Mengarahkan ke halaman Proxy List...', flush=True)
        if 'proxy/list' not in (page.url or ''):
            page.get('https://dashboard.webshare.io/proxy/list')
        time.sleep(6)

        api_token = ''
        for c in page.cookies():
            if c['name'] == 'token':
                api_token = c['value']
                break

        proxies = []
        if api_token:
            print(f'[*] Token autentikasi Webshare terbaca: {api_token[:10]}...', flush=True)
            r = requests.get(
                'https://proxy.webshare.io/api/v2/proxy/list/',
                params={'mode': 'direct', 'page': 1, 'page_size': 25},
                headers={'Authorization': f'Token {api_token}'},
                timeout=15
            )
            if r.status_code == 200:
                for item in r.json().get('results', []):
                    u = item.get('username')
                    pw = item.get('password')
                    h = item.get('proxy_address')
                    p = item.get('port')
                    if u and pw and h and p:
                        proxies.append(f'http://{u}:{pw}@{h}:{p}')

        if proxies:
            print(f'\n[HASIL] Berhasil mengekstrak {len(proxies)} PROXY SEGAR!', flush=True)
            for px in proxies:
                print('   ->', px, flush=True)
            append_to_proxies_txt(proxies)
            sync_to_9router(proxies)
        else:
            print('[!] Belum dapat mengekstrak otomatis via token.', flush=True)

    finally:
        print('[*] Sesi selesai. Menutup browser...', flush=True)
        time.sleep(2)
        browser.quit()

if __name__ == '__main__':
    live_run()
