import logging
import requests
from flask import current_app
from src.database import db
from src.models.automation import Notification

logger = logging.getLogger(__name__)


def send_hr_notification(
    title: str,
    message: str,
    related_ticket_id: int | None = None,
    recipient_role: str = "admin",
    metadata: dict | None = None,
) -> Notification:
    """Persist an HR notification in SQLite and optionally POST to a configured webhook."""
    channel = (current_app.config.get("NOTIFICATION_CHANNEL") or "database").strip().lower()
    webhook_url = (current_app.config.get("NOTIFICATION_WEBHOOK_URL") or "").strip()
    delivery_status = "delivered"

    if channel == "webhook" and webhook_url:
        try:
            resp = requests.post(
                webhook_url,
                json={
                    "title": title,
                    "message": message,
                    "recipient_role": recipient_role,
                    "related_ticket_id": related_ticket_id,
                    "metadata": metadata or {},
                },
                timeout=8,
            )
            if 200 <= resp.status_code < 300:
                delivery_status = "webhook_sent"
            else:
                delivery_status = f"webhook_http_{resp.status_code}"
        except requests.RequestException as exc:
            logger.warning("HR notification webhook failed: %s", exc)
            delivery_status = "webhook_failed"
    else:
        channel = "database"

    notif = Notification(
        recipient_role=recipient_role,
        channel=channel,
        delivery_status=delivery_status,
        title=title[:160],
        message=message,
        related_ticket_id=related_ticket_id,
        is_read=False,
    )
    db.session.add(notif)
    db.session.commit()
    return notif
