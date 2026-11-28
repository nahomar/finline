"""Device and network signals: catching fraud rings.

How fraud rings work in Ethiopia (Federal Police case, October 2026): 37 people used 114
phones and 478 SIM cards registered under other people's names to defraud 658 victims of
more than 200 million birr. The tell-tale sign is many identities tied to few phones.

A lender may send, with a request, the phone number and a device identifier it saw. This
module keeps only keyed fingerprints of them (never the number or the identifier itself),
links people who share a phone or device, and looks for:

  SHARED_DEVICE / SHARED_PHONE  one phone or number used with several Fayda numbers
  MANY_DEVICES                  one person appearing on many phones in a short time
  RING                          a group of people connected through shared phones
  RING_HAS_FRAUD                ... that includes someone a lender has reported for fraud
  NEW_SIM                       the SIM was replaced days ago (a sign of SIM-swap theft)

Ethiopian households often share one phone, so two or three people on a phone is treated as
normal and only noted. Thresholds are set for that. Signals warn a person to look closer;
they never change the score and never refuse anyone.

Not yet checked on real data: no public file holds device links. The thresholds are a
starting position to be tuned in the pilot.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone

from .identity import KeyRing
from .monitor import Signal

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    fin_key TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('device', 'phone')),
    value TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    PRIMARY KEY (fin_key, kind, value)
);
CREATE INDEX IF NOT EXISTS links_by_value ON links (kind, value);
CREATE TABLE IF NOT EXISTS shared_points (
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    PRIMARY KEY (kind, value)
);
CREATE TABLE IF NOT EXISTS fraud_reports (
    fin_key TEXT NOT NULL,
    lender_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    ts TEXT NOT NULL,
    PRIMARY KEY (fin_key, lender_id)
);
"""

HOUSEHOLD = 3        # up to this many people on one phone is ordinary
SHARED_WARN = 4      # this many or more is a warning
MANY_DEVICES = 4     # one person on this many phones within WINDOW_DAYS
RING_SIZE = 6        # a connected group this large is flagged
RING_SEARCH_CAP = 300
WINDOW_DAYS = 30
NEW_SIM_DAYS = 7


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Network:
    def __init__(self, db, secret: "str | dict | KeyRing") -> None:
        self.db, self.keyring = db, KeyRing(secret)
        self.db.executescript(SCHEMA)

    @staticmethod
    def _clean(kind: str, raw: str) -> str:
        return f"{kind}:" + "".join(ch for ch in raw if ch.isalnum()).lower()

    def _hash(self, kind: str, raw: str) -> str:
        return self.keyring.fingerprint(self._clean(kind, raw))

    def _move_to_newest_key(self, kind: str, raw: str) -> None:
        """When a phone or device is seen again after a new key version, move its old fingerprints."""
        if not self.keyring.rotated:
            return
        new, *old = self.keyring.all_fingerprints(self._clean(kind, raw))
        with self.db.transaction():
            for table in ("links", "shared_points"):
                self.db.move_key(table, "value", new, old, extra=("kind", kind))

    # ---- recording -------------------------------------------------------------------
    def observe(self, fin_key: str, *, device_id: str | None = None, phone: str | None = None,
                at: datetime | None = None) -> None:
        ts = (at or _now()).isoformat()
        for kind, raw in (("device", device_id), ("phone", phone)):
            if raw and raw.strip():
                self._move_to_newest_key(kind, raw)
                self.db.execute(
                    "INSERT INTO links VALUES (?,?,?,?,?) ON CONFLICT(fin_key, kind, value) DO UPDATE SET last_seen = excluded.last_seen",
                    (fin_key, kind, self._hash(kind, raw), ts, ts))
        self.db.commit()

    def register_shared_point(self, lender_id: str, *, device_id: str | None = None, phone: str | None = None) -> None:
        """A branch tablet, a kiosk or a mobile-money agent's phone serves hundreds of customers.
        Registered ones are left out of the sharing and ring signals."""
        for kind, raw in (("device", device_id), ("phone", phone)):
            if raw and raw.strip():
                self._move_to_newest_key(kind, raw)
                self.db.execute("INSERT INTO shared_points VALUES (?,?,?) ON CONFLICT DO NOTHING", (kind, self._hash(kind, raw), lender_id))
        self.db.commit()

    def purge(self, older_than_days: int = 365) -> int:
        """Forget phone and device links not seen for a year. The graph must not become a permanent map of who knows whom."""
        cut = (_now() - timedelta(days=older_than_days)).isoformat()
        cur = self.db.execute("DELETE FROM links WHERE last_seen < ?", (cut,))
        self.db.commit()
        return cur.rowcount

    def report_fraud(self, fin_key: str, lender_id: str, reason: str) -> None:
        self.db.execute("INSERT INTO fraud_reports VALUES (?,?,?,?) ON CONFLICT (fin_key, lender_id) "
                        "DO UPDATE SET reason = excluded.reason, ts = excluded.ts",
                        (fin_key, lender_id, reason.strip(), _now().isoformat()))
        self.db.commit()

    def is_reported(self, fin_key: str) -> bool:
        return self.db.execute("SELECT 1 FROM fraud_reports WHERE fin_key = ?", (fin_key,)).fetchone() is not None

    # ---- the graph -------------------------------------------------------------------
    def _values_of(self, fin_key: str) -> list[tuple[str, str]]:
        return [(r["kind"], r["value"]) for r in self.db.execute(
            "SELECT kind, value FROM links l WHERE fin_key = ? AND NOT EXISTS "
            "(SELECT 1 FROM shared_points s WHERE s.kind = l.kind AND s.value = l.value)", (fin_key,))]

    def _people_on(self, kind: str, value: str) -> list[str]:
        return [r["fin_key"] for r in
                self.db.execute("SELECT fin_key FROM links WHERE kind = ? AND value = ?", (kind, value))]

    def ring(self, fin_key: str) -> set[str]:
        """Everyone connected to this person through shared phones or numbers (search is capped)."""
        seen, queue = {fin_key}, deque([fin_key])
        while queue and len(seen) < RING_SEARCH_CAP:
            person = queue.popleft()
            for kind, value in self._values_of(person):
                for other in self._people_on(kind, value):
                    if other not in seen:
                        seen.add(other)
                        queue.append(other)
        return seen

    # ---- signals ---------------------------------------------------------------------
    def signals(self, fin_key: str, *, sim_changed_days: int | None = None, at: datetime | None = None) -> list[Signal]:
        out: list[Signal] = []
        worst = {"device": 0, "phone": 0}
        for kind, value in self._values_of(fin_key):
            worst[kind] = max(worst[kind], len(self._people_on(kind, value)))
        for kind, code, word in (("device", "SHARED_DEVICE", "phone handset"), ("phone", "SHARED_PHONE", "phone number")):
            n = worst[kind]
            if n >= SHARED_WARN:
                out.append(Signal(code, "warning", f"{n} different Fayda numbers have used the same {word}."))
            elif n > 1:
                out.append(Signal(code, "note", f"{n} people share this {word}. Common within a household."))

        since = ((at or _now()) - timedelta(days=WINDOW_DAYS)).isoformat()
        devices = self.db.execute(
            "SELECT COUNT(*) AS n FROM links WHERE fin_key = ? AND kind = 'device' AND last_seen >= ?",
            (fin_key, since)).fetchone()["n"]
        if devices >= MANY_DEVICES:
            out.append(Signal("MANY_DEVICES", "warning",
                              f"This person appeared on {devices} different handsets in {WINDOW_DAYS} days."))

        group = self.ring(fin_key)
        reported = [p for p in group if p != fin_key and self.is_reported(p)]
        if reported:
            out.append(Signal("RING_HAS_FRAUD", "warning",
                              f"Linked through shared phones to {len(reported)} "
                              f"{'person' if len(reported) == 1 else 'people'} reported for fraud."))
        if len(group) >= RING_SIZE:
            size = f"{len(group)}" if len(group) < RING_SEARCH_CAP else f"at least {RING_SEARCH_CAP}"
            out.append(Signal("RING", "warning", f"Part of a group of {size} people connected by shared phones."))
        if self.is_reported(fin_key):
            out.append(Signal("REPORTED", "warning", "A lender has reported this person for fraud."))

        if sim_changed_days is not None and 0 <= sim_changed_days <= NEW_SIM_DAYS:
            out.append(Signal("NEW_SIM", "warning",
                              f"The SIM card was replaced {sim_changed_days} day{'s' if sim_changed_days != 1 else ''} ago. "
                              "Confirm the person in another way before relying on a code sent to this number."))
        return out
