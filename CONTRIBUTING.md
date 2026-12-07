# Contributing to CIPHER Dynamic Dashboard

## 1. Branching Strategy & Milestone Workflow

| Branch | Purpose | Owner / Policy |
|---|---|---|
| `main` | Protected integration branch | Merge via reviewed PRs only; never commit directly or force-push |
| `feature/dashboard-foundation` | Phases `D01`–`D06` (shared foundation) | All foundation work lives here until D06 acceptance review |
| `feature/admin-dashboard` | Phase `D07-A` (Dashboard A) | Branched from `main` after D06 milestone tag; teammate-owned |
| `feature/case-dashboard` | Phase `D07-B` (Dashboard B) | Branched from `main` after D06 milestone tag; individual case lead-owned |
| `feature/resolution-prediction` | Track `T00`–`T14` | Independent ML research & prediction API track |

### Post-D06 Collaboration Flow
1. Complete `D01`–`D06` on `feature/dashboard-foundation`.
2. Pass foundation acceptance criteria and merge `feature/dashboard-foundation` into `main` via PR.
3. Tag the foundation release on `main` (e.g., `v0.1.0-foundation`).
4. Both developers branch `feature/admin-dashboard` and `feature/case-dashboard` from that tagged `main`.
5. Any change to shared modules (`shared/`, `frontend/src/shared/`, `frontend/src/engine/`, `backend/app/core/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/v1/shared/`, `alembic/` migrations) requires a **coordinated PR** reviewed by both owners.

## 2. Proposed CODEOWNERS Rules

> [!NOTE]
> `.github/CODEOWNERS` is **not** created in `D01` because the teammate's GitHub username has not yet been confirmed. Populate the placeholders below and commit `.github/CODEOWNERS` once handles are verified and CI is active.

```text
# Proposed .github/CODEOWNERS template (do not enable with placeholder handles)
# Shared contracts, configs, and foundation (require both owners)
/shared/                                @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/frontend/src/shared/                   @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/frontend/src/engine/                   @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/backend/app/core/                      @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/backend/app/models/                    @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/backend/app/schemas/                   @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/backend/app/api/v1/shared/             @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/backend/alembic/                       @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/docs/api-contracts.md                  @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>
/docs/database-design.md                @<OWNER_GITHUB_HANDLE> @<TEAMMATE_GITHUB_HANDLE>

# Dashboard A — Administrator Dashboard
/frontend/src/features/admin-dashboard/ @<TEAMMATE_GITHUB_HANDLE>
/backend/app/api/v1/admin/              @<TEAMMATE_GITHUB_HANDLE>

# Dashboard B — Individual Case Intelligence Dashboard & Prediction Track
/frontend/src/features/case-dashboard/  @<OWNER_GITHUB_HANDLE>
/backend/app/api/v1/case_intel/         @<OWNER_GITHUB_HANDLE>
/ml/resolution_prediction/              @<OWNER_GITHUB_HANDLE>
```

## 3. Recommended GitHub Repository Settings (Configure After CI Exists)

Do **not** alter GitHub branch protections during `D01`. Once GitHub Actions CI is implemented (`D03`/`D06`):
1. Protect `main`:
   - Require a pull request before merging (at least 1 approving review; require review from Code Owners).
   - Dismiss stale pull request approvals when new commits are pushed.
   - Require status checks to pass before merging (`lint`, `typecheck`, `pytest`, `vitest`, `openapi-sync`).
   - Require conversation resolution before merging.
   - Restrict force pushes and branch deletions.
2. Enable GitHub Secret Scanning and Push Protection (public repository safety).

## 4. Commit & Verification Standards

- Use **Conventional Commits**: `<type>(<scope>): <imperative subject>` (`feat`, `fix`, `docs`, `refactor`, `test`, `build`, `ci`, `chore`), subject `<= 72` characters.
- Before committing:
  - Inspect `git status` and `git diff --cached` to ensure zero secrets, raw datasets, PII, or unredacted logs are staged.
  - Run `git diff --check` to verify clean whitespace.
  - Run all applicable automated checks for the current phase (including `npm run lint:design` for frontend design-token compliance).
- All frontend contributions must follow the canonical design system in [DESIGN.md](DESIGN.md) and token usage rules in [DESIGN_HANDOVER.md](DESIGN_HANDOVER.md).
- See [AGENTS.md](AGENTS.md) for permanent contributor and AI agent rules.
