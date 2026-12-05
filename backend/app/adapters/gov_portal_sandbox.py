"""SANDBOX_SIMULATED government portal. It validates the payload and issues a reference number,
but nothing is filed with a real department."""
import secrets
from datetime import datetime, timezone

INTEGRATION_MODE = "SANDBOX_SIMULATED"


def submit_application(service_code: str, required_keys: list[str], data: dict) -> dict:
    missing = [k for k in required_keys if not str(data.get(k, "")).strip()]
    if missing:
        return {"ok": False, "integration_mode": INTEGRATION_MODE,
                "reason": f"missing fields: {', '.join(missing)}"}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    ref = f"SBX-{service_code.upper()[:6]}-{stamp}-{secrets.token_hex(3).upper()}"
    return {"ok": True, "integration_mode": INTEGRATION_MODE, "reference_number": ref}
