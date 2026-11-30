# Running FINline

For the people who run FINline at its sites. Plain steps; each alarm in `deploy/monitoring/alerts.yml` points here.
The commands assume `deploy/` at site A, settings in `deploy/site.env` and `deploy/finline.env` (never committed).
Short form used below: `dc` = `docker compose -f deploy/compose.yml --env-file deploy/site.env`.

Not yet done on real servers: these steps are written from the code and the compose files, and checked only on a
laptop. The first real run is part of Week 2's hosting work.

## Start, stop, look

- Start: `dc up -d --build`. Monitoring too: `dc --profile monitoring up -d`.
- Stop the service only: `dc stop finline jobs`. Everything: `dc down` (the data volumes stay).
- Health: `curl -s https://<public name>/health`. Logs: `dc logs --tail 200 finline`.
- Logs never hold Fayda numbers, codes or loan details. If you ever see one, open a security incident.

## Upgrade

1. Read the HANDOFF note for the new version: new settings, and any table change.
2. Take a backup (below).
3. Set `FINLINE_VERSION` in `site.env` to the new version, then `dc up -d --build finline jobs`.
4. Check `/health` and the jobs report. To roll back, set the old version and run step 3 again. Tables only ever
   gain columns, so an older version still runs on them.

## Rotate the secret

FINLINE_SECRET makes every fingerprint. Never change it in place: that loses everyone's records.

1. Add `FINLINE_SECRET_V2=<new value>` at both sites, restart. New fingerprints use version 2; each person moves
   to it when next seen.
2. Watch `rows_on_old_keys` in the jobs report (`/state/jobs-last.json`). Remove the old version only at 0.
3. Keep the oldest secret for as long as the audit trail it signed is kept, unless FINLINE_AUDIT_KEY is set.

## Move the fingerprint key to Vault

Set `FINLINE_VAULT_ADDR`, `FINLINE_VAULT_TOKEN`, `FINLINE_VAULT_KEY` and `FINLINE_VAULT_RING_VERSION` (2 or more,
never changed afterwards), at both sites. Restart. The Vault key becomes the newest version; records move to it
lazily, as with a rotation. The jobs runner renews the token. The dev Vault in compose is for trying this only.

## Take a backup

Backups run every day by themselves (`backup` service). By hand: `dc exec backup bash /deploy/backup.sh`.
Each backup is encrypted to the keys in `BACKUP_AGE_RECIPIENTS`; the private key is kept off the server, by two
named people. Copy backups to the other site as well: site B also backs up its own copy.

## Restore a backup

1. Pick the file in the `backups` volume. You need the private key file.
2. `dc run --rm -v /path/to/identity.txt:/run/keys/backup-identity.txt:ro ops bash /deploy/restore.sh <file> finline_restore`
3. Check it: `dc run --rm ... ops python /deploy/drill_verify.py postgresql://...@db:5432/finline_restore`.
4. Only then switch the service to it (`FORCE_LIVE=1` restores over `finline`; stop the service first).
   Open an incident: a restore means data written since the backup is gone.

## Fail over

See `deploy/second-site.md`.

## A lender is not answering

The alarm `LenderAnswerRateLow`, or the operator Live page shows a lender under 80%.
1. Check the lender's address from the server (`dc exec finline python -c "import httpx; ..."`) or ask its
   technical contact (onboarding documents).
2. Checks still work: the lender is listed as not reached, and the jobs retry it every hour.
3. Below 80% for the month it earns no share. Tell its manager early.
4. If its link is down for long, consider switching it off in `/operator#members` (its keys and staff stop).

## Incident

Anything that exposed data, stopped the service, broke the audit trail, or let someone see what they should not.
1. Open it at once: `/operator#incidents`. The 24-hour clock for the report to the National Bank starts (sandbox
   directive FS/01/2026, as `docs/sandbox/` states it). Whom to send it to at the National Bank: not yet confirmed.
2. Stop the harm first: switch a member off, lock keys (`new key`), stop the service if needed.
3. Add a note for each step. "Draft the report" writes the first version; a person checks and sends it, then marks
   it reported.
4. If personal data was exposed, the Ethiopian Communications Authority must also be told within 72 hours
   (Proclamation 1321/2024 Art. 43; read with a lawyer), and the people affected (Art. 44).
5. Close it with the outcome, and write what will stop it happening again.

## Daily checks

- No alarm is firing. The operator Live page: nobody waiting to be switched on too long, no overdue disputes.
- The jobs report says `audit_intact: true`. The newest audit head was copied off the server.

## Weekly checks

- The restore drill passed (`dc --profile ops run --rm ops`, or the `RestoreDrillFailed` alarm stays quiet).
- The weekly report went to FaydaVerse and each lender (`/operator#reports`).
- Security updates for the images: rebuild with `--pull`, then follow "Upgrade".
