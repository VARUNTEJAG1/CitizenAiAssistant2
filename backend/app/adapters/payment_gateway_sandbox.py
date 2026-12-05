"""SANDBOX_SIMULATED payment gateway modelled on Razorpay test mode: orders, a checkout outcome and a
signed callback (HMAC-SHA256 over order_id|payment_id). No card data is ever accepted or stored."""
import hashlib
import hmac
import secrets

from app.core.config import get_settings

INTEGRATION_MODE = "SANDBOX_SIMULATED"


def _key() -> bytes:
    return (get_settings().jwt_secret + ":payment-sandbox").encode()


def create_order(amount_minor: int, currency: str, receipt: str) -> dict:
    return {"ok": True, "integration_mode": INTEGRATION_MODE, "order_id": f"order_sbx_{secrets.token_hex(6)}",
            "amount": amount_minor, "currency": currency, "receipt": receipt, "status": "created"}


def sign(order_id: str, payment_id: str) -> str:
    return hmac.new(_key(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def checkout(order_id: str, outcome: str) -> dict:
    """Stands in for the customer completing (or failing) checkout at the gateway."""
    if outcome != "success":
        return {"ok": False, "integration_mode": INTEGRATION_MODE, "order_id": order_id,
                "reason": "payment declined in sandbox"}
    pid = f"pay_sbx_{secrets.token_hex(6)}"
    return {"ok": True, "integration_mode": INTEGRATION_MODE, "order_id": order_id,
            "payment_id": pid, "signature": sign(order_id, pid)}


def verify_signature(order_id: str, payment_id: str, signature: str) -> bool:
    return hmac.compare_digest(sign(order_id, payment_id), signature)
