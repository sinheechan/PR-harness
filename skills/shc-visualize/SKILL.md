---
name: "shc-visualize"
description: "Create beautiful, self-contained HTML visualizations (slides, dashboards, infographics, timelines, study materials) from any content, using a fixed skeleton template for consistent output."
---

# Visualize

Source: https://github.com/careerhackeralex/visualize (MIT, v0.3.0) — skills/visualize/SKILL.md, used as-is.

Turn any idea, data, or content into a stunning single-file HTML visualization.

**Before writing any file, fetch the skeleton template:** https://raw.githubusercontent.com/careerhackeralex/visualize/main/skills/visualize/references/skeleton.md — copy the ENTIRE HTML template from it, then add your content. Other references (design-system.md, libraries.md, types.md, css-techniques.md) live in the same folder: https://github.com/careerhackeralex/visualize/tree/main/skills/visualize/references

## After Creating a File

**Always do BOTH of these after writing the HTML file:**

1. **Auto-open in browser:** Run `open <filename>.html` (macOS) or `xdg-open <filename>.html` (Linux) so the user sees it immediately
2. **Return the file path as a clickable URL:** Include `file://<absolute-path>` in your response so the user can click to open it

## Critical Requirements (NON-NEGOTIABLE)

**EVERY file MUST start from the skeleton template — copy the ENTIRE template, then add your content.**

1. **CSS Custom Properties:** Exact names required: `--bg, --surface, --surface-hover, --border, --text, --text-secondary, --accent, --accent-secondary, --positive, --negative, --warning` — NO other names.
2. **Utility Menu System (MANDATORY):** Complete `.viz-menu` element with `.viz-menu-toggle` button, `.viz-menu-dropdown` container, download PNG button (`onclick="downloadImage()"`), print button (`onclick="window.print()"`), and html-to-image CDN script (`<script src="https://cdn.jsdelivr.net/npm/html-to-image@1.11.11/dist/html-to-image.js"></script>`).
3. **Theme Classes:** Must explicitly define BOTH `.theme-light` and `.theme-dark` classes with complete custom property definitions.
```css
:root { /* base properties */ }
.theme-light { --bg: #ffffff; --surface: #f8f9fa; --text: #1a1a1a; /* etc */ }
.theme-dark { --bg: #0a0a0a; --surface: #1a1a1a; --text: #ffffff; /* etc */ }
```
**NEVER rely on just `:root` or `@media (prefers-color-scheme)`.**
4. **Semantic HTML:** `<main id="main-content">`, multiple `<section>` elements for major content blocks, skip-to-content link.
5. **Chart.js Requirements:** Include `<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>` before `</head>`, immediately followed by `<script>Chart.defaults.animation = false;</script>`. Every chart function starts with `if (typeof Chart === 'undefined') { console.error('Chart.js not loaded'); return; }`. Every canvas has `role="img"` and a descriptive `aria-label`. Set `maintainAspectRatio: false`, `responsive: true`, `plugins: { tooltip: { enabled: true } }`. Never disable tooltips. Use a ChartManager pattern:
```javascript
var ChartManager = {
  charts: new Map(),
  safeInit: function(canvasId, config) {
    if (typeof Chart === 'undefined') { console.error('Chart.js library not loaded'); return null; }
    try {
      if (this.charts.has(canvasId)) { this.charts.get(canvasId).destroy(); this.charts.delete(canvasId); }
      var ctx = document.getElementById(canvasId);
      if (!ctx) { console.error('Canvas element not found: ' + canvasId); return null; }
      if (ctx.chart) { ctx.chart.destroy(); delete ctx.chart; }
      ctx.setAttribute('role', 'img');
      if (!ctx.getAttribute('aria-label')) ctx.setAttribute('aria-label', 'Chart visualization');
      var chart = new Chart(ctx, config);
      this.charts.set(canvasId, chart);
      return chart;
    } catch (error) { console.error('Chart initialization failed for ' + canvasId + ':', error); return null; }
  },
  updateTheme: function() {
    if (typeof Chart === 'undefined') return;
    this.charts.forEach(function(chart) { try { chart.update(); } catch (e) {} });
  },
  destroyAll: function() {
    this.charts.forEach(function(chart) { try { chart.destroy(); } catch (e) {} });
    this.charts.clear();
  }
};
```
Chart container needs explicit `height` >= 300px (360px+ for dashboards). Use theme-aware colors from CSS custom properties. Never use import/export syntax with Chart.js CDN.

**If charts appear blank:** check CDN before `</head>`, `Chart.defaults.animation = false;` right after it, init inside DOMContentLoaded, no module syntax, ChartManager used, canvas has role/aria-label.

6. **Responsive Design:** Section spacing ≥48px. No horizontal overflow at 375px (add `@media (max-width: 375px) { body { overflow-x: hidden; } }`). Font sizes: h1 ≥ 2.5rem, h2 ≥ 2rem, h3 ≥ 1.5rem, body = 1rem. Slide decks: title h1 ≥ 3rem, content slide titles ≥ 2.5rem. Container queries for component-level responsiveness:
```css
.chart-container { container-type: inline-size; }
@container (max-width: 400px) { .chart-legend { display: none; } .chart-title { font-size: 1rem; } }
```
7. **Print & Accessibility:** `@media print` styles, `@media (prefers-reduced-motion: reduce)` with animations disabled.
8. **Entrance Animations (MANDATORY):** via `.animate` classes, `data-reveal` attributes, or CSS `@keyframes`.
9. **JavaScript Functions:** `cycleTheme()`, `toggleMenu()`; top-level variables use `var` not `let`/`const`.

**Copy skeleton exactly → Replace "YOUR CONTENT HERE" with visualization content → Save file**

## Core Principles

1. **Single-file HTML** — one `.html` file with inline CSS/JS. Opens in any browser, works offline.
2. **Light theme optimized** — dark theme available via toggle.
3. **Beautiful by default** — professional with zero iteration.
4. **Content-first** — never sacrifice clarity for aesthetics.
5. **Responsive** — desktop, tablet, mobile unless fixed-dimension (e.g., 16:9 slides).
6. **Visual restraint** — no floating gradient orbs, rainbow borders, or ornamental animations.

## Philosophy

HTML is not a "website" — it's a visualization tool. Use the full conversation context — whatever was discussed, links shared, data pasted — as source material. When given a URL, crawl it and extract the content to visualize.

## Output Rules

- Write ONE `.html` file to `~/Downloads/` (or user-specified path), descriptive kebab-case filename.
- Start with the skeleton, add content to the `<!-- YOUR CONTENT HERE -->` section; custom styles in `<style>` after the skeleton's base styles.
- CDN libraries encouraged: Tailwind (`https://cdn.tailwindcss.com`), Chart.js, D3 (`https://cdn.jsdelivr.net/npm/d3@7`), Mermaid (`https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js`), Three.js, Reveal.js, Leaflet (`https://unpkg.com/leaflet@1.9/dist/leaflet.js` + CSS; required for geographic data).
- **Reveal.js:** `html, body { height: 100%; overflow: hidden; }`, `.reveal` height 100%, `Reveal.initialize({ width: 1280, height: 720, center: true, controls: false })` — numeric dimensions only. Disable default controls and add a minimal bottom nav:
```html
<nav class="slide-nav" aria-label="Slide navigation">
  <button onclick="prevSlide()" aria-label="Previous slide"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg></button>
  <span class="slide-counter" id="slideCounter">1 / 8</span>
  <button onclick="nextSlide()" aria-label="Next slide"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18l6-6-6-6"/></svg></button>
</nav>
```
```css
.slide-nav { position: fixed; bottom: 16px; left: 50%; transform: translateX(-50%); display: flex; align-items: center; gap: 8px; z-index: 9998; }
.slide-nav button { width: 28px; height: 28px; border-radius: 6px; background: transparent; border: none; color: var(--text-secondary); cursor: pointer; display: flex; align-items: center; justify-content: center; opacity: 0.3; transition: opacity 0.2s; }
.slide-nav button:hover { opacity: 0.7; }
.slide-counter { font-size: 12px; color: var(--text-secondary); font-weight: 400; min-width: 40px; text-align: center; opacity: 0.35; }
```
- SVG for icons — never external image URLs unless the user provides them. Prefer CSS animations over JS.

## Design System

**Theming:** class-based only — `<html class="theme-dark">` / `<html class="theme-light">`; toggle via `document.documentElement.className = 'theme-' + newTheme`; never `data-theme`.

**Typography:** Inter (`https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap`). Weights h1 ≥ 700, h2 ≥ 600, h3 ≥ 500, body 400. -0.03em tracking on headings. **Korean:** Noto Sans KR for body with Inter for UI, `line-height: 1.6` (`https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;600;700&display=swap`).

**Colors:** Dark: #0A0A0A bg, #EDEDED text. Light: #FAFAF9 bg, #0f172a text.
- **Cards:** 8px radius, shadow-only hover (no translateY/scale), 1px solid var(--border). Optional glass: `backdrop-filter: blur(8px)` on hero/primary cards.
- **Animations:** @keyframes for page-load (.animate + .delay-N), data-reveal + IntersectionObserver for scroll (max 3-4 below-fold sections, never above the fold), data-count for counters. Content visible by default.
- **Accessibility:** skip-to-content, aria-labels, landmark roles, :focus-visible, sr-only chart data.
- **Icons:** inline SVG only, never emojis. Lucide-style 24x24 stroke.
- **Chart.js styling:** `layout: { padding: 30 }`, gridlines opacity ≤ 0.04, `borderRadius: 4`, container 12px radius, 40px padding, 360px min height.
- **Heading scale:** h1 ≥3rem, h2 ≥2rem, h3 ≥1.5rem, body 1rem, ≥0.5rem difference between levels.
- **Visual restraint:** no floating orbs, gradient borders, gradient text on headings, scale transforms, glow effects.
- **Stat colors:** only with semantic meaning; KPI grids of 4+ use `var(--accent)` for the single key metric, `var(--text)` for the rest; positive/negative only for deltas.
- **Background atmosphere:** one subtle technique per file (radial gradient, noise, or dot grid), adapted to the subject.
- **Information architecture:** most important insight above the fold; lead with conclusions, details on hover/click.
- **Entrance animations:** fadeInUp + stagger on cards/sections.

## Critical Implementation Requirements

- All top-level variables use `var`.
- Theme toggle uses `cycleTheme()` (with `applyTheme()` from skeleton).
- Menu uses `toggleMenu()` with outside-click and Escape closing.
- Define `function onThemeChange() {}` to re-render charts.
- Card grids: `minmax(320px, 1fr)`; test at 375px.

## Semantic HTML Requirements

`<main>`, `<section>` per major block, landmark roles or skip link, `role="img"` + `aria-label` on charts, `@media print`, `@media (prefers-reduced-motion)`, ≥48px section spacing, hover states on interactive elements.

## Visualization Types

| Type | When to Use | Key Feature |
|------|-------------|-------------|
| Slide Deck | Presentations, pitches | 16:9, keyboard nav, transitions |
| Infographic | Data summaries, visual stories | Long scroll, big numbers |
| Dashboard | Metrics, KPIs | Grid of cards + charts |
| Flowchart | Processes, architecture | Mermaid or SVG |
| Timeline | Chronological events | Alternating, scroll-triggered |
| Comparison | Side-by-side | Feature matrix, pros/cons |
| Data Viz | Charts, data stories | Chart.js or D3 |
| One-Pager | Summaries, briefs | Single viewport, print-friendly |
| Mind Map | Concept relationships | Radial SVG |
| Kanban | Status tracking | Column-based cards |
| Carousel Cards | Social media | 1080×1080, swipeable |
| Event Poster | Events | Portrait, bold headline, date/venue |
| Resume/CV | Job applications | One-page, two-column, print |
| Banner/Header | Email, blog, social cover | 1200×630 or 1500×500 |
| Quote Card | Testimonials | Large quote, attribution |
| Process Guide | How-to | Numbered steps, clear flow |
| Status Report | Executive updates | KPIs + progress bars |
| Org Chart | Team structure | Hierarchical tree |
| Data Story | Narrative + data | Scrollytelling |
| Product Card | Feature launch | Hero area, feature pills, CTA |

**Carousel:** 1080×1080, one idea per card, arrows+dots+swipe+keyboard, "3 / 8" counter, PNG export, headline 2.5-4rem, max 10 cards, print grid.

**Event Poster:** portrait, hierarchy name → date/time → location → description → CTA, headline 3-5rem max 6 words, date as badge, QR placeholder, print-first.

**Quote Card:** oversized accent quotation marks, quote 1.5-2.5rem serif/italic, attribution below, square or portrait, minimal.

### Single-Screen / Mobile-Fit (Posters, Cards, One-Pagers)

For "one screen", "9:16", "mobile-fit": fixed canvas, not a scrolling page. 9:16 = 1080×1920, 1:1 = 1080×1080, 4:5 = 1080×1350, 16:9 = 1920×1080.
```css
body { width: 1080px; height: 1920px; overflow: hidden; display: flex; flex-direction: column; }
.poster-header { padding: 44px 48px 0; }
.poster-grid { flex: 1; padding: 24px 48px 0; }
.poster-footer { padding: 16px 48px 36px; }
```
`overflow: hidden` is non-negotiable; `justify-content: space-between`; `flex: 1` on the main area; zero dead space; no hamburger menu. 9:16 density: hero ~25%, content ~55%, footer ~10%, gaps ~10%. Fonts at 1080px wide: h1 68-80px, labels 15-18px uppercase 0.06em, cards 16-20px, body 20-24px.

## Slide Deck Rules

- 16:9, `100vw × 100vh`, centered; `clamp()` + container queries for mobile.
- One idea per slide, max 40 words, headlines max 6 words.
- Stat slides: number 3-5rem, label 0.875rem.
- Keyboard (← → Space Enter), touch swipe, click (left third prev, rest next).
- Thin progress bar at top, "3 / 12" counter, 44px mobile nav targets.
- Transitions: `translateX()` 500ms cubic-bezier; staggered entrance inside slides.
- Speaker notes in `data-notes`, visible in print only.
- Business decks: stronger hero (4-6rem), value prop clear in 5 seconds, insight callouts on every chart slide.
- **Theme-aware gradients:**
```css
.theme-dark .slide-title { background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #1e3a5f 100%); }
.theme-light .slide-title { background: linear-gradient(135deg, #e0e7ff 0%, #c7d2fe 50%, #dbeafe 100%); }
.slide-content { background: var(--bg); }
```
Pick gradient hues from the subject. Content slides use variables, never hardcoded dark colors.
- Slide types: Title, Content, Section divider, Stat, Chart, Two-column, Quote, Closing.
- Chart slides: `.chart-container` with height 400px, padding 40px, radius 12px, `var(--surface)`, `maintainAspectRatio: false`.

## Data Ingestion

CSV → parse, auto-detect headers, chart. JSON → keys as labels, nested as series. Tables → comparison or chart. Numbers in text → stat cards. URLs → crawl and summarize.

Always use real content from context. Never placeholder data when real context exists.

## Type-Specific Interactivity (Mandatory)

At least ONE meaningful interaction beyond theme + menu.

| Type | Required Interaction |
|------|---------------------|
| Cheatsheet | Search/filter + copy buttons; `<details name>` groups |
| Dashboard | Filter toolbar or drill-down |
| Status Report | Collapsible `<details>`, animated progress bars |
| Quote Card | Auto-cycling or carousel, copy button |
| Event Poster | Countdown timer, RSVP button |
| Process Guide | Exclusive accordion or progress tracker |
| Architecture | Clickable nodes with popovers |
| Timeline | Filter or expand details |
| Comparison | Toggle categories or highlight winner |
| Carousel | Swipe + keyboard + auto-advance |
| Slide Deck | Presenter timer, overview grid |

Otherwise add a filter, search, sort, or expand/collapse.

## Layout Variation

Every file should feel like a unique design. Mix 1/2/3-column grids, `span 2` for featured cards, no overflow at 768px/375px.
```css
.grid { display: grid; gap: 24px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }
@media (max-width: 768px) { .grid { grid-template-columns: 1fr; gap: 16px; } .container { padding: 24px 16px; } }
@media (max-width: 375px) { .card { padding: 16px; } .stat-value { font-size: 2rem; } }
```
Alternate full-width, grids and single-focus sections. Prefer denser real content. One dominant focal element. No orphaned last grid item.

## Anti-Patterns

Walls of text, tiny fonts (<14px body), rainbow colors, Lorem ipsum or fake data, over-engineering, cramped layouts, generic templated look, missing menu, broken print.

## Advanced Techniques

Glass morphism, gradient text for hero headlines, scroll-snap, conic-gradient donuts, number counters, spring easing `cubic-bezier(0.34, 1.56, 0.64, 1)`, `interpolate-size: allow-keywords`, CSS counters, View Transitions, inline SVG icons.

## Skeleton Provides

Class-based dark/light themes (OS detection, localStorage), @keyframes (fadeInUp, fadeIn, slideInLeft, slideInRight) + .animate/.delay-N, data-reveal observer, data-count counters, hamburger menu (theme, PNG download, print/PDF), popover and details CSS, print styles with @page, prefers-reduced-motion support.

## Minimum Sizing

Timeline cards ≥280px wide, ≥20px padding, no big empty gaps. Charts ≥60% parent width, ≥300px tall (360px+ dashboards). Stat numbers ≥2rem bold. Card padding ≥24px. Section spacing ≥48px. Slide headings ≥2rem. Body ≥1rem. If it feels too small, it is.

## Text Visibility

Text always uses `var(--text)`. On gradients add `text-shadow: 0 1px 3px rgba(0,0,0,0.3)`; on image heroes use a `rgba(0,0,0,0.5)` overlay. Never text near the background color.

## Chart.js Integration (Most Common Failure)

```html
<div role="img" aria-label="Detailed description of chart data and insights">
  <div class="chart-container" style="height: 360px; padding: 40px; border-radius: 12px; background: var(--surface);">
    <canvas id="uniqueChartId"></canvas>
  </div>
</div>
```
```javascript
var chartsBuilt = false;
function getChartColors() {
  var s = getComputedStyle(document.documentElement);
  return { text: s.getPropertyValue('--text').trim(), textSecondary: s.getPropertyValue('--text-secondary').trim(), border: s.getPropertyValue('--border').trim(), surface: s.getPropertyValue('--surface').trim(), accent: s.getPropertyValue('--accent').trim() };
}
function resetCanvas(id) {
  var old = document.getElementById(id); if (!old) return null;
  var canvas = document.createElement('canvas'); canvas.id = id;
  old.parentNode.replaceChild(canvas, old); return canvas;
}
function buildCharts() {
  if (chartsBuilt || typeof Chart === 'undefined') return;
  var c = getChartColors();
  if (window.myChart) { try { window.myChart.destroy(); } catch (e) {} }
  var ctx = resetCanvas('myChart');
  if (ctx) {
    window.myChart = new Chart(ctx, {
      type: 'bar', data: { /* data */ },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false,
        plugins: { tooltip: { enabled: true, mode: 'index', intersect: false, padding: 12, cornerRadius: 8 } },
        layout: { padding: 20 },
        scales: { x: { ticks: { color: c.textSecondary, maxRotation: 0 }, grid: { color: c.border } }, y: { ticks: { color: c.textSecondary }, grid: { color: c.border } } }
      }
    });
  }
  chartsBuilt = true;
}
Chart.defaults.animation = false;
document.addEventListener('DOMContentLoaded', buildCharts);
function onThemeChange() { chartsBuilt = false; setTimeout(buildCharts, 100); }
```
- Height ≥300px desktop, 250px mobile. Ticks/legend 13px, axis titles 14px, chart titles 16px.
- Gridlines `rgba(255,255,255,0.04)` dark / `rgba(0,0,0,0.06)` light. Tooltip title 14px, body 13px.
- Point radius 0, 6 on hover. Horizontal axis labels; use `maxTicksLimit` if crowded.
- Donut/pie: percentage labels. High-contrast series colors.

## Menu Outside-Click

```javascript
document.addEventListener('click', function(e) {
  var dropdown = document.getElementById('vizMenuDropdown');
  if (!e.target.closest('.viz-menu') && dropdown) dropdown.classList.remove('open');
});
```

## Process

1. **Understand** — message, audience, format.
2. **Start from skeleton** — never a blank file.
3. **Structure** — outline sections first.
4. **Build** — content, charts, styles; colors as CSS vars.
5. **Verify:**
   - [ ] `html.theme-dark` / `html.theme-light` classes, no prefers-color-scheme media
   - [ ] OS preference detected on first visit, stored in localStorage
   - [ ] Text uses `var(--text)` / `var(--text-secondary)`
   - [ ] `@media print` hides menu; `prefers-reduced-motion` present
   - [ ] `.viz-menu` with toggle, theme, download, print
   - [ ] Right fonts (Inter; Noto Sans KR for Korean)
   - [ ] Entrance animations; `data-reveal` sections visible without JS
   - [ ] `.card:hover` effect
   - [ ] Top-level JS uses `var`; charts have `onThemeChange`
   - [ ] Charts wrapped with `role="img" aria-label`, tooltips on, ≥300px containers
   - [ ] `data-count` on stats
   - [ ] Semantic `<main>`, `<section>`, `<header>`, `<article>`
   - [ ] Hero text visible on both themes; minimum sizes followed
   - [ ] Zero console errors

The quality bar: **"good, period"** — not "good for AI-generated."