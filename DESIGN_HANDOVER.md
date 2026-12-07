# DESIGN_HANDOVER.md — Team-Wide CIPHER Design System Adoption Guide

This handover guide enables every frontend developer, teammate, and sibling CIPHER repository to adopt the canonical visual design system defined in [DESIGN.md](DESIGN.md) from a single source of truth.

---

## 1. Single Source of Truth

Never copy-paste raw hex values across React components or maintain independent palette files.

| Artifact | Location (Post-Approval) | Purpose |
| --- | --- | --- |
| Canonical Specification | `DESIGN.md` | Visual tokens, typography, and 7 product invariants |
| Portable Token Manifest | `shared/design-tokens/cipher-tokens.v1.json` *(proposed in `.planning/ds01-proposal/cipher-tokens.v1.json`)* | Language-agnostic JSON manifest consumable by any CIPHER repo |
| CSS Custom Properties | `frontend/src/shared/design-system/tokens/tokens.css` | Runtime CSS variables (`--color-*` + `--cipher-*`) |
| TypeScript Token Exports | `frontend/src/shared/design-system/tokens/tokens.ts` | Typed token references for charts and JS logic |
| Typography Helpers | `frontend/src/shared/design-system/typography/typography.ts` | Heading, body, monospace, and `.devanagari-safe` classes |

---

## 2. How Components Must Use Design Tokens

### Colors & Surfaces
Use CSS variables via Tailwind arbitrary values or shared primitives:
```tsx
// Good — semantic CSS custom properties
<div className="bg-[var(--cipher-surface)] text-[var(--cipher-text-primary)] border border-[var(--cipher-border)]">
  <span className="text-[var(--cipher-text-secondary)]">Submitted</span>
</div>

// Bad — hardcoded hex or obsolete dark utilities
<div className="bg-[#18232f] text-white border-slate-700" />
```

### Typography Rules
- **Headings (`h1`–`h3`):** `font-heading` (`Manrope`, `letter-spacing: -0.015em`).
- **Body copy:** `font-sans` (`Inter`).
- **Hindi / Marathi / Citizen narratives:** Add `.devanagari-safe` (`Noto Sans Devanagari`, `line-height: 1.72`, `letter-spacing: 0`).
- **IDs, Evidence Refs, Audit Timestamps, Tabular KPIs:** `font-mono tabular-nums` (`IBM Plex Mono`).

### Semantic Statuses & Provenance
Always pair color with an explicit text label or icon (never rely on color alone):
- **Verified / Confirmed / On-Track:** `--cipher-success` (`#287B69`) on `--cipher-success-subtle` (`#EDF6F4`).
- **Human Review / Abstention / SLA At-Risk:** `--cipher-warning-text` (`#8A5D12` for WCAG AA text) + `--cipher-warning` (`#C58A25` border/icon) on `--cipher-warning-subtle` (`#FBF5EA`).
- **High Priority / SLA Breach / Error:** `--cipher-critical` (`#B94B47`) on `--cipher-critical-subtle` (`#FCF3F2`).
- **AI Advisory / Simulated / Synthetic Research Preview:** `--cipher-brass-text` (`#7D5D2E`) + `--color-brass` (`#B38B52` border) on `--color-brass-soft` (`#F6F1E7`), with an explicit provenance badge (`Citizen Statement`, `AI Suggestion`, `Historical Context`, `Officer Reviewed`, `Verified Fact`, or `Synthetic Research Preview`).

### Icons & Spacing
- **Icons:** Use `lucide-react` only (`16px` inline/table, `18px` nav/buttons, `20px` section headers, `strokeWidth={1.75}`).
- **Spacing & Radius:** Stick to the 4px spacing grid (`--cipher-space-1`..`8`) and restrained radii (`2px`/`4px`/`6px`/`8px`). Avoid pill-heavy consumer cards, glassmorphism, neon glows, and decorative gradients.

---

## 3. Reusing Tokens in Other CIPHER Repositories

1. Copy or consume `cipher-tokens.v1.json` as a versioned design-token manifest.
2. Import `@fontsource/manrope`, `@fontsource/inter`, `@fontsource/noto-sans-devanagari`, and `@fontsource/ibm-plex-mono` locally (avoid runtime Google Fonts CDN dependencies).
3. Test every new screen at `390px`, `768px`, `1024px`, `1280px`, and `1440px`, and run `axe-core` + `npm run lint:design` before opening a PR.
4. Preserve all 7 product invariants from [DESIGN.md](DESIGN.md) on every screen.
