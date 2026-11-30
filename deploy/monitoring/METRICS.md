# Metrics

Counts only. No metric or label ever holds a person, a Fayda number, a phone number or a loan. Labels carry lender
ids and site names only.

## From FINline (`GET /metrics`, needs FINLINE_METRICS_KEY)

| Metric | Meaning |
| --- | --- |
| `finline_up` | 1 when the service answers |
| `finline_audit_chain_ok` | 1 if the quick audit chain check passed |
| `finline_checks_24h`, `finline_checks_refused_24h` | Checks run and refused in 24 hours |
| `finline_consents_asked_24h`, `finline_consents_given_24h` | Consent requests and approvals in 24 hours |
| `finline_lender_answer_rate{lender}` | Share of questions each lender answered in time, 7 days |
| `finline_disputes_overdue`, `finline_cases_overdue` | Past their answer-by date |
| `finline_incidents_open`, `finline_incident_reports_overdue` | Open incidents; those past the 24-hour report time |
| `finline_members_on` | Lenders and providers switched on |

## From files the jobs, backups and drills write (node-exporter's textfile collector)

| Metric | Written by |
| --- | --- |
| `finline_jobs_last_run_timestamp_seconds`, `finline_jobs_last_exit_code`, `finline_jobs_last_success_timestamp_seconds`, `finline_audit_chain_full_check_ok`, `finline_audit_head_entry` | `deploy/jobs/runner.py` |
| `finline_backup_last_success_timestamp_seconds`, `finline_backup_last_size_bytes` | `deploy/backup.sh` |
| `finline_restore_drill_ok`, `finline_restore_drill_timestamp_seconds` | `deploy/restore_drill.sh` |

The alarms are in `alerts.yml`.
