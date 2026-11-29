"""The FINline connector: a small program a lender runs in its own office.

For lenders whose systems can only produce a daily file (many microfinance institutions). The file
never leaves the lender's building. This program reads it there and answers FINline's questions
one person at a time, over HTTPS, exactly as a lender with a live link does. FINline keeps no copy.

    FINLINE_CONNECTOR_KEY=<the key FINline will send> \\
    python -m finline.connector_server --file loans.csv --lender-id mfi-c \\
        --port 8443 --ssl-keyfile key.pem --ssl-certfile cert.pem \\
        [--profile profile.json] \\
        [--publish https://finline.example.et --publish-key-env FINLINE_MANAGER_KEY]

The file has the daily-file columns (see README, "A lender's daily file"), or any other layout its own
system makes, read through a profile (`--profile`, made with `python -m finline.importer suggest` or the
lender console's "Check a file" page, and corrected by the lender). The program re-reads it
when it changes. With --publish it also sends the lender's customer list (Fayda numbers, which
FINline turns into fingerprints on arrival) after each read, and takes off people who left the
file, so FINline asks this lender only about its own customers.

It logs counts only, never a Fayda number or a loan.
"""
from __future__ import annotations

import argparse
import hmac
import logging
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import importer
from .connectors import CsvLender
from .identity import valid_fin

log = logging.getLogger("finline.connector")
PUBLISH_BATCH = 50_000


class RecordsRequest(BaseModel):
    fin: str = Field(max_length=12)


class FileSource:
    """The lender's daily file, read again whenever it changes on disk."""

    def __init__(self, path: str | Path, lender_id: str, profile: str | Path | dict | None = None) -> None:
        self.path, self.lender_id = Path(path), lender_id
        self.profile = importer.load_profile(profile)   # read once: a profile changes only when the lender changes it
        self._lock = threading.Lock()
        self._mtime: float | None = None
        self._lender: CsvLender | None = None
        self.reloaded = 0
        self.refresh()

    def refresh(self) -> bool:
        """Read the file again if it changed. A broken new file is refused and the last good one kept."""
        mtime = self.path.stat().st_mtime
        with self._lock:
            if mtime == self._mtime:
                return False
            lender = CsvLender(self.lender_id, self.lender_id, self.path, profile=self.profile)   # raises on a broken file
            self._lender, self._mtime = lender, mtime
            self.reloaded += 1
        log.info("Daily file read: %d people, %d rows with problems (see `python -m finline.importer check`).",
                 len(self.people()), lender.problem_rows)
        return True

    def fetch(self, fin: str) -> list:
        with self._lock:
            return self._lender.fetch(fin) if self._lender else []

    def people(self) -> list[str]:
        with self._lock:
            return sorted(self._lender._loans) if self._lender else []


def create_connector_app(source: FileSource, api_key: str) -> FastAPI:
    if len(api_key) < 24:
        raise ValueError("Use a connector key of at least 24 characters.")
    app = FastAPI(title="FINline connector", docs_url=None, redoc_url=None, openapi_url=None)

    def authorised(authorization: str) -> None:
        if not hmac.compare_digest(authorization.removeprefix("Bearer ").strip(), api_key):
            raise HTTPException(401, {"code": "bad_key", "message": "Unknown key."})

    @app.post("/records")
    def records(body: RecordsRequest, authorization: str = Header(default="")) -> dict:
        authorised(authorization)
        if not valid_fin(body.fin):
            raise HTTPException(422, {"code": "bad_fin", "message": "A Fayda number is 12 digits."})
        try:
            source.refresh()
        except (OSError, ValueError) as exc:
            log.error("The new daily file could not be read; answering from the last good one: %s", type(exc).__name__)
        return {"loans": [l.to_dict() for l in source.fetch(body.fin)]}

    @app.get("/health")
    def health() -> dict:
        return {"ok": True, "people": len(source.people()), "reloads": source.reloaded}

    return app


def publish(source: FileSource, finline_url: str, manager_key: str, before: set[str] | None = None,
            transport=None) -> set[str]:
    """Send the customer list to FINline: who is new, and who has left. Returns the list now published."""
    import httpx
    now = set(source.people())
    before = before or set()
    added, removed = sorted(now - before), sorted(before - now)
    with httpx.Client(transport=transport, timeout=30) as c:
        for i in range(0, max(len(added), len(removed), 1), PUBLISH_BATCH):
            body = {"fins": added[i:i + PUBLISH_BATCH], "remove": removed[i:i + PUBLISH_BATCH]}
            if not body["fins"] and not body["remove"]:
                break
            r = c.post(f"{finline_url.rstrip('/')}/v1/lender/directory", json=body, headers={"X-Lender-Key": manager_key})
            r.raise_for_status()
    log.info("Customer list sent: %d added, %d removed.", len(added), len(removed))
    return now


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Answer FINline from a daily file that stays in your building.")
    p.add_argument("--file", required=True)
    p.add_argument("--lender-id", required=True)
    p.add_argument("--port", type=int, default=8443)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--ssl-keyfile")
    p.add_argument("--ssl-certfile")
    p.add_argument("--key-env", default="FINLINE_CONNECTOR_KEY")
    p.add_argument("--profile", help="how to read a file in your own layout (JSON, see finline/importer.py)")
    p.add_argument("--publish")
    p.add_argument("--publish-key-env", default="FINLINE_MANAGER_KEY")
    a = p.parse_args(argv)
    if not (a.ssl_keyfile and a.ssl_certfile):
        raise SystemExit("Give --ssl-keyfile and --ssl-certfile: FINline talks to lenders over HTTPS only.")
    source = FileSource(a.file, a.lender_id, a.profile)
    app = create_connector_app(source, os.environ.get(a.key_env, ""))
    if a.publish:
        published: set[str] = set()

        def keep_publishing() -> None:
            nonlocal published
            while True:
                try:
                    source.refresh()
                    if set(source.people()) != published:
                        published = publish(source, a.publish, os.environ.get(a.publish_key_env, ""), published)
                except Exception as exc:          # keep answering even when FINline cannot be reached
                    log.error("Could not send the customer list: %s", type(exc).__name__)
                threading.Event().wait(600)
        threading.Thread(target=keep_publishing, daemon=True).start()
    import uvicorn
    uvicorn.run(app, host=a.host, port=a.port, ssl_keyfile=a.ssl_keyfile, ssl_certfile=a.ssl_certfile)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
