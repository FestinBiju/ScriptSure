# Frontend Design System & Quality Standards

> Authoritative design system for **ScriptSure** (`frontend-react/`), rebuilt from zero around **Apple Human Interface Guidelines (HIG)**, **Liquid Glass materials**, **optical typography**, and **fluid spring physics** (`.agents/skills/apple-design/`).

---

## 1. Design Philosophy — Clarity, Deference, Depth

ScriptSure is an on-device clinical de-identification instrument. Applying Apple's interface discipline means:
- **Deference to the clinical scan:** Workspace chrome recedes into translucent frosted layers so the masked medical document and highlighted redactions hold visual priority.
- **Clarity in every hierarchy:** Semantic labels (`--label`, `--label-secondary`), size-specific optical tracking and leading, `tabular-nums` telemetry, and unambiguous capsule/segmented controls.
- **Materials with real optical depth:** Frosted Liquid Glass toolbars and floating HUDs combine translucency, backdrop blur + `saturate(180%)`, an inset top specular edge highlight, hairline rim, and diffuse two-layer depth shadow—plus an SVG edge-refraction layer (Chromium-gated) and full accessibility fallbacks.
- **Fluid, interruptible physics:** Interactive controls respond immediately on `:active` pointer-down (`scale(0.97)`, `100ms`), segmented indicators animate smoothly with spring physics (`motion/react` `layoutId`), and panels enter/exit asymmetrically while honoring `prefers-reduced-motion`.
- **Both appearances supported natively:** Automatic Light and Dark themes driven by `prefers-color-scheme` and an explicit `[data-theme="light" | "dark"]` toggle in the global bar.
- **Zero generic AI noise:** No rainbow blur blobs over headings, no fake testimonial cards, no emoji UI icons, and zero external CDN font/telemetry calls.

---

## 2. Token Architecture (`frontend-react/src/tokens.css` & `styles.css`)

Source foundation: `.agents/skills/apple-design/assets/tokens.css`. Every component reads semantic CSS variables rather than hardcoded color hexes.

### 2.1 Typography & Optical Sizing
- **UI Sans (`--font-sans`):** `-apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", "IBM Plex Sans", "Segoe UI", system-ui, sans-serif` (SF Pro on Apple OSes with bundled local `IBM Plex Sans` optical fallback on Windows/Linux).
- **Monospace (`--font-mono`):** `"SF Mono", "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace` (used for dimensions, OCR timings, redaction tokens, and transcripts).
- **Global Rendering:** `font-optical-sizing: auto; -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility;`
- **Optical Scale & Size-Specific Tracking:**
  - **Display Hero (`clamp(2.25rem, 4.6vw, 3.85rem)`):** `--weight-bold (700)`, `--tracking-tight (-0.022em)`, `--leading-tight (1.05)`, `text-wrap: balance`.
  - **Section Title (`--text-title-1: 1.75rem` / `clamp(1.75rem, 2.8vw, 2.35rem)`):** `--weight-bold (700)`, `--tracking-tight (-0.022em)`, `--leading-snug (1.16)`.
  - **Panel / Sheet Title (`--text-title-3: 1.25rem` / `--text-headline: 1.0625rem`):** `--weight-semibold (600)`, `--tracking-snug (-0.014em)`, `--leading-snug (1.2)`.
  - **Body Copy (`--text-subhead: 0.9375rem` – `--text-body: 1.0625rem`):** `--weight-regular (400)`, `--tracking-normal (0em)`, `--leading-relaxed (1.5)`.
  - **Captions / Footnotes / Labels (`--text-footnote: 0.8125rem`, `--text-caption-1: 0.75rem`):** `--tracking-wide (0.01em)`, `font-variant-numeric: tabular-nums`.

### 2.2 Semantic Color System (Light & Dark)

| Semantic Token | Light Value | Dark Value (`[data-theme="dark"]` / OS dark) | Role |
|---|---|---|---|
| `--bg` | `#FFFFFF` | `#000000` | Base window / document canvas |
| `--bg-secondary` | `#F2F2F7` | `#1C1C1E` | Grouped backdrop, sidebars, inset list tracks |
| `--bg-tertiary` | `#FFFFFF` | `#2C2C2E` | Elevated cards, grouped rows, active segmented thumb |
| `--label` | `rgba(0, 0, 0, 1)` | `rgba(255, 255, 255, 1)` | Primary titles, body copy, button labels |
| `--label-secondary` | `rgba(60, 60, 67, 0.72)` | `rgba(235, 235, 245, 0.72)` | Subtitles, metadata, descriptions (`>= 4.5:1` verified) |
| `--label-tertiary` | `rgba(60, 60, 67, 0.42)` | `rgba(235, 235, 245, 0.42)` | Subtle separators, inactive hints |
| `--blue` (`--accent`) | `#007AFF` | `#0A84FF` | Primary capsules, focus rings, active selection accent |
| `--green` | `#1F8A3D` | `#30D158` | Engine ready indicator, `Dates kept`, processed state |
| `--orange` | `#B85A00` | `#FF9F0A` | OCR loading/offline badges, review warnings, line bounds |
| `--red` | `#D70015` | `#FF453A` | Failed items, `Done adding masks` exit state, alerts |
| `--indigo` / `--teal` | `#5856D6` / `#007F96` | `#5E5CE6` / `#40C8E0` | Distinct PHI category accent strips paired with text labels |
| `--separator` | `rgba(60, 60, 67, 0.22)` | `rgba(84, 84, 88, 0.60)` | Hairline borders & list dividers |
| `--fill-3` / `--fill-4` | `rgba(120,120,128,0.12 / 0.08)` | `rgba(120,120,128,0.24 / 0.18)` | Segmented tracks, hover washes, pill pills |
| `--darkroom-stage` | `#111214` | `#080809` | Neutral low-glare inspection stage behind white scans |

### 2.3 Materials, Corners, Elevation & Motion Tokens
- **Liquid Glass Materials:**
  - `--material-thin-tint`: `rgba(255, 255, 255, 0.62)` / Dark `rgba(30, 30, 32, 0.64)` (`blur(14px) saturate(170%)`) for floating HUD controls.
  - `--material-regular-tint`: `rgba(255, 255, 255, 0.74)` / Dark `rgba(28, 28, 30, 0.76)` (`blur(20px) saturate(180%)`) for sticky navigation and inspection bars, with top inset specular highlight (`inset 0 1px 0 rgba(255,255,255,0.65)` light / `rgba(255,255,255,0.14)` dark) + hairline rim + `--shadow-glass`.
  - Chromium progressive enhancement: `#liquid-refraction` SVG `feTurbulence` + `feDisplacementMap` (`scale="14"`) via `@supports (backdrop-filter: url(#liquid-refraction))` reserved for featured hero glass panels.
- **Corner Radii:** `--radius-xs: 6px`, `--radius-sm: 8px`, `--radius-md: 12px`, `--radius-lg: 16px`, `--radius-xl: 22px`, `--radius-2xl: 28px`, `--radius-capsule: 999px` (progressive `-webkit-corner-smoothing: 60%` for hero squircle surfaces).
- **Motion Curves & Springs:**
  - `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`
  - `--ease-ios: cubic-bezier(0.32, 0.72, 0, 1)`
  - `--duration-instant: 100ms`, `--duration-fast: 200ms`, `--duration-base: 300ms`
  - React springs (`motion/react`): critically damped `{ type: "spring", bounce: 0, visualDuration: 0.32 }` for workspace panels/transitions; subtle `{ type: "spring", bounce: 0.15, visualDuration: 0.3 }` for segmented indicator slides (`layoutId`).

---

## 3. Application Screens & Component Architecture

1. **Global Liquid Glass Header (`TopBar`):**
   - Translucent sticky bar (`height: 60px`, condensing smoothly on scroll on Landing), subtle scroll-edge fade mask (`linear-gradient`) instead of harsh borders, custom Apple-style redaction emblem, section links (Intake) or spring-animated `01 Queue / 02 Redact / 03 Review` segmented progress control (Workbench), Light/Dark appearance toggle, `On-device` privacy capsule, and live `/api/health` engine indicator with retry button.
2. **Product & Intake Experience (`IntakeWorkspace`):**
   - **Apple.com Hero:** Editorial display headline (`--tracking-tight`, `--leading-tight`), calm subtitle, primary filled capsule (`Choose images`) + tinted glass capsule (`Try an example`), subtle interactive file drop bay (`PNG, JPEG, still WebP — max 20 images, 15 MB per scan, 80 MB batch`), and a centerpiece **Specimen Lightbox Frame** showcasing `/example.png` with an interactive 2.4x pointer loupe and a floating Liquid Glass `Process sample` HUD bar.
   - **Bento Capabilities Grid:** Clean 3-part Apple Bento grid (`4 deterministic steps`, `100% On-Device Execution`, `Clinical Chronology Kept`) using grouped elevation tokens without SaaS template clutter.
   - **Redaction Policy & Transcript Anatomy Split:** Interactive macOS Notes-style redacted transcript card alongside an Apple Inset Grouped List explaining redacted PHI types, preserved clinical dates, and EXIF-stripped PNG/ZIP exports.
   - **Focused Launch Strip & Clean Footer:** Minimal final intake prompt and local-only disclaimer.
3. **Active Redaction Workbench (`BatchSidebar` + `ResultView` + `MaskImage` + `InspectorPanel` + `HandwritingReviewList`):**
   - **Left Source Sidebar (`BatchSidebar`):** Frosted grouped queue list (`1 / 20 files`), `Clear`, `Add images`, `Retry failed images`, `Download all (N)` ZIP export, animated progress bar, `ArrowUp`/`ArrowDown` navigation, and row deletion.
   - **Center Darkroom Viewer (`ResultView` + `MaskImage`):** Floating Liquid Glass toolbar (`Mask bounds`, `100%` / `Fit`, `Undo mask`, `Add mask` / `Done adding masks`), origin-anchored policy popover (`Active Policy`), translucent editing HUD banner (`Keyboard box` / `Apply box` / `Cancel box` + pointer drag live pixel readout), neutral optical viewer mat, and clean export bar (`Download image` + manual mask counter).
   - **Right Inspector Panel (`InspectorPanel` + `HandwritingReviewList`):** Header metadata, `Dates kept` status pill, Motion `layoutId` spring **Segmented Control** (`Detected PHI (N)` / `Full text` / `Masked text`), category filter capsules, grouped entity list with left accent stripes, monospaced copyable transcripts with highlighted `[TOKEN]` blackouts, expandable handwriting alternatives (hidden on `Masked text`), and warning callouts.

---

## 4. Accessibility & Non-Negotiables Checklist

- [ ] Instant pointer-down press feedback (`scale(0.97)` on `:active`), visible `:focus-visible` outlines (`2px solid var(--accent)`).
- [ ] Size-specific tracking and optical sizing enabled (`font-optical-sizing: auto`), tabular numerals on counts/timings.
- [ ] Contrast `>= 4.5:1` for text in **both** Light (`#FFFFFF`/`#F2F2F7`) and Dark (`#000000`/`#1C1C1E`/`#2C2C2E`) modes, including on top of frosted glass.
- [ ] `-webkit-backdrop-filter` paired with `backdrop-filter`; `@supports`, `@media (prefers-reduced-transparency: reduce)`, `@media (prefers-contrast: more)`, and `@media (prefers-reduced-motion: reduce)` implemented cleanly.
- [ ] Zero horizontal overflow across `390px`, `768px`, `1024px`, and `1440px` and >= `44px` comfortable interactive tap targets on touch viewports.
- [ ] Backend contracts (`GET /api/health`, `POST /api/process`), manual canvas pixel masking (`imageEditor.ts`), ZIP export (`download.ts`), and Flutter baseline (`frontend/`) untouched.
