"""Send transactional mail through SMTP with a suppression list."""
import smtplib
from email.message import EmailMessage

from .templates import render

FROM_ADDRESS = "Ledgerline <no-reply@ledgerline.example>"


def is_suppressed(db, address):
    row = db.execute("SELECT 1 FROM email_suppressions WHERE address = ?", (address.lower(),)).fetchone()
    return row is not None


def send(db, smtp_host, to_address, template, **values):
    if is_suppressed(db, to_address):
        return False
    subject, body = render(template, **values)
    msg = EmailMessage()
    msg["From"] = FROM_ADDRESS
    msg["To"] = to_address
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(smtp_host, 587, timeout=15) as smtp:
        smtp.starttls()
        smtp.send_message(msg)
    return True


def record_bounce(db, address, kind):
    if kind == "hard":
        db.execute("INSERT OR IGNORE INTO email_suppressions (address) VALUES (?)", (address.lower(),))
