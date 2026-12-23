import httpx

from app.core.config import Settings


class EmailDeliveryError(Exception):
    """Safe email provider failure without response content or credentials."""


def send_report_email(
    settings: Settings, recipient: str, public_url: str, subject_cost: str
) -> None:
    if not settings.resend_api_key or not settings.resend_from_email:
        raise EmailDeliveryError("Email delivery is not configured")
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.resend_from_email,
                "to": [recipient],
                "subject": "Your Lecortar workload cost report",
                "text": (
                    "Your Lecortar report is ready.\n\n"
                    f"Projected baseline monthly cost: {subject_cost}\n\n"
                    f"View the report: {public_url}\n\n"
                    "The link expires after 30 days."
                ),
            },
            timeout=20,
        )
    except httpx.HTTPError as exc:
        raise EmailDeliveryError("Email provider request failed") from exc
    if response.status_code >= 400:
        raise EmailDeliveryError(f"Email provider returned HTTP {response.status_code}")
