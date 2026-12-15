#!/usr/bin/env python3
"""Deliver one letter over QQ SMTP, or FormSubmit when SMTP is not configured.

Letter scripts import this module. The trending digest used to own these
functions; the send behavior is unchanged.
"""

from __future__ import annotations

import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import datetime
from email.message import EmailMessage

from mail_schedule import mark_sent, pending_recipients, recipient_list
from site_page import publish_sent_letter

USER_AGENT = (
    "Mozilla/5.0 (compatible; daily-thoughts-trending-digest/1.0; "
    "+https://github.com/uncle-leung/daily_thoughts)"
)


def _login_user(configured: list[str]) -> str:
    """SMTP login stays the sending mailbox. An extra recipient must not take its place."""
    explicit = os.environ.get("QQ_SMTP_USER", "").strip()
    if explicit:
        return explicit
    return configured[0] if configured else ""


def redact(text: str, *secrets: str) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[redacted]")
    return text


def _letter_message(*, user: str, recipient: str, subject: str, text: str, html_body: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = user
    message["To"] = recipient
    message.set_content(text)
    message.add_alternative(html_body, subtype="html")
    return message


def send_qq_smtp(
    *,
    user: str,
    auth_code: str,
    recipient: str = "",
    recipients: list[str] | None = None,
    subject: str,
    text: str,
    html_body: str,
    host: str = "smtp.qq.com",
    port: int = 465,
) -> tuple[list[str], list[str]]:
    """Send one copy per mailbox on one login. Return (delivered, failed).

    A later mailbox that rejects the letter does not undo the copies already accepted.
    Login failure raises, because nobody has the letter yet.
    """
    targets = [item for item in (recipients or []) if item]
    if recipient and recipient not in targets:
        targets.insert(0, recipient)
    delivered: list[str] = []
    failed: list[str] = []
    if not targets:
        return delivered, failed
    context = ssl.create_default_context()
    hidden = (user, auth_code, *targets)

    def connect() -> smtplib.SMTP_SSL:
        client = smtplib.SMTP_SSL(host, port, timeout=40, context=context)
        try:
            client.login(user, auth_code)
        except Exception:
            try:
                client.quit()
            except Exception:
                pass
            raise
        return client

    smtp = connect()
    try:
        for index, address in enumerate(targets):
            message = _letter_message(
                user=user,
                recipient=address,
                subject=subject,
                text=text,
                html_body=html_body,
            )
            try:
                smtp.send_message(message)
            except Exception as exc:
                failed.append(address)
                print(f"QQ SMTP send failed: {redact(str(exc), *hidden)}", file=sys.stderr)
                if index + 1 == len(targets):
                    break
                try:
                    smtp.close()
                except Exception:
                    pass
                try:
                    smtp = connect()
                except Exception as login_exc:
                    print(f"QQ SMTP send failed: {redact(str(login_exc), *hidden)}", file=sys.stderr)
                    failed.extend(item for item in targets if item not in delivered and item not in failed)
                    break
                continue
            delivered.append(address)
    finally:
        try:
            smtp.quit()
        except Exception:
            pass
    return delivered, failed


def deliver_letter(
    *,
    subject: str,
    text: str,
    html_body: str,
    sender_name: str,
    recipients: list[str],
) -> tuple[int, list[str]]:
    """Deliver one letter. Return (exit code, mailboxes that accepted it)."""
    if not recipients:
        print("DIGEST_TO is not set. Refusing to send.", file=sys.stderr)
        return 3, []
    configured = recipient_list()
    auth_code = os.environ.get("QQ_SMTP_AUTH_CODE", "").strip()
    smtp_user = _login_user(configured) or recipients[0]
    hidden = (auth_code, smtp_user, *configured, *recipients)
    if auth_code:
        try:
            delivered, failed = send_qq_smtp(
                user=smtp_user,
                auth_code=auth_code,
                recipients=recipients,
                subject=subject,
                text=text,
                html_body=html_body,
            )
        except Exception as exc:  # noqa: BLE001 - report SMTP failure without a traceback dump
            print(f"QQ SMTP send failed: {redact(str(exc), *hidden)}", file=sys.stderr)
            return 3, []
        if failed:
            print(
                f"QQ SMTP send failed for {len(failed)} of {len(recipients)}",
                file=sys.stderr,
            )
            return 3, delivered
        print(f"sent via QQ SMTP ({len(delivered)})")
        return 0, delivered

    if os.environ.get("DIGEST_FALLBACK", "").strip().lower() == "formsubmit":
        delivered = []
        failed = 0
        activation = 0
        for address in recipients:
            try:
                result = send_formsubmit(
                    recipient=address,
                    subject=subject,
                    text=text,
                    sender_name=sender_name,
                )
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FormSubmit send failed: {redact(str(exc), *hidden)}", file=sys.stderr)
                continue
            if formsubmit_needs_activation(result):
                activation += 1
                continue
            delivered.append(address)
        if activation:
            print(
                "FormSubmit sent an activation email. "
                "Open it and click Activate Form. The letter is delivered on the next run."
            )
        if failed:
            return 3, delivered
        if delivered:
            print("sent via FormSubmit")
            print(
                "QQ SMTP is not configured. Add repository secret QQ_SMTP_AUTH_CODE "
                "for the HTML digest."
            )
        return 0, delivered

    print(
        "QQ_SMTP_AUTH_CODE is not set. Refusing to send. "
        "Export the QQ mailbox authorization code, or set DIGEST_FALLBACK=formsubmit.",
        file=sys.stderr,
    )
    return 3, []


def finish_delivery(
    kind: str,
    now: datetime,
    slot: str,
    subject: str,
    html_body: str,
    text: str,
    sender_name: str,
) -> int:
    force = os.environ.get("MAIL_FORCE", "").strip() == "1"
    targets = pending_recipients(kind, now, slot, force=force)
    if not targets:
        print(f"already sent {kind} {slot}")
        return 0
    code, delivered = deliver_letter(
        subject=subject,
        text=text,
        html_body=html_body,
        sender_name=sender_name,
        recipients=targets,
    )
    if delivered:
        mark_sent(kind, now, slot, delivered)
        publish_sent_letter(kind, now, slot, subject, html_body, text)
    return code


def formsubmit_needs_activation(payload: dict[str, object]) -> bool:
    message = str(payload.get("message", ""))
    return str(payload.get("success", "")).lower() == "false" and "activat" in message.lower()


def send_formsubmit(*, recipient: str, subject: str, text: str, sender_name: str = "GitHub Trending Digest") -> dict[str, object]:
    payload = {
        "name": sender_name,
        "_subject": subject,
        "_template": "box",
        "_captcha": "false",
        "message": text,
    }
    request = urllib.request.Request(
        f"https://formsubmit.co/ajax/{recipient}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "Referer": "https://github.com/uncle-leung/daily_thoughts",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        raw = response.read().decode("utf-8", errors="replace")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {"raw": raw[:500]}
    if not isinstance(parsed, dict):
        return {"raw": raw[:500]}
    if str(parsed.get("success", "")).lower() == "false" and not formsubmit_needs_activation(parsed):
        raise RuntimeError(f"FormSubmit rejected the digest: {parsed}")
    return parsed
