# CIPHER Citizen Communication & Provider Specification (B08)

## 1. Environment Configuration & Secret Boundaries
- `CIPHER_COMM_EXTERNAL_DELIVERY_ENABLED` (`bool`, default `false`)
- `CIPHER_COMM_PROVIDER_MODE` (`"disabled" | "local_test"`, default `"disabled"`; `local_test` is rejected on startup when `CIPHER_ENV` is `staging` or `production`)
- `CIPHER_COMM_MAX_DELIVERY_RETRIES` (`int`, default `3`, range `1..10`)
- `CIPHER_COMM_WEBHOOK_HMAC_SECRET` (optional secret for `X-Cipher-Webhook-Signature`; webhook fails closed `503` when unset, `403` on invalid signature)
- `CIPHER_COMM_CITIZEN_PORTAL_HMAC_SECRET` (optional secret for `X-Cipher-Portal-Signature`; citizen response endpoint fails closed `503` when unset, `403` on invalid signature or `citizen_identifier` mismatch)

## 2. Provider Architecture
- **`INTERNAL_PORTAL` (`INTERNAL_PORTAL_INBOX`):** Always available; records citizen-visible portal thread items (`delivery_status: SENT`, reference `portal_<message_id>`). Outbound portal visibility still awaits external citizen-portal deployment (`citizen_portal_integration_available`).
- **`UNCONFIGURED` (Default External Behavior):** When external delivery is disabled (`disabled`), `EMAIL` and `SMS` dispatches persist honest `UNAVAILABLE` delivery status and attempt logs, never claiming `SENT` or `DELIVERED`.
- **`LOCAL_TEST_SIMULATOR` (Dev/Test Only):** Activated when `CIPHER_ENV in {development, test}` and `CIPHER_COMM_PROVIDER_MODE=local_test`. Dispatches return `QUEUED` with `is_simulated=true` and `sim_<channel>_<id>`. Never transitions to `DELIVERED` without an HMAC-signed provider acknowledgment callback.

## 3. Delivery Lifecycle & Retry Semantics
- Supported states: `DRAFT`, `QUEUED`, `SENT`, `DELIVERED`, `FAILED`, `UNAVAILABLE`, `CANCELLED`.
- Every dispatch/retry writes an append-only row in `case_communication_delivery_attempts`.
- Idempotency key uniqueness (`uq_case_comm_grievance_idempotency`) prevents duplicate sends.
- Processing model: synchronous request dispatch + signed webhook callback (**no Redis/Celery background worker**).

## 4. Multilingual Templates & Translation Integrity
- Catalog: `shared/configs/communications/communication_templates.v1.json` (`template_provenance: "DEMONSTRATION"`, `is_verified_official_notice: false`).
- Supports `en`, `hi`, `mr` with strict `{{variable}}` allowlists (`INVALID_TEMPLATE_VARIABLES` rejects `{{`, `}}`, `{%`, `<script`, `__`).
- Consequential translated messages require `translation_reviewed: true`; missing translation providers record `UNAVAILABLE_NO_PROVIDER` rather than fabricating translations or confidence scores.
