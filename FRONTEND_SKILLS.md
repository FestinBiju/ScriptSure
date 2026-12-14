# Frontend Agent Skills Registry

> Verified documentation of the project-local Antigravity CLI skill ecosystem installed on `feature/frontend-arjun` (`D:\scriptsure\ScriptSure\.agents\skills\`).
> Every skill listed below was inspected prior to installation (frontmatter, instructions, license, and bundled scripts) and verified on disk.

## 1. Environment & Discovery Context

- **Antigravity CLI version:** `agy 1.5.30`
- **Project discovery path:** `.agents/skills/<skill-name>/SKILL.md` (one-level scan depth from working directory up to `.git` root; also registered in `skills-lock.json`).
- **Active frontend stack (`frontend-react/`):** React `18.3.1`, TypeScript `5.7.2`, Vite `6.4.6`, vanilla CSS custom properties (`frontend-react/src/styles.css`), `lucide-react`, `jszip`, Vitest + `@testing-library/react`, ESLint.
- **Preserved baseline (`frontend/`):** Flutter Web (`phi_mask`) — kept untouched.
- **Backend boundary (`backend/`):** Read-only FastAPI + local OCR/NER; never modified by frontend tasks or skills.

---

## 2. Skills Comparison Table

| Skill Name (`SKILL.md`) | Directory Path | Source Repository | License | Primary Role | Bundled Scripts / Data | Stack Fit |
|---|---|---|---|---|---|---|
| `apple-design` | `.agents/skills/apple-design/` | `bowen31337/apple-design` (extending `emilkowalski/skills`) | Open source (`assets/tokens.css`, `references/*`) | Apple HIG materials (Liquid Glass + SVG refraction), SF typography optics, Light/Dark tokens, spring physics (`motion/react`), component recipes | `assets/tokens.css`, `tailwind.css`, `references/*.md`, `demos/` | React 18 + CSS / Motion |
| `frontend-design` | `.agents/skills/frontend-design/` | `anthropics/skills` | Apache-2.0 | Aesthetic direction, typography, anti-AI-slop design discipline, two-pass planning & critique | None (pure Markdown) | Universal web / React |
| `ui-ux-pro-max` | `.agents/skills/ui-ux-pro-max/` | `nextlevelbuilder/ui-ux-pro-max-skill` | MIT | Queryable UI/UX intelligence (styles, palettes, typography, UX rules, React stack guidance) | Offline Python 3 BM25 engine (`scripts/search.py`) + local CSVs/JSON (`data/`) + `references/` | React + multi-stack |
| `vercel-react-best-practices` | `.agents/skills/vercel-react-best-practices/` | `vercel-labs/agent-skills` | MIT | React performance optimization (async waterfalls, bundle size, re-renders, rendering, JS perf) | None (`rules/*.md` + `REFERENCE.md`) | React 18 (skip Next.js SSR rules) |
| `web-design-guidelines` | `.agents/skills/web-design-guidelines/` | `vercel-labs/agent-skills` | MIT | Strict UI, UX, focus, keyboard, form, animation, and accessibility audit | None (pinned local `references/command.md`, SHA-256 `d246b02...`) | Universal web / React |
| `vercel-composition-patterns` | `.agents/skills/vercel-composition-patterns/` | `vercel-labs/agent-skills` | MIT | Scalable React component architecture (compound components, avoiding boolean prop soup, state lifting) | None (`rules/*.md` + `REFERENCE.md`) | React 18 (skip §4 React 19-only rules) |

---

## 3. Detailed Skill Profiles

### 3.1 `frontend-design`
- **Source repository:** `https://github.com/anthropics/skills` (`skills/frontend-design/SKILL.md`)
- **Skill name:** `frontend-design`
- **Installation location:** `.agents/skills/frontend-design/SKILL.md` (`9,461` bytes; `LICENSE.txt` Apache-2.0)
- **Purpose & capabilities:** Guides the agent to act as a senior design lead: ground design decisions in the product's actual domain (clinical PHI redaction), commit to deliberate palette/type/layout choices, avoid templated "AI slop" defaults, and run a two-pass design-plan -> critique -> build workflow.
- **When to invoke:** Starting any new UI page, layout overhaul, visual polish pass, or copy/hierarchy refinement.
- **Collaboration with other skills:** Sets the aesthetic direction alongside `ui-ux-pro-max` data lookups; `web-design-guidelines` audits the final implementation.
- **Technology compatibility:** Framework-agnostic; applies directly to `frontend-react/` HTML/CSS/React.
- **External dependencies:** None.
- **Security & trust:** Pure Markdown + `LICENSE.txt`; zero scripts, zero network access. `skills.sh` audit: Gen Safe, Socket 0 alerts, Snyk Low Risk.

### 3.2 `ui-ux-pro-max`
- **Source repository:** `https://github.com/nextlevelbuilder/ui-ux-pro-max-skill` (`.claude/skills/ui-ux-pro-max/SKILL.md`)
- **Skill name:** `ui-ux-pro-max`
- **Installation location:** `.agents/skills/ui-ux-pro-max/` (`SKILL.md` `18,898` bytes, `data/`, `references/`, `scripts/`)
- **Purpose & capabilities:** Local BM25-indexed design intelligence corpus covering UI styles, industry palettes, font pairings, UX/accessibility rules, icon guidance, and stack-specific patterns (`--stack react`, `--domain ux`, `--design-system`).
- **When to invoke:** Researching domain-appropriate visual styles, color contrast pairs, UX interaction patterns, or React-specific UX concerns.
- **Collaboration with other skills:** Provides structured reference data and pre-delivery UX rules that complement `frontend-design`'s anti-template editorial guidance and `web-design-guidelines`'s line-by-line audit.
- **Technology compatibility:** Supports `--stack react` and general web UX (`--domain ux`). Avoid Google Fonts CDN URLs from its output because ScriptSure operates as a local privacy-first medical tool (`--no-web-resources-cdn` / offline-safe system font stacks).
- **External dependencies:** Local Python 3 (`python` / `.\backend\.venv\Scripts\python.exe`) with Python standard library only (zero third-party pip dependencies).
- **Security & trust:** Audited `scripts/search.py`, `core.py`, and `design_system.py` — no network calls, no `urllib`/`requests`/`httpx`, no `subprocess`, no `eval`/`exec`. `skills.sh` audit: Gen Safe, Socket 0 alerts, Snyk Low Risk.

### 3.3 `vercel-react-best-practices`
- **Source repository:** `https://github.com/vercel-labs/agent-skills` (`skills/react-best-practices/SKILL.md`)
- **Skill name:** `vercel-react-best-practices`
- **Installation location:** `.agents/skills/vercel-react-best-practices/` (`SKILL.md` `7,254` bytes, `rules/`, `REFERENCE.md`)
- **Purpose & capabilities:** 70 prioritized rules across 8 categories covering eliminating async waterfalls, bundle size optimization, client data fetching, re-render avoidance, rendering performance, and JS micro-optimizations.
- **When to invoke:** Writing or refactoring React components, hooks, image/canvas processing, or state loops in `frontend-react/src/`.
- **Collaboration with other skills:** Pairs with `vercel-composition-patterns` for clean component structure before `web-design-guidelines` runs UI compliance checks.
- **Technology compatibility:** React `18.3.1` + Vite SPA. Apply client/rendering/rerender/bundle rules; skip Next.js RSC/App Router-only `server-*` rules.
- **External dependencies:** None.
- **Security & trust:** Pure Markdown rules (`MIT`); zero scripts, zero network access. `skills.sh` audit: Gen Safe, Socket 0 alerts, Snyk Low Risk.

### 3.4 `web-design-guidelines`
- **Source repository:** `https://github.com/vercel-labs/agent-skills` (`skills/web-design-guidelines/SKILL.md`)
- **Skill name:** `web-design-guidelines`
- **Installation location:** `.agents/skills/web-design-guidelines/` (`SKILL.md` `2,077` bytes, `references/command.md`)
- **Purpose & capabilities:** Audits UI files against 100+ concrete rules covering semantic HTML, ARIA, `:focus-visible`, keyboard alternatives for pointer gestures, `prefers-reduced-motion`, typography (`…`, `tabular-nums`, `text-wrap`), touch targets, and anti-patterns.
- **When to invoke:** After implementing or updating any React component or CSS file, before finalizing a task.
- **Collaboration with other skills:** Acts as the final engineering/accessibility gate alongside `FRONTEND_DESIGN_SYSTEM.md` §7 checklist.
- **Technology compatibility:** 100% compatible with React + CSS in `frontend-react/`.
- **External dependencies:** None (rules are bundled offline in `references/command.md`; do not fetch rules over the network during reviews).
- **Security & trust:** Pure Markdown pinned to upstream SHA-256 (`d246b026...`), `MIT` license, zero scripts. `skills.sh` audit: Gen Safe, Socket 0 alerts, Snyk Low Risk.

### 3.5 `vercel-composition-patterns`
- **Source repository:** `https://github.com/vercel-labs/agent-skills` (`skills/composition-patterns/SKILL.md`)
- **Skill name:** `vercel-composition-patterns`
- **Installation location:** `.agents/skills/vercel-composition-patterns/` (`SKILL.md` `2,889` bytes, `rules/`, `REFERENCE.md`)
- **Purpose & capabilities:** Guides scalable React API design using compound components, shared context interfaces, lifted state, and explicit variants instead of sprawling boolean props.
- **When to invoke:** Designing or refactoring multi-part UI components (e.g., `ResultView`, batch queue rows, viewer toolbars, modals/drawers).
- **Collaboration with other skills:** Keeps component boundaries clean while `vercel-react-best-practices` optimizes rendering and re-renders.
- **Technology compatibility:** React `18.3.1`. Explicitly skip Section 4 (`react19-no-forwardref` / `use()`) while the project remains on React 18.
- **External dependencies:** None.
- **Security & trust:** Pure Markdown (`MIT`); zero scripts, zero network access. `skills.sh` audit: Gen Safe, Socket 0 alerts, Snyk Low Risk.

---

## 4. Skills Evaluated But Not Installed

| Skill | Repository | Reason Not Installed |
|---|---|---|
| `vercel-react-view-transitions` | `vercel-labs/agent-skills` | Requires React `19.3+` `<ViewTransition>` or Next.js App Router; `frontend-react/` uses React `18.3.1` + Vite. |
| `react-native-skills` | `vercel-labs/agent-skills` | Targets React Native / Expo mobile apps, not web SPAs. |
| `deploy-to-vercel`, `vercel-cli-with-tokens`, `vercel-optimize` | `vercel-labs/agent-skills` | Cloud Vercel deployment/billing tooling; ScriptSure is a local CPU application served with FastAPI. |
| `writing-guidelines` | `vercel-labs/agent-skills` | Long-form Vercel documentation handbook; redundant with `frontend-design` UI copy rules. |
| `ui-styling`, `design`, `design-system`, `brand`, `banner-design`, `slides` | `nextlevelbuilder/ui-ux-pro-max-skill` | `ui-styling` targets Tailwind/shadcn (project uses custom CSS tokens); `design` references external AI image APIs (`Gemini`/`MuAPI`); `brand`/`banner-design`/`slides` target marketing decks rather than clinical redaction UI. |
| `web-artifacts-builder`, `theme-factory`, `webapp-testing`, `canvas-design`, `algorithmic-art` | `anthropics/skills` | `web-artifacts-builder` targets single-file Claude artifacts; `theme-factory` provides generic presets; `webapp-testing` assumes Python Playwright (not in `backend/pyproject.toml`, whereas `frontend-react/` uses Vitest + Testing Library); art/slide skills are off-scope. |

---

## 5. Installation, Verification & Maintenance Commands

### Install Commands Used (Project-Local Only)
```powershell
npx --yes skills add anthropics/skills --skill frontend-design --agent antigravity --copy -y
npx --yes skills add vercel-labs/agent-skills --skill vercel-react-best-practices --skill web-design-guidelines --skill vercel-composition-patterns --agent antigravity --copy -y
npx --yes skills add nextlevelbuilder/ui-ux-pro-max-skill --skill ui-ux-pro-max --agent antigravity --copy -y
```

### Verify Installed Skills & Antigravity Discovery
```powershell
# Verify via Skills CLI
npx --yes skills ls

# Verify every SKILL.md is present and readable inside Antigravity's workspace path
Get-ChildItem .agents\skills\*\SKILL.md | Select-Object FullName, Length

# Inside an active Antigravity CLI session, reload skills from disk:
/skills reload
```

### Query `ui-ux-pro-max` Locally (Optional)
```powershell
.\backend\.venv\Scripts\python.exe .\.agents\skills\ui-ux-pro-max\scripts\search.py "clinical review accessibility" --domain ux
.\backend\.venv\Scripts\python.exe .\.agents\skills\ui-ux-pro-max\scripts\search.py "composition state" --stack react
```

### Update Installed Skills
```powershell
npx --yes skills update -p -y
```

### How to Add Future Skills Safely
1. Inspect the source repository, `LICENSE`, `SKILL.md`, and any `scripts/` **before** installing (never run unreviewed setup scripts).
2. Confirm framework compatibility with `frontend-react/` (React `18.3.1` + TypeScript + Vite + vanilla CSS) and local-only privacy rules (no external CDN fonts or cloud telemetry).
3. Install with `--agent antigravity --copy` into `.agents/skills/` (never `-g` global without explicit approval).
4. Verify `.agents/skills/<name>/SKILL.md` size (`< 24 KB` body recommended for preloading) and run `/skills reload` in Antigravity CLI.
5. Document the addition in `FRONTEND_SKILLS.md`, `PROJECT.md`, and `CHANGELOG.md`.
