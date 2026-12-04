"""Send a customer's message to a person at the business (email), or to a local file in dev."""
from __future__ import annotations

import smtplib
import time
from email.message import EmailMessage

from .config import DATA_DIR, ClientConfig, settings


def send(cfg: ClientConfig, name: str, email: str, message: str, transcript: str) -> bool:
    s = settings()
    body = (
        f"Ny henvendelse via {cfg.assistant_name}\n\n"
        f"Navn: {name}\nE-mail: {email}\n\nBesked:\n{message or '(ingen)'}\n\n"
        f"--- Samtalen med assistenten ---\n{transcript or '(ingen)'}\n"
    )
    if s.smtp_host and cfg.handover_email:
        msg = EmailMessage()
        msg["Subject"] = f"Kunde vil tale med en medarbejder: {name}"
        msg["From"] = s.smtp_from or s.smtp_user
        msg["To"] = cfg.handover_email
        msg["Reply-To"] = email
        msg.set_content(body)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
        return True

    # Development: no email configured, so write it to a file instead.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "handovers.log", "a", encoding="utf-8") as f:
        f.write(f"=== {time.strftime('%Y-%m-%d %H:%M')} · {cfg.id} ===\n{body}\n")
    return False
