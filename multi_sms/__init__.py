"""
multi-sms — Multi-provider SMS OTP sending with automatic fallback.

Usage
-----
Configure via environment variable or pass methods directly:

    # Option 1: environment variable (JSON array)
    export SMS_SEND_METHODS='[
      {"method":"FAST2SMS", "api_key":"xxxxxxxx"},
      {"method":"MSG91",    "api_key":"xxxxxxxx", "sender_id":"MYAPP", "template_id":"123456789"},
      {"method":"TWILIO",   "account_sid":"ACxxx", "auth_token":"xxx", "from_number":"+12345678901"}
    ]'

    from multi_sms import send_sms_otp
    send_sms_otp("+919876543210", "482910")

    # Option 2: pass methods directly (overrides env var)
    from multi_sms import send_sms_otp
    methods = [{"method": "FAST2SMS", "api_key": "xxx"}]
    send_sms_otp("+919876543210", "482910", methods=methods)

Supported providers
-------------------
  FAST2SMS   Best for India — Rs50 free credits on signup, DLT built-in
  MSG91      Reliable India SMS — DLT built-in, no free tier
  TWILIO     Global SMS — $15 trial credit, DLT must be done separately
  2FACTOR    India only — DLT built-in, no free tier

Provider config keys
--------------------
  FAST2SMS : api_key
             (phone: 10-digit Indian number without +91)
  MSG91    : api_key, sender_id, template_id
             sender_id: 6-char approved sender e.g. MYAPP
             template_id: DLT-approved template ID
  TWILIO   : account_sid, auth_token, from_number
             from_number: your Twilio number e.g. +12345678901
  2FACTOR  : api_key
             (phone: 10-digit Indian number without +91)
"""

from .sender import send_sms_otp, load_methods

__all__ = ["send_sms_otp", "load_methods"]
__version__ = "1.0.0"
