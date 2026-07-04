import random
import logging
import asyncio
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


def generate_otp() -> str:
    return f"{random.randint(0, 999999):06d}"


def _build_html(full_name: str, code: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#0a0a0a;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:48px 16px;">
      <table width="480" cellpadding="0" cellspacing="0" style="background:#111;border-radius:16px;border:1px solid #222;">
        <tr><td style="padding:32px 40px 24px;border-bottom:1px solid #1a1a1a;">
          <span style="font-size:24px;font-weight:800;color:#00E676;">AgriLand</span>
        </td></tr>
        <tr><td style="padding:32px 40px;">
          <h2 style="margin:0 0 12px;color:#fff;">Verify your email</h2>
          <p style="color:#aaa;margin:0 0 24px;">Hi <strong style="color:#fff;">{full_name}</strong>, enter this code to confirm your account. It expires in 15 minutes.</p>
          <div style="background:#0a0a0a;border:2px solid #00E676;border-radius:12px;padding:24px;text-align:center;">
            <span style="font-size:42px;font-weight:800;letter-spacing:12px;color:#00E676;font-family:monospace;">{code}</span>
          </div>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


async def send_verification_email(to_email: str, full_name: str, code: str) -> bool:
    if not settings.SENDGRID_API_KEY or not settings.SENDGRID_FROM_EMAIL:
        logger.warning(f"[EMAIL] SendGrid not configured — OTP for {to_email}: {code}")
        return False

    payload = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": settings.SENDGRID_FROM_EMAIL, "name": "AgriLand"},
        "subject": f"{code} is your AgriLand verification code",
        "content": [
            {"type": "text/plain", "value": f"Hi {full_name},\n\nYour AgriLand verification code is: {code}\n\nIt expires in 15 minutes."},
            {"type": "text/html", "value": _build_html(full_name, code)},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                headers={
                    "Authorization": f"Bearer {settings.SENDGRID_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if response.status_code == 202:
            logger.info(f"[EMAIL] Sent to {to_email}")
            return True
        else:
            logger.error(f"[EMAIL] SendGrid error {response.status_code}: {response.text}")
            return False
    except Exception as exc:
        logger.error(f"[EMAIL] Request failed: {exc}")
        return False
