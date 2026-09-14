import sqlite3
import json
import glob
import os
import uuid
from datetime import datetime, timezone

ROUTER_DB = r"d:\FREELANCE\9router-mibp-version\data\db\data.sqlite"
CPA_DIR = r"d:\FREELANCE\grok-register\cpa_auths"

def sync_all(log=None):
    _log = log or print
    if not os.path.exists(ROUTER_DB):
        _log(f"[!] Database 9Router tidak ditemukan di {ROUTER_DB}")
        return 0

    conn = sqlite3.connect(ROUTER_DB)
    cur = conn.cursor()

    cur.execute("SELECT email FROM providerConnections WHERE provider = 'grok-cli'")
    existing_emails = {r[0] for r in cur.fetchall() if r[0]}

    cpa_files = glob.glob(os.path.join(CPA_DIR, "xai-*.json"))
    added = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for f in cpa_files:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            email = d.get("email")
            if not email or email in existing_emails:
                continue

            prefix = email.split("@")[0]
            conn_id = str(uuid.uuid4())

            data_payload = {
                "displayName": f"Grok CLI ({prefix})",
                "accessToken": d.get("access_token", ""),
                "refreshToken": d.get("refresh_token", ""),
                "expiresAt": d.get("expired", now_iso),
                "testStatus": "active",
                "providerSpecificData": {
                    "authMethod": "device_code",
                    "idToken": d.get("id_token", ""),
                    "email": email
                },
                "expiresIn": d.get("expires_in", 21600)
            }

            cur.execute("""
                INSERT INTO providerConnections (id, provider, authType, name, email, priority, isActive, data, createdAt, updatedAt)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                conn_id,
                "grok-cli",
                "oauth",
                f"Grok CLI ({prefix})",
                email,
                0,
                1,
                json.dumps(data_payload),
                now_iso,
                now_iso
            ))
            existing_emails.add(email)
            added += 1
            _log(f"[9Router] [✓] Akun baru otomatis masuk ke 9Router: {email}")
        except Exception as e:
            _log(f"[9Router] [!] Gagal sinkron {f}: {e}")

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM providerConnections WHERE provider LIKE '%grok%'")
    total_grok = cur.fetchone()[0]
    conn.close()
    if added > 0:
        _log(f"[9Router] [✓] Total akun Grok aktif di 9Router: {total_grok} (+{added} baru)")
    return added

if __name__ == "__main__":
    sync_all()
