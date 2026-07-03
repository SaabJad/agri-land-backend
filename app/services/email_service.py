import smtplib
import random
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from app.core.config import settings

logger = logging.getLogger(__name__)


def generate_otp() -> str:
    return f"{random.randint(0, 999999):06d}"


def _build_html(full_name: str, code: str) -> str:
    return f"""
<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#0a0a0a;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:48px 16px;">
      <table width="480" cellpadding="0" cellspacing="0" style="background:#111;border-radius:16px;border:1px solid #222;overflow:hidden;">
        <tr>
          <td style="padding:40px 40px 24px;border-bottom:1px solid #1a1a1a;">
            <span style="font-size:26px;font-weight:800;color:#00E676;letter-spacing:-0.5px;">AgriLand</span>
            <span style="font-size:13px;color:#555;margin-left:10px;">Smart Farming Intelligence</span>
          </td>
        </tr>
        <tr>
          <td style="padding:32px 40px 16px;">
            <h2 style="margin:0 0 12px;font-size:22px;color:#fff;font-weight:700;">Verify your email address</h2>
            <p style="margin:0 0 28px;color:#aaa;font-size:15px;line-height:1.6;">
              Hi <strong style="color:#fff;">{full_name}</strong>,<br>
              Enter the code below to complete your AgriLand sign-up. It expires in <strong style="color:#fff;">15 minutes</strong>.
            </p>
            <div style="background:#0a0a0a;border:2px solid #00E676;border-radius:14px;padding:28px;text-align:center;margin-bottom:28px;">
              <span style="font-size:44px;font-weight:800;letter-spacing:14px;color:#00E676;font-family:monospace;">{code}</span>
            </div>
            <p style="margin:0;color:#555;font-size:12px;line-height:1.6;">
              If you didn't create an AgriLand account, you can safely ignore this email.
            </p>
          </td>
        </tr>
        <tr>
          <td style="padding:20px 40px;border-top:1px solid #1a1a1a;text-align:center;">
            <span style="font-size:12px;color:#444;">&copy; 2026 AgriLand &mdash; Final Year Project</span>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def send_verification_email(to_email: str, full_name: str, code: str) -> bool:
    """
    Send the OTP to `to_email`. Returns True on success.
    If SMTP is not configured, logs the code at WARNING level (dev fallback).
    """
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.warning(
            f"[EMAIL] SMTP not configured — verification code for {to_email}: {code}"
        )
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"{code} is your AgriLand verification code"
        msg["From"] = f"AgriLand <{settings.SMTP_USER}>"
        msg["To"] = to_email

        msg.attach(MIMEText(
            f"Hi {full_name},\n\nYour AgriLand verification code is: {code}\n\nIt expires in 15 minutes.",
            "plain"
        ))
        msg.attach(MIMEText(_build_html(full_name, code), "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_USER, to_email, msg.as_string())

        logger.info(f"[EMAIL] Verification email sent to {to_email}")
        return True

    except Exception as exc:
        logger.error(f"[EMAIL] Failed to send to {to_email}: {exc}")
        return False
