"""Upkeep to run on a timer, for example once an hour:

    python -m finline.jobs

It uses the same settings as the service (see `finline/config.py`) and does these things only:

  1. asks again the lenders that were down during a check (`retry_missed`)
  2. forgets phone and device links not seen for a year
  3. removes sign-in sessions that have ended, and every other expired one-use item (console sessions, Fayda
     sign-in state, wallet nonces, offers and tokens, phone-menu sessions older than an hour)
  4. removes audit entries older than FINLINE_AUDIT_KEEP_DAYS, if that is set; consents, disputes, complaints and
     messages that ended FINLINE_KEEP_CLOSED_DAYS ago, if that is set; fraud reports older than two years
  4a. escalates disputes past their answer-by date to FINline staff, and tells the person
  5. checks the whole audit chain
  6. reports how many rows still use an older key version (remove an old version only at 0)
  7. prints the newest audit entry's hash: keep each one outside this server (another system, or
     write-once storage), so a rewrite of the trail would show even by someone holding the key

It prints what it did as JSON. It exits with code 1 if the audit chain is broken, so the timer
can raise an alarm.
"""
from __future__ import annotations

import json
import sys

from .config import Settings
from .consent import ConsentStore
from .identity import MockFayda
from .service import FinlineService
from .sessions import Sessions

LINK_KEEP_DAYS = 365
# One-use and short-lived items, each with its own end time: console sessions, Fayda sign-in state, wallet nonces,
# the hop back from Fayda's page, wallet offers and access tokens. Phone-menu sessions are kept an hour.
EXPIRING = ("staff_sessions", "fayda_sign_ins", "credential_nonces", "login_tickets", "credential_offers", "credential_tokens")


def purge_expired(db) -> dict:
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    have = db.tables()
    out = {t: db.execute(f"DELETE FROM {t} WHERE expires_at <= ?", (now.isoformat(),)).rowcount for t in EXPIRING if t in have}
    if "menu_sessions" in have:
        out["menu_sessions"] = db.execute("DELETE FROM menu_sessions WHERE at < ?", ((now - timedelta(hours=1)).isoformat(),)).rowcount
    return out


def run(service: FinlineService, sessions: Sessions, *, audit_keep_days: int | None = None,
        keep_closed_days: int | None = None, seal_key: str | None = None) -> dict:
    from .notify import Notifier
    from .retention import purge_closed
    overdue = service.store.escalate_overdue()   # disputes past their answer-by date: staff and the person are told
    inbox = Notifier(service.store.db)
    for d in overdue:
        inbox.post(d["fin_key"], "dispute_overdue", lender=getattr(service.lenders.get(d["lender_id"]), "name", d["lender_id"]))
    from .integrations import Integrations
    hooks = Integrations(service.store.db, service.keyring.secret if seal_key is None else seal_key)
    out = {"webhooks": hooks.deliver_due(500),   # retries of deliveries that failed
           "disputes_escalated": len(overdue),
           "fraud_reports_lapsed": service.network.purge_reports(),
           "ended_items_removed": purge_closed(service.store.db, keep_closed_days) if keep_closed_days else {},
           "lenders_back": service.retry_missed(),
           "links_forgotten": service.network.purge(LINK_KEEP_DAYS),
           "sessions_removed": sessions.purge(),
           "fayda_details_deleted": service.shares.purge_expired(),   # details no lender collected within a day
           "expired_items_removed": purge_expired(service.store.db),
           "audit_entries_removed": service.store.purge(audit_keep_days) if audit_keep_days else 0}
    out["audit_intact"] = service.store.verify_audit_chain()
    out["rows_on_old_keys"] = service.rows_on_old_keys()
    out["audit_head"] = service.store.head()   # copy this somewhere the database's owner cannot change
    return out


def main(argv: list[str] | None = None) -> int:
    settings = Settings.from_env()
    if settings.demo:
        print("Jobs run against a real database. Set FINLINE_SECRET, FINLINE_DB and FINLINE_DEMO=0.", file=sys.stderr)
        return 2
    from .identity import KeyRing
    store = ConsentStore(settings.db_path, chain_key=KeyRing(settings.secret).audit_key())
    # The jobs never ask anyone for a code, so the identity check is not needed here.
    service = FinlineService(store, MockFayda(), settings.secret)
    for connector in settings.lenders:
        service.register_lender(connector)
    result = run(service, Sessions(store.db, settings.secret), audit_keep_days=settings.audit_keep_days,
                 keep_closed_days=settings.keep_closed_days, seal_key=settings.seal_key)
    print(json.dumps(result, indent=2))
    return 0 if result["audit_intact"] else 1


if __name__ == "__main__":
    sys.exit(main())
