# Frontend Design System & Quality Standards

> Living design system, visual direction, and design-first engineering standards for **ScriptSure** (`frontend-react/`).
> Synthesized from `DESIGN_REFERENCE_ANALYSIS.md` into the **Luminous Clinical Blue & Precision Bento** identity: calm clinical clarity, high-contrast medical hierarchy, layered interactive inspection surfaces, and strictly local privacy-first engineering.

---

## 1. Design Philosophy

ScriptSure is a **clinical document inspection and PHI redaction instrument**. Every view combines bright medical trustworthiness (glacier-ice surfaces, pure white elevated cards, cobalt primary actions, crisp navy typography) with surgical precision in the document review workspace.

Every interface must have:
- A cohesive visual identity shared seamlessly from initial intake through batch triage, mask editing, and clean PNG/ZIP export.
- A clear visual hierarchy where the **primary scan action**, **masked clinical document**, and **detected PHI audit controls** dominate attention.
- Disciplined local typography (`Plus Jakarta Sans` display, `IBM Plex Sans` UI, `IBM Plex Mono` data/transcripts) with `tabular-nums` for counts, pixels, and timings.
- Verified accessible contrast (`>= 4.5:1` text, `>= 3:1` UI borders/graphics) paired with explicit text labels (never color alone).
- Intentional composition across sections: never stamp identical three-column template cards everywhere or inject fake medical statistics, testimonials, or emojis.
- Full keyboard accessibility, screen-reader semantics, `prefers-reduced-motion` support, and zero horizontal overflow across `390px`, `768px`, `1024px`, and `1440px`.

---

## 2. Avoid Generic AI Patterns

Never default to:
- Random purple/magenta gradients, decorative blur blobs over headings, or gratuitous neon glows.
- Fake metrics, fabricated clinical testimonials, stock doctor photography, or generic marketing sales filler.
- Repetitive rectangular SaaS templates with identical spacing everywhere.
- Emojis substituting for crisp `lucide-react` or custom geometric brand SVG icons.
- External Google Fonts CDNs or telemetry calls (all fonts must stay bundled locally via `@fontsource/*`).

---

## 3. Visual Design Foundations & Exact Tokens

### 3.1 Typography & Hierarchy
- **Display Font (`--font-display`):** `"Plus Jakarta Sans", "IBM Plex Sans", system-ui, sans-serif` (weights `500`, `600`, `700`, `800` bundled locally).
- **UI Body Font (`--font-sans`):** `"IBM Plex Sans", "Segoe UI", system-ui, sans-serif` (weights `400`, `500`, `600`, `700` bundled locally).
- **Monospace Font (`--font-mono`):** `"IBM Plex Mono", "Cascadia Code", Consolas, monospace` (weights `400`, `500`, `600` bundled locally).
- **Type Scale:**
  - Hero Headline: `clamp(34px, 4vw, 52px)`, weight `800`, tracking `-0.03em`, `line-height: 1.08` (phrase emphasis in `var(--cobalt)` `#1463f3`)
  - Section Headline: `clamp(24px, 2.8vw, 34px)`, weight `700`, tracking `-0.025em`, `line-height: 1.15`
  - Panel / Card Heading: `16px–19px`, weight `700`, tracking `-0.015em`
  - Body Copy: `14px–15.5px`, `line-height: 1.55`, `max-width <= 68ch`
  - UI Labels / Pills / Mono Telemetry: `11.5px–13px`, `font-variant-numeric: tabular-nums`

### 3.2 Color Palette & Design Tokens (`frontend-react/src/styles.css`)

| Semantic Role | Token | Value | Usage |
|---|---|---|---|
| **Page Canvas** | `--canvas` | `#f4f8fd` | Luminous daylight clinical canvas across all routes/views |
| **Elevated Surface** | `--surface` | `#ffffff` | Cards, dropzone well, batch dock, inspector drawer, header bar |
| **Soft Sky Surface** | `--surface-sky` | `#eaf2fc` | Secondary bento cells, pill tracks, selected row wash, hero showcase matte |
| **Subtle Surface** | `--surface-muted` | `#f8fbff` | Preformatted transcript wells, subtle table/row alternates |
| **Primary Cobalt** | `--cobalt` | `#1463f3` | Primary pill CTAs, highlighted hero phrase, active stepper border, focused tile |
| **Cobalt Hover / Deep** | `--cobalt-hover` / `--cobalt-deep` | `#0f4ec4` / `#0a3b96` | Primary button hover, bottom cobalt banner gradient anchor |
| **Cobalt Tint** | `--cobalt-tint` | `#e7f0fe` | Category filter active wash, circular icon medallions, policy pill wash |
| **Navy Ink (Primary Text)** | `--ink` | `#0f2544` | Headlines, panel titles, dark secondary action fill, `[TOKEN]` stamps |
| **Secondary Ink** | `--ink-soft` | `#243b5a` | Entity values, high-contrast body labels |
| **Muted Text** | `--muted` / `--subtle` | `#4f6584` / `#687d9c` | Supporting copy, timestamps, dimensions, secondary hints (`>= 4.5:1` / UI captions) |
| **Hairline Border** | `--border` / `--border-strong` | `#dce7f5` / `#bfd2ea` | Crisp `1px` structural card/panel framing |
| **Inspection Slate Well** | `--slate-well` / `--slate-well-border` | `#0e1b2e` / `#1d2f4a` | Deep navy image inspection mat framing white clinical scans & black redaction boxes |
| **Verified Emerald** | `--emerald` / `--emerald-tint` | `#0e9f7e` / `#e8faf4` | `Ready` OCR status dot, `Dates kept`, processed completion states |
| **Warning Amber** | `--warn-fg` / `--warn-bg` / `--warn-border` | `#804d08` / `#fff7e6` / `#f0cf89` | Review warnings, backend `loading` / `offline` status pills |
| **Critical / Danger** | `--crimson` / `--crimson-bg` | `#cf3638` / `#fdf0f0` | `Done adding masks` exit mode, failed item badges, critical alerts |

### 3.3 Geometry, Radii & Depth Tokens
- `--radius-card: 20px` — Major layout cards, specimen frame shell, workbench dock/viewer/inspector panels, bottom intake band
- `--radius-tile: 16px` — Bento workflow steps, dropzone frame, layered specimen plate, warning callouts
- `--radius-control: 12px` — Queue items, entity rows, transcript pre blocks, toolbar controls
- `--radius-pill: 999px` — Primary/secondary pill CTAs, stepper pills, category filter chips, status pills
- `--shadow-card: 0 12px 32px rgba(15, 37, 68, 0.05)` — Subtle daylight elevation without heavy black mud
- `--shadow-float: 0 20px 48px rgba(20, 99, 243, 0.12)` — Layered specimen showcase frame and floating callout cards

### 3.4 Layout & Component Architecture
1. **Global Header (`TopBar`):** Crisp white glass architectural header (`64px` desktop height) with rounded shield-document mark + `ScriptSure` title, centered segmented pill workflow stepper (`01 Queue`, `02 Redact`, `03 Review`) when active, right-aligned `On-device CPU` chip + live backend status pill, and single-row responsiveness across desktop and `1024px` laptops.
2. **Intake Landing (`IntakeWorkspace`):** Four cohesive bands adapted directly from the design references:
   - **Hero Split (Ref 1 + Ref 5):** Left daylight editorial hero + inline trust signals + clean rounded interactive file dropzone + primary pill CTA (`Choose images` with nested circular arrow/upload medallion) & secondary pill (`Try an example`); right layered cobalt-tinted showcase well framing the live `/example.png` specimen scan with corner registration marks, interactive pointer 2.4x optical loupe, floating live inspection pills (`Dates kept visible`, `EXIF stripped`), and quick `Process sample` launch button.
   - **Numbered Workflow Bento Grid (Ref 2/4):** Section header with concise subtitle + 4-tile bento pipeline (`01 Ingest scans`, `02 Local OCR & ensembles`, `03 Mask PHI entities`, `04 Verify & export`) using large light background step numerals (`01`–`04`) and ONE inverted saturated Clinical Cobalt focal tile highlighting `100% On-Device Processing`.
   - **Redaction Scope & Policy Split (Ref 3 + Ref 5):** Asymmetric 2-column visual overview pairing an interactive specimen-masking breakdown card on the left with structured clinical policy ledger items on the right (`Protected Identifiers`, `Retained Clinical Context`, `Clean RGB & ZIP Export`).
   - **Bottom Cobalt Action Band (Ref 1 + Ref 3):** Rounded cobalt gradient call-to-action footer banner with quick-launch buttons (`Select patient scans` / `Run sample document`) and concise offline privacy assurance.
3. **Active Studio Workbench (`BatchSidebar` + `ResultView` + `InspectorPanel` + `HandwritingReviewList`):**
   - Light glacier `#f4f8fd` padded workbench (`max-width: 1480px`) hosting three crisp rounded white panels (`BatchSidebar` `272px`, central `ResultView` dark navy `#0e1b2e` inspection mat inside a rounded white card header/footer shell, and `InspectorPanel` `400px`).
   - Every tab strip (`Detected PHI`, `Full text`, `Masked text`), filter chip (`All`, `Name`, `Location`, `Phone`…), manual mask tool (`Mask bounds`, `100%`/`Fit`, `Add mask`, `Keyboard box`, `Undo mask`), badge, and warning panel shares the exact radius, pill, icon medallion, and cobalt/navy token system of the intake page.

### 3.5 Interactions & Motion
- Short GPU-safe transitions (`140ms–200ms` cubic-bezier) on `background-color`, `border-color`, `color`, `box-shadow`, and `transform` (never `transition: all`).
- Visible `:focus-visible` outline (`2px solid var(--cobalt)`, `2px` offset).
- Full `@media (prefers-reduced-motion: reduce)` compliance disabling smooth scrolling, transitions, and spinner animations.

---

## 4. Design-First Frontend Workflow

Every future frontend task in `frontend-react/` follows this 13-step process:
1. Understand the feature, clinical goal, edge cases, and acceptance criteria.
2. Inspect existing `frontend-react/src/` implementation, `PROJECT.md`, and `FRONTEND_SCOPE.md`.
3. Invoke relevant installed `.agents/skills/` (`frontend-design`, `ui-ux-pro-max`, `vercel-composition-patterns`, `vercel-react-best-practices`, `web-design-guidelines`).
4. Align visual direction, layout composition, and tokens with `DESIGN_REFERENCE_ANALYSIS.md` and this file.
5. Plan affected frontend files while keeping backend/API contracts strictly read-only.
6. Implement using React 18 + TypeScript + Vite + CSS custom properties.
7. Verify genuine interactions (hover, focus-visible, disabled, loading, retry, undo, copy, keyboard navigation).
8. Verify responsive behavior (`390px`, `768px`, `1024px`, `1440px`) and WCAG accessibility.
9. Inspect rendered screenshots in a real browser across viewports and interactive states.
10. Critique weak visual areas and iterate until cohesive across every view.
11. Run `npm run typecheck`, `npm run lint`, `npm test`, and `npm run build`.
12. Inspect `git status` and `git diff` to verify zero backend/Flutter/script modifications.
13. Append a detailed entry to `CHANGELOG.md` and update `PROJECT.md`.

---

## 5. Visual Quality Review Checklist

- [ ] **Cohesive Reference Translation:** Clearly reflects the Luminous Clinical Blue & Precision Bento direction across both Intake and Studio Workbench screens without copying stock photos or purple SaaS noise.
- [ ] **Typography & Spacing:** `Plus Jakarta Sans` + `IBM Plex Sans` + `IBM Plex Mono`, readable line lengths, `tabular-nums`, generous balanced whitespace, zero cramped toolbars.
- [ ] **Color & Contrast:** Uses `styles.css` tokens, `>= 4.5:1` text contrast, status/category labels never rely on color alone.
- [ ] **No AI Slop:** Zero emojis, zero fake numbers/testimonials, zero generic glow blobs.
- [ ] **Responsive Behavior:** Clean adaptation across `390px`, `768px`, `1024px`, and `1440px` with zero horizontal overflow.
- [ ] **Accessibility & Interactions:** Semantic HTML buttons/tabs, `ArrowUp`/`ArrowDown` batch selection, keyboard manual mask placement (`Arrows`, `Alt+Arrows`, `Enter`, `Esc`), `aria-live` status updates, `prefers-reduced-motion` honored.
- [ ] **Local-Only Integrity:** Zero external CDN font/script links; 100% backend contract preservation.
