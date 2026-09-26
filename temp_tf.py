"""
Temp.tf Autonomous Helper Utility (Python)
Layanan Disposable Email (Outlook, Hotmail, Gmail, High.edu.pl) & Virtual Phone SMS OTP
Reverse-engineered from temp.tf REST API.
"""

import time
import re
from typing import Optional, Dict, Any, List
import requests

BASE_URL = "https://temp.tf"

class TempTf:
    def __init__(self, session: Optional[requests.Session] = None):
        self.session = session or requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
        })

    # ================= EMAIL SERVICES =================

    def generate_email(
        self,
        providers: str = "outlook.com,hotmail.com,gmail.com,high.edu.pl",
        dot: bool = True,
        plus: bool = True
    ) -> str:
        """
        Generate alamat email sekali pakai dari pool akun resmi (Outlook, Hotmail, Gmail, Edu).
        """
        params = {
            "providers": providers,
            "dot": "1" if dot else "0",
            "plus": "1" if plus else "0",
        }
        res = self.session.get(f"{BASE_URL}/api/account", params=params, timeout=15)
        res.raise_for_status()
        data = res.json()
        email = data.get("email", "").strip().lower()
        if not email:
            raise ValueError(f"Failed to generate email: {data}")
        return email

    def check_email_inbox(self, email: str, wait: bool = False) -> List[Dict[str, Any]]:
        """
        Cek inbox email.
        wait=True: Server-side long polling sampai email masuk.
        wait=False: Instant check.
        """
        payload = {"email": email, "wait": wait}
        res = self.session.post(f"{BASE_URL}/api/check", json=payload, timeout=35 if wait else 15)
        res.raise_for_status()
        data = res.json()
        return data.get("data", [])

    def wait_for_email_code(
        self,
        email: str,
        regex_pattern: str = r"\b\d{4,8}\b",
        sender_keyword: Optional[str] = None,
        timeout_seconds: int = 60,
        poll_interval: int = 3
    ) -> Optional[str]:
        """
        Menunggu email masuk dan langsung mengekstrak kode OTP / verifikasi.
        """
        start = time.time()
        while time.time() - start < timeout_seconds:
            try:
                messages = self.check_email_inbox(email, wait=False)
                for msg in messages:
                    sender = msg.get("from", "")
                    if sender_keyword and sender_keyword.lower() not in sender.lower():
                        continue
                    
                    # Cek di text atau html
                    content = msg.get("text", "") + " " + msg.get("subject", "") + " " + msg.get("html", "")
                    match = re.search(regex_pattern, content)
                    if match:
                        return match.group(0)
            except Exception:
                pass
            time.sleep(poll_interval)
        return None

    # ================= PHONE / SMS SERVICES =================

    def generate_phone_number(self) -> str:
        """
        Mengambil nomor telepon virtual (misal +62 nomor Indonesia) dari pool SMS aktif.
        """
        res = self.session.post(f"{BASE_URL}/api/sms-number", timeout=15)
        res.raise_for_status()
        data = res.json()
        number = data.get("number", "").strip()
        if not number:
            raise ValueError(f"Failed to get phone number: {data}")
        return number

    def check_sms_inbox(self, number: str, wait: bool = False) -> List[Dict[str, Any]]:
        """
        Mengambil daftar pesan SMS yang masuk ke nomor telepon.
        """
        payload = {"number": number, "wait": wait}
        res = self.session.post(f"{BASE_URL}/api/sms-inbox", json=payload, timeout=35 if wait else 15)
        res.raise_for_status()
        data = res.json()
        return data.get("data", [])

    def wait_for_sms_code(
        self,
        number: str,
        sender_keyword: Optional[str] = None,
        regex_pattern: str = r"\b\d{4,8}\b",
        timeout_seconds: int = 60,
        poll_interval: int = 3
    ) -> Optional[str]:
        """
        Menunggu SMS OTP masuk dan mengekstrak kode numerik.
        """
        start = time.time()
        while time.time() - start < timeout_seconds:
            try:
                messages = self.check_sms_inbox(number, wait=False)
                for msg in messages:
                    sender = msg.get("from", "")
                    if sender_keyword and sender_keyword.lower() not in sender.lower():
                        continue
                    
                    text = msg.get("text", "")
                    match = re.search(regex_pattern, text)
                    if match:
                        return match.group(0)
            except Exception:
                pass
            time.sleep(poll_interval)
        return None


# Standalone quick test
if __name__ == "__main__":
    client = TempTf()
    print("Testing Email generation...")
    email = client.generate_email()
    print(f"Generated Email: {email}")

    print("\nTesting Phone generation...")
    phone = client.generate_phone_number()
    print(f"Generated Phone: {phone}")

    print("\nFetching current SMS messages for phone...")
    sms_list = client.check_sms_inbox(phone)
    print(f"Total SMS messages received: {len(sms_list)}")
    if sms_list:
        latest = sms_list[0]
        print(f"Latest SMS from {latest.get('from')}: {latest.get('text')}")
