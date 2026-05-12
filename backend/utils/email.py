"""
email.py — Transactional email utility for Scansift SaaS.

Sends HTML emails via SMTP (stdlib smtplib — no extra dependencies).
Supports any SMTP provider: Gmail, Mailgun, SendGrid, AWS SES, etc.

Required environment variables (.env):
    SMTP_HOST        SMTP server hostname        e.g. smtp.mailgun.org
    SMTP_PORT        SMTP port                   e.g. 587
    SMTP_USER        SMTP username / API key
    SMTP_PASSWORD    SMTP password / API secret
    SMTP_FROM        Sender address              e.g. noreply@scansift.io
    SMTP_FROM_NAME   Sender display name         e.g. Scansift

Optional:
    EMAIL_ENABLED    Set to "false" to disable all email (default: "true")
                     Emails are logged to stdout when disabled.
"""
import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Optional

logger = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
_SMTP_HOST      = os.environ.get("SMTP_HOST",      "")
_SMTP_PORT      = int(os.environ.get("SMTP_PORT",  "587"))
_SMTP_USER      = os.environ.get("SMTP_USER",      "")
_SMTP_PASSWORD  = os.environ.get("SMTP_PASSWORD",  "")
_FROM_ADDR      = os.environ.get("SMTP_FROM",      "noreply@scansift.io")
_FROM_NAME      = os.environ.get("SMTP_FROM_NAME", "Scansift")
_ENABLED        = os.environ.get("EMAIL_ENABLED",  "true").lower() != "false"
_FRONTEND_URL   = os.environ.get("FRONTEND_URL",   "https://app.scansift.io")


# ── Base HTML wrapper ─────────────────────────────────────────────────────────
def _html_wrap(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
</head>
<body style="margin:0;padding:0;background:#f4f6f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6f9;padding:40px 20px;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.08);">
        <!-- Header -->
        <tr>
          <td style="background:linear-gradient(135deg,#10b981,#059669);padding:32px 40px;">
            <h1 style="margin:0;color:#ffffff;font-size:24px;font-weight:700;letter-spacing:-0.5px;">
              🔍 Scansift
            </h1>
            <p style="margin:4px 0 0;color:rgba(255,255,255,.8);font-size:13px;">Smart Barcode Price Management</p>
          </td>
        </tr>
        <!-- Body -->
        <tr>
          <td style="padding:40px;">
            {body}
          </td>
        </tr>
        <!-- Footer -->
        <tr>
          <td style="background:#f8fafc;padding:24px 40px;border-top:1px solid #e2e8f0;">
            <p style="margin:0;color:#94a3b8;font-size:12px;text-align:center;">
              © 2026 Scansift · <a href="{_FRONTEND_URL}" style="color:#10b981;text-decoration:none;">scansift.io</a>
              · <a href="mailto:support@scansift.io" style="color:#10b981;text-decoration:none;">support@scansift.io</a>
            </p>
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def _btn(text: str, url: str) -> str:
    return (f'<a href="{url}" style="display:inline-block;margin-top:24px;padding:14px 28px;'
            f'background:#10b981;color:#ffffff;border-radius:8px;text-decoration:none;'
            f'font-weight:600;font-size:15px;">{text}</a>')


# ── Low-level send ────────────────────────────────────────────────────────────
def send_email(to: str, subject: str, html: str, text: Optional[str] = None) -> bool:
    """
    Send an HTML email. Returns True on success, False on failure.
    When EMAIL_ENABLED=false, logs the email to stdout and returns True.
    """
    if not _ENABLED:
        logger.info("[EMAIL DISABLED] To: %s | Subject: %s", to, subject)
        return True

    if not _SMTP_HOST or not _SMTP_USER:
        logger.warning("SMTP not configured — skipping email to %s (%s)", to, subject)
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = formataddr((_FROM_NAME, _FROM_ADDR))
    msg["To"]      = to

    if text:
        msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        with smtplib.SMTP(_SMTP_HOST, _SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(_SMTP_USER, _SMTP_PASSWORD)
            server.sendmail(_FROM_ADDR, [to], msg.as_string())
        logger.info("Email sent to %s: %s", to, subject)
        return True
    except Exception as exc:
        logger.error("Failed to send email to %s: %s", to, exc)
        return False


# ── Transactional templates ───────────────────────────────────────────────────

def send_welcome(to: str, store_name: str, owner_name: str, trial_days: int = 14) -> bool:
    """Welcome email sent immediately after store registration."""
    subject = f"Welcome to Scansift, {owner_name}! 🎉"
    body = f"""
    <h2 style="margin:0 0 8px;color:#1e293b;font-size:22px;">Welcome aboard, {owner_name}!</h2>
    <p style="color:#475569;line-height:1.6;">
      Your store <strong>{store_name}</strong> is live on Scansift.
      You have a <strong>{trial_days}-day free trial</strong> — no credit card required.
    </p>
    <p style="color:#475569;line-height:1.6;">Here's what you can do right now:</p>
    <ul style="color:#475569;line-height:2;padding-left:20px;">
      <li>📦 Import your product catalogue via CSV</li>
      <li>📷 Let customers scan barcodes to check prices instantly</li>
      <li>📊 Monitor price changes with the audit log</li>
      <li>👥 Invite your team members</li>
    </ul>
    {_btn("Open Dashboard", f"{_FRONTEND_URL}/merchant")}
    <p style="margin-top:32px;color:#94a3b8;font-size:13px;">
      Need help? Reply to this email or visit
      <a href="mailto:support@scansift.io" style="color:#10b981;">support@scansift.io</a>.
    </p>
    """
    return send_email(to, subject, _html_wrap(subject, body))


def send_trial_expiry_warning(to: str, store_name: str, days_remaining: int) -> bool:
    """Warning sent at 7 days and 1 day before trial expiry."""
    subject = f"Your Scansift trial expires in {days_remaining} day{'s' if days_remaining != 1 else ''}"
    urgency_colour = "#f59e0b" if days_remaining > 1 else "#ef4444"
    body = f"""
    <h2 style="margin:0 0 8px;color:#1e293b;font-size:22px;">Trial expiring soon</h2>
    <div style="background:#fef3c7;border:1px solid #fde68a;border-radius:8px;padding:16px 20px;margin:16px 0;">
      <p style="margin:0;color:{urgency_colour};font-weight:600;">
        ⚠️ Your free trial for <strong>{store_name}</strong> expires in
        <strong>{days_remaining} day{'s' if days_remaining != 1 else ''}</strong>.
      </p>
    </div>
    <p style="color:#475569;line-height:1.6;">
      After your trial ends, your store will be paused and customers won't be able to
      scan prices. Upgrade now to keep everything running without interruption.
    </p>
    <table cellpadding="0" cellspacing="0" style="margin-top:24px;width:100%;">
      <tr>
        <td style="padding:16px;background:#f8fafc;border-radius:8px;border:1px solid #e2e8f0;">
          <p style="margin:0 0 4px;font-weight:600;color:#1e293b;">Starter — $29/month</p>
          <p style="margin:0;color:#64748b;font-size:13px;">Up to 500 products · 2 users</p>
        </td>
        <td width="12"></td>
        <td style="padding:16px;background:#ecfdf5;border-radius:8px;border:1px solid #a7f3d0;">
          <p style="margin:0 0 4px;font-weight:600;color:#065f46;">Growth — $79/month ⭐</p>
          <p style="margin:0;color:#047857;font-size:13px;">Up to 5,000 products · 10 users · Audit log</p>
        </td>
      </tr>
    </table>
    {_btn("Upgrade Now", f"{_FRONTEND_URL}/merchant/subscription")}
    """
    return send_email(to, subject, _html_wrap(subject, body))


def send_subscription_upgraded(to: str, store_name: str, plan_name: str, price: float) -> bool:
    """Confirmation email after a plan upgrade."""
    subject = f"You're now on the {plan_name} plan 🚀"
    body = f"""
    <h2 style="margin:0 0 8px;color:#1e293b;font-size:22px;">Plan upgraded successfully!</h2>
    <div style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:8px;padding:16px 20px;margin:16px 0;">
      <p style="margin:0;color:#065f46;font-weight:600;">
        ✅ <strong>{store_name}</strong> is now on the <strong>{plan_name}</strong> plan
        at <strong>${price:.2f}/month</strong>.
      </p>
    </div>
    <p style="color:#475569;line-height:1.6;">
      Your new features are active immediately. Thank you for choosing Scansift!
    </p>
    {_btn("Go to Dashboard", f"{_FRONTEND_URL}/merchant")}
    """
    return send_email(to, subject, _html_wrap(subject, body))


def send_password_reset(to: str, store_name: str, reset_token: str) -> bool:
    """Password reset email with a time-limited token link."""
    reset_url = f"{_FRONTEND_URL}/reset-password?token={reset_token}"
    subject   = "Reset your Scansift password"
    body = f"""
    <h2 style="margin:0 0 8px;color:#1e293b;font-size:22px;">Password reset request</h2>
    <p style="color:#475569;line-height:1.6;">
      We received a request to reset the password for your Scansift account
      associated with <strong>{store_name}</strong>.
    </p>
    <p style="color:#475569;line-height:1.6;">
      Click the button below to set a new password. This link expires in
      <strong>1 hour</strong>.
    </p>
    {_btn("Reset Password", reset_url)}
    <p style="margin-top:24px;color:#94a3b8;font-size:13px;">
      If you didn't request this, you can safely ignore this email.
      Your password will not be changed.
    </p>
    <p style="color:#94a3b8;font-size:12px;word-break:break-all;">
      Or copy this link: {reset_url}
    </p>
    """
    return send_email(to, subject, _html_wrap(subject, body))


def send_store_suspended(to: str, store_name: str) -> bool:
    """Notification sent when a super-admin suspends a store."""
    subject = f"Your Scansift store has been suspended"
    body = f"""
    <h2 style="margin:0 0 8px;color:#1e293b;font-size:22px;">Store suspended</h2>
    <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:16px 20px;margin:16px 0;">
      <p style="margin:0;color:#dc2626;font-weight:600;">
        ⛔ <strong>{store_name}</strong> has been suspended.
      </p>
    </div>
    <p style="color:#475569;line-height:1.6;">
      Your store is currently unavailable to customers. Please contact our support team
      to resolve this issue.
    </p>
    {_btn("Contact Support", "mailto:support@scansift.io")}
    """
    return send_email(to, subject, _html_wrap(subject, body))
