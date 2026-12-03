import os
import requests
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

def create_checkout_link(email, amount_kes=2000):
    """Generates a Paystack checkout URL and returns (url, reference, error_msg)."""
    secret_key = os.getenv("PAYSTACK_SECRET_KEY", "").strip()
    app_url = os.getenv("APP_URL", "http://localhost:8502").strip()

    if not secret_key or "paste_your" in secret_key:
        return None, None, "PAYSTACK_SECRET_KEY is missing or still placeholder in .env"

    headers = {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RetentionAI/1.0"
    }
    url = "https://paystack.co"
    payload = {
        "email": email,
        "amount": int(amount_kes * 100),
        "currency": "KES",
        "callback_url": app_url
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=20)
        if not response.text.strip():
            return None, None, f"Empty response from Paystack (HTTP {response.status_code})"
        res = response.json()
        if res.get("status"):
            return res["data"]["authorization_url"], res["data"]["reference"], None
        return None, None, f"Paystack error: {res.get('message', res)}"
    except Exception as e:
        return None, None, f"Connection error ({response.status_code if 'response' in locals() else 'Network'}): {e}"

def verify_payment(reference):
    """Verifies whether a Paystack transaction was completed."""
    secret_key = os.getenv("PAYSTACK_SECRET_KEY", "").strip()
    headers = {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RetentionAI/1.0"
    }
    url = f"https://paystack.co{reference}"
    try:
        response = requests.get(url, headers=headers, timeout=20)
        res = response.json()
        if res.get("status") and res["data"]["status"] == "success":
            return True
    except Exception:
        pass
    return False
