import sys
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests

with open('proxies.txt', 'r', encoding='utf-8') as f:
    proxies = [line.strip() for line in f if line.strip()]

print(f"Total input proxies: {len(proxies)}", flush=True)

def check_proxy(p):
    host = p.split('@')[1] if '@' in p else p
    try:
        r = requests.get('https://api.duckmail.sbs/domains', proxies={'all': p}, timeout=5)
        if r.status_code == 200:
            print(f"[OK] {host}", flush=True)
            return p
        else:
            print(f"[HTTP {r.status_code}] {host}", flush=True)
            return None
    except Exception as e:
        err_msg = str(e)
        if '402' in err_msg:
            print(f"[402 Limit] {host}", flush=True)
        else:
            print(f"[Fail] {host}", flush=True)
        return None

working = []
with ThreadPoolExecutor(max_workers=10) as executor:
    results = executor.map(check_proxy, proxies)
    for res in results:
        if res:
            working.append(res)

print(f"\nFinal working: {len(working)} / {len(proxies)}", flush=True)
if working:
    with open('proxies.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(working) + '\n')
    print("Updated proxies.txt!", flush=True)

    # Sinkronisasi penghapusan ke 9Router DB
    import sqlite3, json
    from pathlib import Path
    router_db = Path(r"d:\FREELANCE\9router-mibp-version\data\db\data.sqlite")
    if router_db.exists():
        try:
            conn = sqlite3.connect(router_db)
            cur = conn.cursor()
            cur.execute("SELECT id, data FROM proxyPools")
            working_set = set(working)
            deleted = 0
            for row_id, raw_data in cur.fetchall():
                try:
                    d = json.loads(raw_data)
                    p_url = d.get("proxyUrl")
                    if p_url and p_url not in working_set:
                        cur.execute("DELETE FROM proxyPools WHERE id = ?", (row_id,))
                        deleted += 1
                except Exception:
                    pass
            conn.commit()
            conn.close()
            if deleted > 0:
                print(f"[OK] 9Router Database: {deleted} proxy mati/limit kuota berhasil dihapus juga.", flush=True)
        except Exception as err:
            print(f"[!] Gagal sinkron 9Router: {err}", flush=True)
