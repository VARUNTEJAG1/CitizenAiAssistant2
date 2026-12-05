"""Idempotent seed: sample services and one admin account.

The services below are SAMPLE DATA for development. Fees and document lists are
placeholders and are marked verification_status='sample_data'. Replace them with
verified official values through the admin portal before any real use.
"""
import secrets

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import GovernmentService, User


def _f(key, en, te, typ="text", required=True):
    return {"key": key, "label_en": en, "label_te": te, "type": typ, "required": required}


COMMON = [
    _f("applicant_name", "Applicant full name", "దరఖాస్తుదారు పూర్తి పేరు"),
    _f("father_or_guardian_name", "Father's or guardian's name", "తండ్రి లేదా సంరక్షకుని పేరు"),
    _f("date_of_birth", "Date of birth", "పుట్టిన తేదీ", "date"),
    _f("address", "Residential address", "నివాస చిరునామా"),
]

SERVICES = [
    dict(code="income_certificate", name_en="Income Certificate", name_te="ఆదాయ ధృవీకరణ పత్రం",
         department="Revenue Department",
         description_en="Certificate stating a family's annual income (sample entry).",
         description_te="కుటుంబ వార్షిక ఆదాయాన్ని తెలిపే ధృవీకరణ పత్రం (నమూనా).",
         required_fields=COMMON + [_f("annual_income", "Annual family income", "కుటుంబ వార్షిక ఆదాయం", "number"),
                                   _f("purpose", "Purpose of certificate", "ధృవీకరణ పత్రం ఉద్దేశ్యం")],
         required_documents=["Proof of identity", "Proof of address"], fee_amount=0),
    dict(code="residence_certificate", name_en="Residence Certificate", name_te="నివాస ధృవీకరణ పత్రం",
         department="Revenue Department",
         description_en="Certificate confirming place of residence (sample entry).",
         description_te="నివాస స్థలాన్ని నిర్ధారించే ధృవీకరణ పత్రం (నమూనా).",
         required_fields=COMMON + [_f("years_at_address", "Years living at this address", "ఈ చిరునామాలో నివసిస్తున్న సంవత్సరాలు", "number")],
         required_documents=["Proof of identity", "Proof of address"], fee_amount=0),
    dict(code="birth_certificate", name_en="Birth Certificate", name_te="జనన ధృవీకరణ పత్రం",
         department="Municipal Administration",
         description_en="Registration of a birth and issue of certificate (sample entry).",
         description_te="జననం నమోదు మరియు ధృవీకరణ పత్రం జారీ (నమూనా).",
         required_fields=[_f("child_name", "Child's name", "శిశువు పేరు"),
                          _f("child_date_of_birth", "Child's date of birth", "శిశువు పుట్టిన తేదీ", "date"),
                          _f("place_of_birth", "Place of birth", "పుట్టిన ప్రదేశం"),
                          _f("father_name", "Father's name", "తండ్రి పేరు"),
                          _f("mother_name", "Mother's name", "తల్లి పేరు")],
         required_documents=["Hospital birth record", "Parents' identity proof"], fee_amount=0),
    dict(code="new_ration_card", name_en="New Ration Card", name_te="కొత్త రేషన్ కార్డు",
         department="Civil Supplies Department",
         description_en="Application for a new household ration card (sample entry).",
         description_te="కొత్త కుటుంబ రేషన్ కార్డు కోసం దరఖాస్తు (నమూనా).",
         required_fields=COMMON + [_f("household_members", "Number of household members", "కుటుంబ సభ్యుల సంఖ్య", "number")],
         required_documents=["Proof of identity", "Proof of address", "Household photo"], fee_amount=0),
    dict(code="certificate_copy", name_en="Duplicate Certificate Copy", name_te="నకలు ధృవీకరణ పత్రం",
         department="Revenue Department",
         description_en="Request a duplicate copy of an issued certificate. Sample entry with a TEST FEE of 100.",
         description_te="జారీ చేసిన ధృవీకరణ పత్రం నకలు కోసం అభ్యర్థన. నమూనా, పరీక్ష రుసుము 100.",
         required_fields=[_f("applicant_name", "Applicant full name", "దరఖాస్తుదారు పూర్తి పేరు"),
                          _f("original_reference", "Reference of the original certificate", "అసలు ధృవీకరణ పత్రం రిఫరెన్స్"),
                          _f("reason", "Reason for the copy", "నకలు కోసం కారణం")],
         required_documents=["Proof of identity"], fee_amount=100),
]


def run() -> None:
    cfg = get_settings()
    admin_email = cfg.seed_admin_email.lower()
    generated = None
    with SessionLocal() as db:
        for s in SERVICES:
            if not db.scalar(select(GovernmentService).where(GovernmentService.code == s["code"])):
                db.add(GovernmentService(verification_status="sample_data", **s))
        admin = db.scalar(select(User).where(User.email == admin_email))
        if admin is None:
            admin = User(full_name="Platform Admin", email=admin_email, role="admin", is_verified=True)
            db.add(admin)
        if admin.password_hash is None:  # never overwrites a password that is already set
            pw = cfg.seed_admin_password
            if not pw:
                pw = generated = secrets.token_urlsafe(9)
            admin.password_hash = hash_password(pw)
        db.commit()
    print(f"Seeded {len(SERVICES)} sample services; admin account: {admin_email}")
    if generated:
        print(f"Generated admin password (shown once, change it): {generated}")


if __name__ == "__main__":
    run()
