# The second site

Ethiopian law requires personal data collected in Ethiopia to be stored on a server or data centre in Ethiopia
(Personal Data Protection Proclamation 1321/2024, Art. 22(1)). Both sites must be in Ethiopia.

Site A is the primary: it runs the service. Site B holds a live copy of the database (a PostgreSQL streaming
standby) and its own backups. Only one site writes at a time; two sites writing would split the audit trail.

## Choose: how much can a failover lose?

- **Asynchronous (the default).** Site A never waits for site B. A failover can lose the last few seconds of
  writes: a consent given, a check made. People would have to agree again; nothing wrong is ever shown.
- **Synchronous.** Every write waits until site B has it. Nothing is lost, but if site B is down every write
  waits. Set `synchronous_standby_names` in `postgres/postgresql.conf` only with a reliable link between sites.

Start asynchronous. Decide with the National Bank's sandbox team whether a few seconds' loss is acceptable.

## Set up site B

1. Two servers in Ethiopia, with a private link between them (VPN or leased line). PostgreSQL's port is open only
   on that link, never to the internet.
2. Copy `deploy/` to site B. Use the same `finline.env` as site A: the same FINLINE_SECRET (and every version),
   FINLINE_AUDIT_KEY, FINLINE_SEAL_KEY, FINLINE_PUBLIC_URL, FINLINE_ISSUER_KEY and Vault settings.
3. In site B's `site.env`: `SITE_NAME=b`, `PRIMARY_HOST=<site A's private address>`, the same
   `REPLICATION_PASSWORD`, and the TLS root certificate in `postgres/tls/root.crt`.
4. Make site B a standby (once, before its PostgreSQL first starts):
   `docker compose -f deploy/compose.yml -f deploy/compose.standby.yml --env-file deploy/site.env run --rm --no-deps --entrypoint bash postgres /deploy/postgres/standby-init.sh`
5. Start site B: `docker compose -f deploy/compose.yml -f deploy/compose.standby.yml --env-file deploy/site.env up -d`.
   Only PostgreSQL, the backups and the metrics run there.
6. Check it follows: the `ReplicationBroken` alarm stays quiet, and on site B
   `SELECT status FROM pg_stat_wal_receiver;` says `streaming`.

Keep the public name's DNS time-to-live short (5 minutes) so a failover takes effect quickly.

## Fail over to site B

Do this only when site A is gone, or a person in charge decides to. Never while site A still writes.

1. Make sure site A cannot write: stop its service (`docker compose ... stop finline jobs`), or if it cannot be
   reached, cut it off at the network. Write down the time.
2. On site B, promote the database: `docker compose ... exec -u postgres postgres pg_ctl promote -D /var/lib/postgresql/data`.
3. On site B, start everything with `compose.yml` alone: `docker compose -f deploy/compose.yml --env-file deploy/site.env up -d`.
4. Point the public name at site B.
5. Check: `/health` answers, `python -m finline.jobs` reports `audit_intact: true`, a test check in the test area works.
6. Open an incident (`/operator#incidents`, kind `service_down`). The 24-hour report to the National Bank starts
   when site A went down, not when you noticed.

## Bring the old primary back

Site A must come back as a standby of site B, never as a second primary. Keep a copy of its old data volume for
any investigation, then either rewind it (`pg_rewind`, possible because `wal_log_hints = on`) or empty it and run
`standby-init.sh` with `PRIMARY_HOST` set to site B. Switching back later is a planned failover in the other direction.

Not tested: this guide has not been run on real servers. The first rehearsal is part of the hosting work in Week 2.
