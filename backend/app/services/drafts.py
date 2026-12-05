from app.models import ApplicationDraft, GovernmentService


def missing_fields(service: GovernmentService, data: dict) -> list[str]:
    return [f["key"] for f in service.required_fields
            if f.get("required", True) and not str(data.get(f["key"], "")).strip()]


def draft_view(draft: ApplicationDraft, service: GovernmentService) -> dict:
    return {
        "id": draft.id, "service_id": draft.service_id, "status": draft.status, "language": draft.language,
        "collected_data": draft.collected_data, "missing_fields": missing_fields(service, draft.collected_data),
        "created_at": draft.created_at, "updated_at": draft.updated_at,
    }
