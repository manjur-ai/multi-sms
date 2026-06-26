"""
sender.py — Multi-provider SMS OTP sending with automatic fallback.

Same pattern as multi-email: tries each provider in order, first success wins.
"""

import os
import json
import time

import requests as _http


# ── Env loader ────────────────────────────────────────────────────────────────

def load_methods(env_var: str = "SMS_SEND_METHODS") -> list:
    """Parse the JSON method list from *env_var*. Returns [] on error."""
    raw = os.environ.get(env_var, "[]")
    try:
        methods = json.loads(raw)
        if not isinstance(methods, list):
            print(f"[multi-sms] {env_var} must be a JSON array — SMS disabled")
            return []
        if methods:
            print(f"[multi-sms] methods loaded: {[m.get('method', '?') for m in methods]}")
        return methods
    except json.JSONDecodeError as exc:
        print(f"[multi-sms] {env_var} JSON parse error: {exc} — SMS disabled")
        return []


_DEFAULT_METHODS: list = load_methods()


# ── Per-provider senders ──────────────────────────────────────────────────────

def _try_fast2sms(to: str, otp: str, p: dict) -> bool:
    """
    Fast2SMS — Best for India. Rs50 free credits on signup.
    DLT registration handled by Fast2SMS.
    Cost: ~Rs0.15 per SMS after free credits.
    Setup: fast2sms.com → signup → Dashboard → Dev API → copy API key
    Phone format: 10-digit Indian number (without +91).
    """
    api_key = p.get("api_key", "")
    if not api_key:
        print("  [FAST2SMS] Missing api_key — skip")
        return False

    phone = to.replace("+91", "").replace("+", "").strip()
    if len(phone) != 10:
        print(f"  [FAST2SMS] Invalid Indian phone: {to} — skip")
        return False

    try:
        r = _http.get(
            "https://www.fast2sms.com/dev/bulkV2",
            params={
                "authorization": api_key,
                "variables_values": otp,
                "route": "otp",
                "numbers": phone,
            },
            timeout=12,
        )
        data = r.json()
        if data.get("return") is True:
            print(f"  [FAST2SMS] + Sent OTP to {to}")
            return True
        print(f"  [FAST2SMS] x {data.get('message', r.text[:200])}")
        return False
    except Exception as exc:
        print(f"  [FAST2SMS] x {exc}")
        return False


def _try_msg91(to: str, otp: str, p: dict) -> bool:
    """
    MSG91 — Reliable India SMS. No free tier (~Rs0.18/SMS).
    DLT registration handled by MSG91.
    Setup:
      1. msg91.com → signup → get API key
      2. Create a DLT-approved template containing the {otp} variable
      3. Note the template_id and your 6-char sender_id
    """
    api_key = p.get("api_key", "")
    sender_id = p.get("sender_id", "MYFIRM")
    template_id = p.get("template_id", "")
    if not api_key or not template_id:
        print("  [MSG91] Missing api_key/template_id — skip")
        return False

    phone = to.replace("+", "").strip()

    try:
        r = _http.post(
            "https://api.msg91.com/api/v5/otp",
            headers={"Content-Type": "application/json"},
            json={
                "authkey": api_key,
                "mobile": phone,
                "otp": otp,
                "sender": sender_id,
                "template_id": template_id,
            },
            timeout=12,
        )
        data = r.json()
        if data.get("type") == "success":
            print(f"  [MSG91] + Sent OTP to {to}")
            return True
        print(f"  [MSG91] x {data.get('message', r.text[:200])}")
        return False
    except Exception as exc:
        print(f"  [MSG91] x {exc}")
        return False


def _try_twilio(to: str, otp: str, p: dict) -> bool:
    """
    Twilio — Global SMS. $15 free trial credit.
    Works everywhere. For India: DLT registration must be done separately.
    Setup:
      1. twilio.com → signup → get Account SID + Auth Token
      2. Buy a phone number (from_number)
      3. For India SMS: register DLT sender ID separately
    """
    account_sid = p.get("account_sid", "")
    auth_token = p.get("auth_token", "")
    from_number = p.get("from_number", "")
    if not account_sid or not auth_token or not from_number:
        print("  [TWILIO] Missing account_sid/auth_token/from_number — skip")
        return False

    try:
        r = _http.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json",
            auth=(account_sid, auth_token),
            data={
                "From": from_number,
                "To": to,
                "Body": f"Your verification code is: {otp}\nValid for 10 minutes. Do not share.",
            },
            timeout=12,
        )
        data = r.json()
        if r.status_code in (200, 201) and data.get("sid"):
            print(f"  [TWILIO] + Sent OTP to {to}")
            return True
        if r.status_code == 429:
            print("  [TWILIO] x Rate limit — next")
            return False
        print(f"  [TWILIO] x {r.status_code}: {data.get('message', r.text[:200])}")
        return False
    except Exception as exc:
        print(f"  [TWILIO] x {exc}")
        return False


def _try_2factor(to: str, otp: str, p: dict) -> bool:
    """
    2Factor — India SMS. No free tier (~Rs0.25/SMS).
    DLT registration handled by 2Factor.
    Setup: 2factor.in → signup → API Keys → copy key
    Phone format: 10-digit Indian number (without +91).
    """
    api_key = p.get("api_key", "")
    if not api_key:
        print("  [2FACTOR] Missing api_key — skip")
        return False

    phone = to.replace("+91", "").replace("+", "").strip()

    try:
        r = _http.get(
            f"https://2factor.in/API/V1/{api_key}/SMS/{phone}/{otp}/OTP1",
            timeout=12,
        )
        data = r.json()
        if data.get("Status") == "Success":
            print(f"  [2FACTOR] + Sent OTP to {to}")
            return True
        print(f"  [2FACTOR] x {data.get('Details', r.text[:200])}")
        return False
    except Exception as exc:
        print(f"  [2FACTOR] x {exc}")
        return False


# ── Dispatch table ────────────────────────────────────────────────────────────

_SMS_SENDERS = {
    "FAST2SMS": _try_fast2sms,
    "MSG91": _try_msg91,
    "TWILIO": _try_twilio,
    "2FACTOR": _try_2factor,
}


# ── Public API ────────────────────────────────────────────────────────────────

def send_sms_otp(
    to: str,
    otp: str,
    *,
    methods: list | None = None,
    test_mode: bool = False,
) -> bool:
    """
    Send an OTP via SMS, trying each provider in *methods* (or SMS_SEND_METHODS
    from the environment) in order. Returns True on first success, False only
    when every provider fails.

    Parameters
    ----------
    to        : Recipient phone number (E.164 format, e.g. "+919876543210").
    otp       : The OTP string to deliver (e.g. "482910").
    methods   : Override the default provider list for this call.
                Each entry is a dict with at least {"method": "FAST2SMS", ...}.
    test_mode : If True, log the OTP but do not actually send it.
    """
    if test_mode:
        sep = "-" * 55
        print(f"\n{sep}")
        print(f"  [TEST SMS]  To: {to}  OTP: {otp}")
        print(f"{sep}\n")
        return True

    active = methods if methods is not None else _DEFAULT_METHODS
    if not active:
        print("[multi-sms] WARNING: no methods configured — SMS skipped")
        return False

    n = len(active)
    print(f"\n  Sending SMS OTP -> {to}")
    for i, entry in enumerate(active):
        method = entry.get("method", "").upper()
        fn = _SMS_SENDERS.get(method)
        if not fn:
            print(f"  [{i + 1}/{n}] Unknown SMS method '{method}' — skip")
            continue
        print(f"  [{i + 1}/{n}] Trying {method}...")
        try:
            if fn(to, otp, entry):
                return True
        except Exception as exc:
            print(f"  [{method}] Unexpected error: {exc}")
        time.sleep(0.3)

    print(f"  x All {n} SMS methods failed -> {to}")
    return False
