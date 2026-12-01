"""Outgoing email. If SMTP is not configured, messages are written to the server log (development)."""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("visionsign.email")


def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if not s.smtp_host:
        log.warning("EMAIL (SMTP not configured) to=%s subject=%s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_user and s.smtp_password:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:  # never fail the request because of email
        log.error("Failed to send email to %s: %s", to, exc)


def send_verification_email(to: str, token: str) -> None:
    link = f"{get_settings().frontend_url}/verify-email?token={token}"
    send_email(to, "Verify your VisionSign email", f"Welcome to VisionSign!\n\nVerify your email address:\n{link}\n")


def send_password_reset_email(to: str, token: str) -> None:
    s = get_settings()
    link = f"{s.frontend_url}/reset-password?token={token}"
    send_email(
        to,
        "Reset your VisionSign password",
        f"Use this link to reset your password (valid for {s.reset_token_expire_minutes} minutes):\n{link}\n\n"
        "If you did not request this, ignore this email.",
    )
