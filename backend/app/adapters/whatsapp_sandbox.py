"""SANDBOX_SIMULATED WhatsApp. Outbound messages are accepted and given an id, never delivered."""
import secrets

INTEGRATION_MODE = "SANDBOX_SIMULATED"


def send_message(to_phone: str | None, text: str) -> dict:
    if not to_phone:
        return {"ok": False, "integration_mode": INTEGRATION_MODE, "reason": "user has no phone number"}
    return {"ok": True, "integration_mode": INTEGRATION_MODE, "message_id": f"wamid.sbx.{secrets.token_hex(5)}"}
