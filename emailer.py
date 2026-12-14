"""Envío de mails. Prioridad: Resend (1 sola clave, RESEND_API_KEY) > SMTP (SMTP_USER/SMTP_PASSWORD) > guardar en out/.
Con Resend sin dominio propio el remitente es onboarding@resend.dev y solo llega al mail con el que se creó la cuenta."""
import base64, os, smtplib, ssl
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

import requests


def _save(cfg, subject, html, text, out_dir, tag, attachment):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (Path(out_dir) / f"{tag}-{stamp}.html").write_text(html, encoding="utf-8")
    (Path(out_dir) / f"{tag}-{stamp}.txt").write_text(f"Asunto: {subject}\nPara: {cfg['email']['to']}\n\n{text}", encoding="utf-8")
    if attachment:
        (Path(out_dir) / f"{tag}-{stamp}-{Path(attachment).name}").write_bytes(Path(attachment).read_bytes())


def _resend(cfg, key, subject, html, text, attachment):
    e = cfg["email"]
    body = {"from": f'{e["from_name"]} <{e.get("resend_from", "onboarding@resend.dev")}>', "to": [e["to"]],
            "subject": f'{e["subject_prefix"]} {subject}', "html": html, "text": text}
    if attachment:
        body["attachments"] = [{"filename": Path(attachment).name,
                                "content": base64.b64encode(Path(attachment).read_bytes()).decode()}]
    r = requests.post("https://api.resend.com/emails", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=40)
    if r.status_code >= 300:
        raise RuntimeError(f"Resend {r.status_code}: {r.text[:200]}")


def _smtp(cfg, user, pwd, subject, html, text, attachment):
    e = cfg["email"]
    msg = EmailMessage()
    msg["Subject"], msg["To"] = f'{e["subject_prefix"]} {subject}', e["to"]
    msg["From"] = formataddr((e["from_name"], user))
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    if attachment:
        msg.add_attachment(Path(attachment).read_bytes(), maintype="text", subtype="html", filename=Path(attachment).name)
    with smtplib.SMTP_SSL(e["smtp_host"], int(e["smtp_port"]), context=ssl.create_default_context(), timeout=30) as s:
        s.login(user, pwd)
        s.send_message(msg)


def send(cfg, subject, html, text, dry_run=False, out_dir="out", tag="mail", attachment=None):
    key = os.environ.get("RESEND_API_KEY")
    user, pwd = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASSWORD")
    if dry_run or not (key or (user and pwd)):
        _save(cfg, subject, html, text, out_dir, tag, attachment)
        return "dry-run" if dry_run else "sin-credenciales"
    if key:
        _resend(cfg, key, subject, html, text, attachment)
    else:
        _smtp(cfg, user, pwd, subject, html, text, attachment)
    return "enviado"
