"""Envío de correos por SMTP: Mailpit en local, Resend en producción (ADR-0018)."""

import os
import smtplib
from email.message import EmailMessage

HOST = os.getenv("SMTP_HOST") or "localhost"
PORT = int(os.getenv("SMTP_PORT") or "1025")
USER = os.getenv("SMTP_USER") or ""
PASSWORD = os.getenv("SMTP_PASSWORD") or ""
FROM = os.getenv("SMTP_FROM") or os.getenv("MAIL_FROM") or "MotoTripAgent <no-reply@mototripagent.local>"
APP_URL = (os.getenv("APP_URL") or "http://localhost:8090").rstrip("/")


def send(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = FROM, to, subject
    msg.set_content(body)
    smtp = smtplib.SMTP_SSL(HOST, PORT, timeout=20) if PORT in (465, 2465) else smtplib.SMTP(HOST, PORT, timeout=20)
    with smtp as s:
        if USER:
            s.login(USER, PASSWORD)
        s.send_message(msg)
