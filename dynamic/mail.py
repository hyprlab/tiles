"""Telling someone by email: what begins to wait in the tank is sent through the
mail server Settings > Notifications names, with STARTTLS, SSL from the start, or
neither, and signed in when a user name is given."""

import logging
import smtplib
import socket
import ssl
import threading
from email.message import EmailMessage

from dynamic.choices import addresses

log = logging.getLogger(__name__)
TIMEOUT = 15  # seconds a mail server has to answer


def configured(options: dict) -> bool:
    return bool(
        options.get("smtp_host") and options.get("smtp_from") and addresses(options.get("smtp_to", ""))
    )


def _message(options: dict, subject: str, text: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"Tiles: {subject}"
    message["From"] = options["smtp_from"]
    message["To"] = ", ".join(addresses(options["smtp_to"]))
    message.set_content(text)
    return message


def _deliver(options: dict, message: EmailMessage):
    """Raises smtplib.SMTPException or OSError."""
    host, port, security = options["smtp_host"], int(options["smtp_port"]), options.get("smtp_security")
    context = ssl.create_default_context()
    if security == "ssl":
        server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context)
    else:
        server = smtplib.SMTP(host, port, timeout=TIMEOUT)
    with server:
        if security == "starttls":
            server.starttls(context=context)
        if options.get("smtp_user"):
            server.login(options["smtp_user"], options.get("smtp_password", ""))
        server.send_message(message)


def _said(err: Exception) -> str:
    """What went wrong, for a person to act on."""
    if isinstance(err, smtplib.SMTPAuthenticationError):
        return "The mail server refused the user name or password."
    if isinstance(err, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the address to send to."
    if isinstance(err, smtplib.SMTPSenderRefused):
        return "The mail server refused the address to send from."
    if isinstance(err, ssl.SSLError):
        return "The secure connection failed. Check the security setting and the port."
    if isinstance(err, socket.gaierror):
        return "No mail server by that name was found."
    if not isinstance(err, smtplib.SMTPException):
        return "Nothing answered at that server and port."
    return f"The mail server said: {err}"


def send(options: dict, subject: str, text: str):
    """In the background, so a slow mail server never holds up a round. Never raises."""
    if not configured(options):
        return

    def run():
        try:
            _deliver(options, _message(options, subject, text))
        except (smtplib.SMTPException, OSError) as err:
            log.warning("Couldn't email a notification: %s", _said(err))

    background(run)


def background(run):
    threading.Thread(target=run, name="tiles-mail", daemon=True).start()


def test(options: dict) -> str:
    """Send one now. Returns what went wrong, or "" when it was sent."""
    if not configured(options):
        return "Fill in the mail server, the address to send from and the address to send to first."
    text = "This is a test from Tiles. Notifications will be emailed here when something waits for you."
    try:
        _deliver(options, _message(options, "a test email", text))
    except (smtplib.SMTPException, OSError) as err:
        return _said(err)
    return ""
