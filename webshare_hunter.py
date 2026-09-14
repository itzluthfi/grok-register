import datetime
import json
import random
import re
import sqlite3
import string
import sys
import time
import uuid
import requests
from DrissionPage import Chromium, ChromiumOptions

ROUTER_DB = r'd:\FREELANCE\9router-mibp-version\data\db\data.sqlite'
PROXIES_TXT = r'd:\FREELANCE\grok-register\proxies.txt'

def sync_to_9router(proxy_list):
    try:
        conn = sqlite3.connect(ROUTER_DB)
        cur = conn.cursor()
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        cur.execute('SELECT data FROM proxyPools')
        existing_urls = set()
        for r in cur.fetchall():
            try:
                d = json.loads(r[0])
                existing_urls.add(d.get('proxyUrl'))
            except:
                pass

        added = 0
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
        print(f'[+] {added} Proxy baru berhasil disinkronkan ke 9Router!')
    except Exception as e:
        print(f'[!] Gagal sinkron ke 9Router: {e}')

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
    print(f'[+] {added} Proxy baru berhasil ditambahkan ke proxies.txt (Total aktif: {len(existing)})')

def hunt_single(index, total):
    print('\n' + '='*60)
    print(f'     WEBSHARE PROXY HUNTER — AKUN [{index}/{total}]')
    print('='*60)

    user_rnd = 'ws' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    email = f'{user_rnd}@niceground.shop'
    password = 'Passw0rd!' + ''.join(random.choices(string.ascii_letters + string.digits, k=6)) + '@#'

    print(f'[*] Email yang disiapkan   : {email}')
    print(f'[*] Password yang disiapkan: {password}')
    print('[*] Meluncurkan browser Chrome...')

    opt = ChromiumOptions()
    opt.auto_port()
    browser = Chromium(opt)
    page = browser.latest_tab

    try:
        page.get('https://proxy.webshare.io/register')
        time.sleep(3)

        # 1. Isi Email & Password
        try:
            email_box = page.ele('@name=email') or page.ele('@type=email')
            if email_box:
                email_box.click()
                email_box.clear()
                email_box.input(email)
                time.sleep(0.3)

            pass_box = page.ele('@name=password') or page.ele('@type=password')
            if pass_box:
                pass_box.click()
                pass_box.clear()
                pass_box.input(password)
                time.sleep(0.3)

            # 2. Centang Checkbox Terms of Service via klik elemen / JavaScript trigger
            checked = page.run_js('''
                const chk = document.querySelector("input[type='checkbox'], input.PrivateSwitchBase-input");
                if (chk) {
                    if (!chk.checked) { chk.click(); }
                    return true;
                }
                return false;
            ''')
            if checked:
                print('[*] Terms of Service BERHASIL DICENTANG otomatis!')
            else:
                # Fallback DrissionPage click
                chk_ele = page.ele('tag:input@type=checkbox')
                if chk_ele:
                    chk_ele.click()
                    print('[*] Terms of Service dicentang via fallback ele.')
        except Exception as e:
            print(f'[Debug] Input elemen: {e}')

        print('\n' + '#'*60)
        print(f'👉 [AKUN {index}/{total}] SILAKAN KLIK "Sign Up With Email" DI CHROME!')
        print('   (Selesaikan reCAPTCHA jika kotak captcha muncul)')
        print('#'*60)

        # Tunggu sampai berhasil masuk ke dashboard
        logged_in = False
        start_time = time.time()
        while time.time() - start_time < 180:
            url = page.url or ''
            if 'register' not in url and 'dashboard.webshare.io' in url:
                logged_in = True
                print('\n[+] Konfirmasi: Berhasil masuk ke dalam Dashboard!')
                break
            time.sleep(2)

        if not logged_in:
            print(f'[!] Akun {index} dilewati (belum login / waktu habis).')
            return []

        # Setelah masuk ke dashboard, pastikan masuk ke halaman proxy list
        print('[*] Menuju halaman Proxy List...')
        time.sleep(3)
        
        # Coba klik tombol View My Proxy List jika ada
        try:
            btn_view = page.ele('text:View My Proxy List') or page.ele('text:Proxy List')
            if btn_view:
                btn_view.click()
                time.sleep(3)
        except Exception:
            pass

        if 'proxy/list' not in (page.url or ''):
            page.get('https://dashboard.webshare.io/proxy/list')
            time.sleep(4)

        print('[*] Halaman Proxy List terbuka. Mencoba mengambil proxy...')

        proxies = []

        # 1. Coba ambil Token API Webshare dari cookie / local storage / session storage
        api_token = ''
        try:
            for c in page.cookies():
                if c.get('name') in ('token', 'api_token', 'sessionid', 'jwt') and len(c.get('value', '')) > 20:
                    api_token = c['value']
                    break
        except Exception:
            pass

        if not api_token:
            api_token = page.run_js('''
                return localStorage.getItem('token') || 
                       sessionStorage.getItem('token') || 
                       localStorage.getItem('api_token') || 
                       localStorage.getItem('access_token') || '';
            ''')

        if api_token:
            print('[*] Mendapatkan auth token Webshare. Mengunduh via API v2...')
            try:
                r = requests.get(
                    'https://proxy.webshare.io/api/v2/proxy/list/',
                    params={'mode': 'direct', 'page': 1, 'page_size': 25},
                    headers={'Authorization': f'Token {api_token}'},
                    timeout=15
                )
                if r.status_code == 200:
                    results = r.json().get('results', [])
                    for item in results:
                        u = item.get('username')
                        pw = item.get('password')
                        h = item.get('proxy_address')
                        p = item.get('port')
                        if u and pw and h and p:
                            proxies.append(f'http://{u}:{pw}@{h}:{p}')
                    if proxies:
                        print(f'[+] Berhasil mengambil {len(proxies)} proxy via Webshare API!')
            except Exception as e:
                print(f'[Debug] API request error: {e}')

        # 1. Ekstrak langsung dari tabel yang terlihat di layar
        print('[*] Mengekstrak proxy langsung dari tabel di browser...')
        for _ in range(5):
            js_extract = r'''
            const out = [];
            const rows = Array.from(document.querySelectorAll('tr'));
            for (const r of rows) {
                const cells = Array.from(r.querySelectorAll('td, th')).map(c => c.innerText.trim());
                if (cells.length >= 5) {
                    const ip = cells[1];
                    const port = cells[2];
                    const user = cells[3];
                    const pass = cells[4];
                    if (ip && port && user && pass && ip.match(/^\d+\.\d+\.\d+\.\d+$/) && port.match(/^\d+$/)) {
                        out.push(`http://${user}:${pass}@${ip}:${port}`);
                    }
                }
            }
            return out;
            '''
            extracted = page.run_js(js_extract)
            if extracted and isinstance(extracted, list) and len(extracted) > 0:
                proxies = extracted
                print(f'[+] SUKSES! Berhasil mengekstrak {len(proxies)} proxy langsung dari tabel!')
                break
            time.sleep(2)

        # 2. Jika belum dapat dari tabel, klik tombol Download untuk memicu Modal
        if not proxies:
            print('[*] Mencoba membuka modal Download...')
            try:
                btn_download = page.ele('text:Download') or page.ele('tag:button@@text():Download')
                if btn_download:
                    btn_download.click()
                    time.sleep(2)
            except Exception:
                pass

            # Ambil download link dari modal input (misal: https://proxy.webshare.io/api/v2/proxy/list/download/...)
            dl_url = page.run_js(r'''
                const input = document.querySelector('input[value*="proxy/list/download"]');
                if (input) return input.value;
                const anyInput = Array.from(document.querySelectorAll('input')).find(i => i.value && i.value.includes('/download/'));
                return anyInput ? anyInput.value : '';
            ''')

            if not dl_url:
                dl_input = page.ele('@value*=/download/')
                if dl_input:
                    dl_url = dl_input.value

            if dl_url:
                print(f'[*] Menemukan Download Link API: {dl_url}')
                try:
                    r = requests.get(dl_url, timeout=15)
                    if r.status_code == 200 and r.text.strip():
                        # Parse baris text proxy: ip:port:username:password atau format webshare
                        for line in r.text.strip().splitlines():
                            parts = line.strip().split(':')
                            if len(parts) == 4:
                                # webshare direct download format biasanya: ip:port:username:password
                                ip, port, u, pw = parts
                                proxies.append(f'http://{u}:{pw}@{ip}:{port}')
                        if proxies:
                            print(f'[+] SUKSES! Berhasil mengunduh {len(proxies)} proxy dari Download Link!')
                except Exception as e:
                    print(f'[Debug] Error unduh download link: {e}')

            # Alternatif: klik tombol hijau "Download Proxy List" di modal
            if not proxies:
                try:
                    btn_confirm = page.ele('text:Download Proxy List')
                    if btn_confirm:
                        btn_confirm.click()
                        time.sleep(2)
                except Exception:
                    pass

        # 3. Fallback: via Token API
        if not proxies and api_token:
            print('[*] Mencoba unduh via Webshare API token...')
            try:
                r = requests.get(
                    'https://proxy.webshare.io/api/v2/proxy/list/',
                    params={'mode': 'direct', 'page': 1, 'page_size': 25},
                    headers={'Authorization': f'Token {api_token}'},
                    timeout=15
                )
                if r.status_code == 200:
                    results = r.json().get('results', [])
                    for item in results:
                        u = item.get('username')
                        pw = item.get('password')
                        h = item.get('proxy_address')
                        p = item.get('port')
                        if u and pw and h and p:
                            proxies.append(f'http://{u}:{pw}@{h}:{p}')
                    if proxies:
                        print(f'[+] Berhasil mengambil {len(proxies)} proxy via Webshare API!')
            except Exception as e:
                print(f'[Debug] API request error: {e}')

        if not proxies:
            print('[!] Belum otomatis terambil. Browser TIDAK AKAN ditutup langsung agar Anda bisa mengecek layar!')
            print('[*] Memberikan waktu 25 detik sebelum browser ditutup...')
            time.sleep(25)
        else:
            time.sleep(2)

        return proxies

    finally:
        try:
            browser.quit()
        except:
            pass

def main():
    total = 1
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        total = int(sys.argv[1])
    else:
        print('='*60)
        print('     WEBSHARE MULTI-ACCOUNT PROXY HUNTER')
        print('='*60)
        try:
            inp = input('Berapa akun Webshare yang ingin dibuat? (Default: 1): ').strip()
            if inp.isdigit() and int(inp) > 0:
                total = int(inp)
        except (KeyboardInterrupt, EOFError):
            print('\n[!] Dibatalkan.')
            return

    print(f'\n[*] Target Pembuatan: {total} Akun Webshare (Potensi {total * 10} Proxy)')

    all_gathered = []
    for i in range(1, total + 1):
        proxies = hunt_single(i, total)
        if proxies:
            print(f'\n[+] Akun {i}/{total} BERHASIL menghasilkan {len(proxies)} proxy!')
            append_to_proxies_txt(proxies)
            sync_to_9router(proxies)
            all_gathered.extend(proxies)
        else:
            print(f'[-] Akun {i}/{total} belum berhasil terekstrak otomatis.')

        if i < total:
            print('[*] Istirahat 3 detik sebelum akun berikutnya...')
            time.sleep(3)

    print('\n' + '='*60)
    print(f'[*] SELESAI! Total {len(all_gathered)} proxy baru terkumpul.')
    print('='*60)

if __name__ == '__main__':
    main()
