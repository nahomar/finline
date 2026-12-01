"""How long FINline keeps things, told to people; deletion on request; and deletion by age.

The Personal Data Protection Proclamation (No. 1321/2024) gives people the right to be told how long their data is
kept (Art. 24(1)(i), 25(1)(d)) and, with exceptions, to have it erased (Art. 28). This module is how FINline does
both. The periods that the code does not fix yet are set by staff with a lawyer (FINLINE_KEEP_CLOSED_DAYS); until
then nothing is deleted by age and people are told so.

Erasure on request deletes what FINline can delete at once, and says what it must keep and why: the audit trail is
the proof of every consent the person gave (Art. 8(5)) and of who looked; an open dispute or complaint is still
being answered; a lock protects the person; pilot records belong to a study the person was told about. A lawyer
must confirm these exceptions (Art. 28(3)) before real use.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

PROPOSED_DAYS = 730   # the licence pack's proposal: 2 years after a consent, dispute or case ends


def _now() -> datetime:
    return datetime.now(timezone.utc)


def periods(keep_closed_days: int | None, audit_keep_days: int | None) -> list[dict]:
    """What FINline keeps about a person and for how long, as i18n keys and values for the person's screen."""
    closed = {"days": keep_closed_days} if keep_closed_days else {"days": PROPOSED_DAYS, "proposed": True}
    return [
        {"key": "keep.loans"},
        {"key": "keep.fayda_details"},
        {"key": "keep.sign_in"},
        {"key": "keep.phone_links"},
        {"key": "keep.closed" if keep_closed_days else "keep.closed_unset", "days": closed["days"]},
        {"key": "keep.audit" if audit_keep_days else "keep.audit_unset", "days": audit_keep_days},
    ]


def purge_closed(db, days: int) -> dict:
    """Delete consents, disputes and cases that ended more than `days` ago, with the rows that belong to them.
    Never an open dispute or case, a consent still in force, or anything the audit trail holds."""
    cut = (_now() - timedelta(days=days)).isoformat()
    have = db.tables()
    out = {}
    with db.transaction():
        if "consents" in have:
            gone = [r["id"] for r in db.execute("SELECT id FROM consents WHERE expires_at < ? OR (status = 'revoked' AND created_at < ?)",
                                                (cut, cut))]
            for table in ("alert_state", "identity_shares"):
                if table in have and gone:
                    db.execute(f"DELETE FROM {table} WHERE consent_id IN ({', '.join('?' * len(gone))})", gone)
            out["consents"] = db.execute("DELETE FROM consents WHERE expires_at < ? OR (status = 'revoked' AND created_at < ?)",
                                         (cut, cut)).rowcount
        if "disputes" in have:
            out["disputes"] = db.execute("DELETE FROM disputes WHERE status != 'open' AND answered_at < ?", (cut,)).rowcount
        if "cases" in have:
            gone = [r["id"] for r in db.execute("SELECT id FROM cases WHERE status = 'closed' AND closed_at < ?", (cut,))]
            if gone:
                db.execute(f"DELETE FROM case_events WHERE case_id IN ({', '.join('?' * len(gone))})", gone)
            out["cases"] = db.execute("DELETE FROM cases WHERE status = 'closed' AND closed_at < ?", (cut,)).rowcount
        if "inbox" in have:
            out["messages"] = db.execute("DELETE FROM inbox WHERE created_at < ?", (cut,)).rowcount
    return out


def erase(db, fin_keys: list[str]) -> dict:
    """Delete what FINline can delete at once about one person; say what stays and why."""
    if not fin_keys:
        return {"deleted": {}, "kept": []}
    marks = ", ".join("?" * len(fin_keys))
    have = db.tables()
    deleted: dict[str, int] = {}
    kept: list[str] = []
    now = _now().isoformat()
    with db.transaction():
        def drop(name: str, table: str, where: str = "", args: tuple = ()) -> None:
            if table in have:
                deleted[name] = db.execute(f"DELETE FROM {table} WHERE fin_key IN ({marks}){where}", (*fin_keys, *args)).rowcount
        drop("language", "languages")
        drop("messages", "inbox")
        drop("text_message_log", "text_messages")
        drop("ended_fraud_alerts", "fraud_alerts", " AND until <= ?", (now,))
        drop("ended_signed_records", "credentials", " AND (expires_at <= ? OR revoked_at IS NOT NULL)", (now,))
        if "consents" in have:
            ended = [r["id"] for r in db.execute(f"SELECT id FROM consents WHERE fin_key IN ({marks}) AND "
                                                  "(status = 'revoked' OR expires_at <= ?)", (*fin_keys, now))]
            for table in ("alert_state", "identity_shares"):
                if table in have and ended:
                    db.execute(f"DELETE FROM {table} WHERE consent_id IN ({', '.join('?' * len(ended))})", ended)
            if ended:
                db.execute(f"DELETE FROM consents WHERE id IN ({', '.join('?' * len(ended))})", ended)
            deleted["ended_consents"] = len(ended)
            if db.execute(f"SELECT 1 FROM consents WHERE fin_key IN ({marks}) LIMIT 1", fin_keys).fetchone():
                kept.append("keep.why_live_consents")
        # phone and device links warn lenders of shared handsets (fraud rings): kept while a lender may still check
        if "links" in have:
            if "consents" in have and db.execute(f"SELECT 1 FROM consents WHERE fin_key IN ({marks}) LIMIT 1", fin_keys).fetchone():
                kept.append("keep.why_fraud_links")
            else:
                drop("phone_and_device_links", "links")
        if "disputes" in have:
            deleted["answered_disputes"] = db.execute(f"DELETE FROM disputes WHERE fin_key IN ({marks}) AND status = 'corrected'",
                                                      fin_keys).rowcount
            if db.execute(f"SELECT 1 FROM disputes WHERE fin_key IN ({marks}) AND status = 'upheld' LIMIT 1", fin_keys).fetchone():
                kept.append("keep.why_upheld_disputes")
            if db.execute(f"SELECT 1 FROM disputes WHERE fin_key IN ({marks}) AND status = 'open' LIMIT 1", fin_keys).fetchone():
                kept.append("keep.why_open_disputes")
        if "cases" in have and db.execute(f"SELECT 1 FROM cases WHERE fin_key IN ({marks}) AND status != 'closed' LIMIT 1",
                                          fin_keys).fetchone():
            kept.append("keep.why_open_cases")
        if "freezes" in have and db.execute(f"SELECT 1 FROM freezes WHERE fin_key IN ({marks}) LIMIT 1", fin_keys).fetchone():
            kept.append("keep.why_lock")
        if "applications" in have and db.execute(f"SELECT 1 FROM applications WHERE fin_key IN ({marks}) LIMIT 1", fin_keys).fetchone():
            kept.append("keep.why_pilot")
        kept.append("keep.why_audit")
        if "directory" in have and db.execute(f"SELECT 1 FROM directory WHERE fin_key IN ({marks}) LIMIT 1", fin_keys).fetchone():
            kept.append("keep.why_lenders_list")
    return {"deleted": {k: v for k, v in deleted.items() if v}, "kept": kept}
