# SLA_POLICY_SPECIFICATION.md — CIPHER B06 SLA Policy & Escalation Specification

## 1. Policy Provenance & Honesty Boundary
- **Current Catalog:** `shared/configs/sla/sla_policies.v1.json` (`policy_provenance = "DEMONSTRATION"`, `is_verified_official_policy = false`).
- **No Fabricated Statutory Deadlines:** All durations currently configured (`24h` Cyber Financial Fraud, `72h` Cybercrime default, `12h` Restricted CSAM, `24h` Child Protection default, `48h` Women Safety default, `120h` Property Theft default) are explicitly labelled **demonstration policies** for engineering validation.
- **Missing Policy Behavior:** Any domain/category lacking a configured policy with `effective_from <= clock_started_at` evaluates to `sla_state = "UNAVAILABLE"` and `availability_status = "UNAVAILABLE"` without inventing arbitrary deadlines.

## 2. Deterministic UTC Calculations
All timestamps are normalized to timezone-aware UTC (`datetime(..., tzinfo=UTC)`):
- `original_deadline_at = clock_started_at + resolution_deadline_hours` (immutable once established; preserved across extensions)
- `effective_deadline_at = original_deadline_at + cumulative_paused_seconds + approved_extension_hours`
- `current_stage_deadline_at = clock_started_at + stage_deadlines_hours[workflow_stage_id] + cumulative_paused_seconds`
- `elapsed_hours = max(0, (eval_time - clock_started_at) - cumulative_paused_seconds) / 3600`
- `remaining_hours = (effective_deadline_at - eval_time) / 3600`
- `overdue_hours = max(0, -remaining_hours)`
- `time_consumed_pct = (active_elapsed_seconds / total_budget_seconds) * 100`

### State Precedence
1. `UNAVAILABLE` — no matching policy
2. `COMPLETED` — grievance `status in {"RESOLVED", "CLOSED"}`
3. `PAUSED` — active authorized pause (`is_paused = true`)
4. `BREACHED` — `remaining_hours < 0`
5. `AT_RISK` — `time_consumed_pct >= warning_threshold_pct`
6. `ON_TRACK` — otherwise

## 3. Rule-Based Escalation Triggers (Deduplicated)
Distinct from emergency priority (`is_emergency`) and grievance severity:
- `BREACHED_DEADLINE`: `sla_state == "BREACHED"` (deduped by `effective_deadline_at`)
- `APPROACHING_DEADLINE`: `sla_state == "AT_RISK"` (deduped by `effective_deadline_at`)
- `STAGE_DELAY`: `stage_overdue == true` (deduped by `workflow_stage_id` + `current_stage_deadline_at`)
- `UNASSIGNED_APPROACHING`: `assigned_officer_id is None` and `0 <= remaining_hours <= unassigned_warning_hours`

Escalations never autonomously close cases, alter consequential priority, or transfer jurisdiction.

## 4. Permission Matrix & ML Separation
- **Request Extension:** `can_update_status=True` (excluding `ROLE_READONLY_AUDITOR`).
- **Pause / Resume / Approve or Reject Extension / Acknowledge or Resolve Escalation:** `can_manage_sla=True` (supervisory personas only; ordinary investigators cannot self-approve or bypass SLA).
- **ML Prediction Separation:** Official SLA deadlines are never derived from ML runtime `2.1.2-t14-r1`, and synthetic research preview probabilities are never presented as operational SLA breach probabilities (`CASE-M12-04` remains `BLOCKED`).
