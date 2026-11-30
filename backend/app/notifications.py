"""Notification adapter (swappable providers).

Every notification is ALWAYS written to the notifications feed (shown in the UI as
WhatsApp-style messages) and to the audit log as NOTIFICATION_SENT. The provider
only decides whether a real message is also sent.

  simulated (default) -> nothing leaves the server
  whatsapp            -> WhatsApp Cloud API stub; needs WHATSAPP_ENABLED=true + credentials
"""
import json
import urllib.request

from . import audit, config
from .db import now_iso


class NotificationProvider:
    channel = "base"

    def send(self, user: dict, message: str) -> None:
        raise NotImplementedError


class SimulatedWhatsApp(NotificationProvider):
    channel = "simulated-whatsapp"

    def send(self, user: dict, message: str) -> None:
        return None  # the feed entry written by notify() IS the simulated message


class WhatsAppCloudStub(NotificationProvider):
    """STUB, not enabled by default. Untested against a live account.

    Note: Meta only allows free-form text inside a 24h customer-service window;
    business-initiated alerts normally need a pre-approved template message.
    """

    channel = "whatsapp"

    def send(self, user: dict, message: str) -> None:
        if not (config.WHATSAPP_ENABLED and config.WHATSAPP_ACCESS_TOKEN and config.WHATSAPP_PHONE_NUMBER_ID):
            raise RuntimeError("WhatsApp provider selected but not enabled/configured")
        url = (f"https://graph.facebook.com/{config.WHATSAPP_API_VERSION}/"
               f"{config.WHATSAPP_PHONE_NUMBER_ID}/messages")
        body = {
            "messaging_product": "whatsapp",
            "to": (user.get("phone") or "").lstrip("+"),
            "type": "text",
            "text": {"body": message},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {config.WHATSAPP_ACCESS_TOKEN}",
                     "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()


def get_provider() -> NotificationProvider:
    if config.NOTIFICATION_PROVIDER == "whatsapp" and config.WHATSAPP_ENABLED:
        return WhatsAppCloudStub()
    return SimulatedWhatsApp()


def notify(conn, to_user_id: str, message: str, incident_id=None, actor: str = "system") -> None:
    """Send + record a notification. Call inside db.write_tx()."""
    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (to_user_id,)).fetchone()
    user = dict(user_row) if user_row else {"id": to_user_id, "name": to_user_id, "phone": None}
    provider = get_provider()
    status, error = "SENT", None
    try:
        provider.send(user, message)
    except Exception as exc:  # a failed send must never break the incident flow
        status, error = "FAILED", str(exc)[:200]

    conn.execute(
        "INSERT INTO notifications (to_user, channel, message, incident_id, status, server_time)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (to_user_id, provider.channel, message, incident_id, status, now_iso()),
    )
    payload = {"to": to_user_id, "channel": provider.channel, "message": message, "status": status}
    if error:
        payload["error"] = error
    audit.append(conn, actor, "NOTIFICATION_SENT", incident_id, payload)
