# Home Page Override — GREC Showcase

This file overrides `../MASTER.md` for the single showcase page (`index.html`).

## 1. Why this override exists

The ui-ux-pro-max `--design-system` query returned a **Feature-Rich Showcase** pattern for a dark, technical product. The user also required the original GREC application's Steam composition to be carried into the presentation. The generated purple/green palette and the "Music Creation & Beat Maker" category in `MASTER.md` do not describe GREC, so the shipped page uses the tokens below instead. The skill's pattern, hierarchy, accessibility, responsive, and pre-delivery guidance still apply.

The Steam store was opened in Chrome on 2026-12-18. The reference and the original GREC page use the following observable colours:

| Source | Observed value |
| --- | --- |
| Steam store global header | `#171d25` (computed `rgb(23, 29, 37)`) |
| Steam store body | `#1f2a35` (computed `rgb(31, 42, 53)`) |
| Steam store body text | `#c6d4df` |
| Steam current primary navigation | `#1a9fff` |
| GREC original page background | `#1b2838` |
| GREC original side panel | `#171a21` |
| GREC original links and action button | `#66c0f4` |
| GREC original card surface | `#1a232d` |
| GREC original border | `#316282` |

The page uses Steam's dark navy hierarchy and cyan actions and retains the original GREC cyan. The earlier lime deployment CTA was removed because the deployment instance is internal-only; `--green` remains in use as the brand-mark accent.

## 2. Final colour tokens

| Role | Token | Value |
| --- | --- | --- |
| Page background | `--bg-page` | `#0f1821` |
| Deepest background | `--bg-deep` | `#0b141c` |
| Global header | `--bg-header` | `#171a21` |
| Primary content background | `--bg-blue` | `#1b2838` |
| Panel surface | `--bg-panel` | `#172633` |
| Panel inner surface | `--bg-panel-deep` | `#101b25` |
| Border | `--line` | `#2a475e` |
| Strong border | `--line-strong` | `#3a6483` |
| Main text | `--text` | `#c7d5e0` |
| Strong text | `--text-strong` | `#f1f7fc` |
| Muted text | `--text-muted` | `#8fa6b8` |
| Primary accent | `--accent` | `#66c0f4` |
| Accent hover | `--accent-bright` | `#9bd9ff` |
| Brand accent | `--green` | `#a4d007` |
| Success / positive label | `--green-yellow` | `#c3e66a` |
| Positive price / warning | `--amber` | `#ffcb6b` |
| Negative / warning text | `--red` | `#ff8e8e` |

Contrast was checked against the actual surfaces. The main page and each embedded snapshot report zero axe-core violations for WCAG 2.0/2.1/2.2 A/AA and best-practice tags.

## 3. Typography

- **Chinese body and headings:** Noto Sans SC variable (weights 400–800), subset to the page's character set and self-hosted.
- **Latin display and data labels:** Barlow Condensed 500/600. This supplies the condensed, game-store voice for large section numbers, stat values, and uppercase labels.
- **Code and identifiers:** JetBrains Mono variable (weights 400–700).
- Base body size: 16 px on desktop, line-height 1.75; mobile body remains at least 16 px where it is prose.
- Headings use weight 800 to match the strongly stepped hierarchy of the original GREC page while remaining readable on a dark background.
- All four font files are self-hosted and their OFL licence texts are in `assets/fonts/licenses/`.

## 4. Layout and rhythm

- Container: 1200 px maximum; 24 px side gutters on desktop, 16 px on narrow screens.
- Breakpoints: 1180, 1040, 880, 720, 620, 480 px. The four core checks are 375, 768, 1024, and 1440 px.
- Section rhythm: 86 px desktop / 58–68 px mobile.
- Hero: two columns at wide widths, single column below 1040 px. The copy leads; four real first-place covers support it.
- The page deliberately uses square or 2 px corners, low-elevation borders, and blueprint-like grid lines instead of large pill shapes. This matches the Steam store's dense, rectangular card language.
- Every data card has a clear heading; long prose stays below 78 characters per line; tables use horizontal scroll regions with accessible names.
- The live sample region is a tabbed product demo with a static, self-contained result page in an iframe.

## 5. Motion

- Motion is limited to hover feedback, focus transitions, a small image scale on card hover, and native dialog opening.
- No autoplay, carousel, or looping background animation is used.
- `prefers-reduced-motion: reduce` removes scroll animation and non-essential transforms.

## 6. Accessibility and interaction rules

- Skip link to `#main`; one `h1`; sequential section headings.
- Sticky section navigation includes `aria-current="location"`.
- Sample chooser is a WAI-ARIA tablist with Arrow Left/Right, Home, and End support; the active panel is the only one in the accessibility tree.
- All buttons have `type="button"`; external links use `rel="noopener noreferrer"`; iframes have descriptive titles.
- Gallery items are links with dialog triggers. The dialog is native `<dialog>`, labelled by the current view, returns focus to the opener, supports arrow-key navigation, and restores page scroll.
- Touch targets are at least 44 px for controls; dense inline links in prose are treated as inline targets.
- The original GREC page's embedded snapshot adds a static bar with a return link, disables non-functional controls, labels the search field and weight sliders, adds a main landmark, and increases badge/score contrast without changing the result data.

## 7. Page-specific implementation notes

- Icons are inline SVG symbols, not emoji.
- No external CSS, JavaScript, font, or iframe dependencies exist at runtime; all game covers, screenshots, embedded snapshots, and fonts are local.
- The hero uses four covers from the measured first-place results. Clicking one activates the matching sample tab and scrolls to the sample.
- The gallery filter labels include counts and use `aria-pressed`; a live region reports the visible count.
- The embedded snapshots strip all scripts and browser-extension nodes before serialization. Their sliders are rendered with the measured weight values so that the static control state matches the labels.

## 8. Source of truth

- Skill output: `../MASTER.md` (generated 2026-12-18).
- Live Steam reference details: `docs/visual-reference.md`.
- Page implementation: `index.html`, `src/index.template.html`, `assets/css/main.css`, `assets/js/main.js`.
- Test evidence: `test-record.html`.
