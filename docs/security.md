# CIPHER — Security, Privacy & AI Safety Architecture

> [!CAUTION]
> **This repository is public.** Zero secrets, credentials, raw grievance datasets, citizen PII, real case narratives, evidence files, unredacted logs, or sensitive model artifacts may ever be committed.

## 1. Repository & Data Hygiene

1. **Allowlist-Only Imports**: Reference artifacts from `~/Downloads/CIPHER` are imported strictly by explicit allowlist ([migration-manifest.md](migration-manifest.md)). Raw datasets, narratives, evidence, and PDFs are excluded.
2. **Defense-in-Depth Beyond `.gitignore`**: [.gitignore](../.gitignore) excludes `.env*`, keys, `datasets/`, `evidence/`, `uploads/`, `logs/`, `ml/artifacts/`, and `graphify-out/`, **and** contributors must inspect `git diff --cached` before every commit.
3. **External AI Provider Boundary**: Sensitive citizen/case PII and restricted case narratives (`CSAM_CRITICAL`, `SEXUAL_ABUSE_SENSITIVE`, `WOMEN_SAFETY_SENSITIVE`) must **never** be transmitted to external third-party AI APIs.

## 2. Least-Privilege Access Control (RBAC + ABAC)

- **Server-Side Enforcement (`CASE-M22-02`)**: Frontend visibility (`CASE-M22-01`) only hides unavailable UI controls; every API route, field projection, evidence download, and export executes a server-side policy guard checking:
  1. **Role (`RBAC`)**: `ROLE_CITIZEN`, `ROLE_INTAKE_TRIAGE_OFFICER`, `ROLE_CYBER_OFFICER`, `ROLE_FINANCIAL_CELL`, `ROLE_WOMEN_SAFETY_OFFICER`, `ROLE_CHILD_SAFEGUARDING_OFFICER`, `ROLE_SENSITIVE_CONTENT_SPECIALIST`, `ROLE_DISTRICT_ADMIN`, `ROLE_SUPERVISOR`.
  2. **Attributes (`ABAC`)**: `access_policies` per `workspace_id`, `department_id`, `jurisdiction_id`, `clearance_level`, and `is_restricted` / `sensitivity_flags`.
- **Complainant PII Masking (`CASE-M02-06`)**: Contact phone/email, financial account/UTR IDs, and restricted complainant identities are masked server-side unless the caller holds explicit permission and (where required) logs an override/access reason.
- **Export Redaction (`CASE-M21-05`)**: PDF/report exports redact PII and restricted evidence references according to caller clearance; restricted safeguarding queues disable public export (`NO_PUBLIC_EXPORT`).

## 3. Mock Authentication vs. Production Authentication

- **Mock Auth (`D04` Dev/Test Only)**: Uses explicitly fictional officer personas (`FOUND-11`), non-production demo flags (`is_demo`), and local test tokens to validate RBAC/ABAC UI and API behavior. **Mock authentication provides ZERO production security** and must be disabled/blocked whenever production environment mode is active (`PROP-15`).
- **Production Auth**: Requires signed, short-lived JWTs with refresh rotation, strong password/MFA or institutional SSO/OAuth2 integration, HTTPS-only cookies/headers, and rate limiting.

## 4. Human Authorization & AI Untrusted-Data Boundary

- **AI Outputs Are Untrusted Data**: Classification predictions, summaries, entity extractions, priority suggestions, duplicate candidates, and action recommendations (`M04`, `M06`, `M09`, `M10`, `M14`) are treated strictly as untrusted advisory inputs validated by Pydantic schemas.
- **No Autonomous Sensitive Actions (`CASE-M14-07`)**: AI never updates case status, assigns officers, transfers jurisdiction, triggers citizen communication, merges/closes duplicates, overrides SLA/priority, or closes cases without explicit human confirmation (`CASE-M22-07`).
- **Tamper-Resistant Audit Trail (`M19`)**: All `ALLOW`/`DENY` policy decisions, human overrides (with mandatory reason `CASE-M19-05`), AI recommendation decisions, and evidence accesses write immutable records to `audit_logs`.

## 5. Evidence Security (`M07`)

- Upload validation (`PROP-08`): MIME allowlist, size limit (10 MB V1 baseline), SHA-256 checksum (`PROP-06`), and malware scan gating (`scan_status == CLEAN`) before preview.
- Time-limited signed download URLs; restricted CSAM/sexual-content evidence blocks inline preview without safeguarding clearance (`ZERO_EVIDENCE_PREVIEW_WITHOUT_CLEARANCE`).
