---
name: "VERAG BUSINESS — Hybrid Premium"
description: "Persian-first RTL Windows desktop business management and accounting design system featuring a refined dark sidebar, clean light workspace, subtle glassmorphism, and an independently crafted dark theme."
---

## Overview

**VERAG BUSINESS** is a commercial Windows desktop business management and accounting application built for daily operational speed, financial accuracy, and long-term trust. Its visual language follows a **Hybrid Premium** direction: a refined deep-navy sidebar anchored on the right (`dir="rtl"`), paired with a crisp, luminous main workspace in light mode and a carefully calibrated deep-slate workspace in dark mode.

- **Brand Personality:** Trustworthy, precise, calm, and commercially credible.
- **Target Audience:** Iranian business owners, retail operators (clothing, grocery), service providers, and project-based businesses across 110 occupations.
- **Design Style:** Hybrid Premium — structured tonal layering, subtle functional glassmorphism on floating surfaces and key summary cards, restrained royal-blue and sky-cyan brand accents, and high-legibility Persian typography with tabular numerals.

## Colors

The palette derives from the VERAG brand mark: deep royal blue (`#003D9B` / `#0052CC`) for primary actions and active states, paired with sky cyan (`#00A5FE`) for restrained highlights and data accents, and deep navy neutrals (`#0B1326`–`#131B2E`) for the persistent right-hand sidebar and dark theme.

- **Primary:** Deep VERAG Royal Blue for primary CTAs, active navigation indicators, and focus states.
- **Secondary:** Sky Cyan for secondary highlights, active chart series, and subtle brand accents.
- **Sidebar Tokens:** Mode-agnostic deep navy (`sidebar`, `sidebar-surface`, `on-sidebar`, `on-sidebar-muted`) ensuring the refined dark sidebar remains consistent in light mode and blends harmoniously in dark mode.
- **Semantic Status:** `success`, `warning`, `error`, and `info` hues are strictly reserved for financial states, stock alerts, validation, and system feedback.

```yaml
colors:
  sidebar: "#0B1326"
  sidebar-surface: "#131B2E"
  sidebar-hover: "#1E2942"
  on-sidebar: "#F1F5FF"
  on-sidebar-muted: "#94A3B8"
  brand-cyan: "#00A5FE"
  success: "#0D7A4B"
  on-success: "#FFFFFF"
  success-container: "#D1FAE5"
  on-success-container: "#064E3B"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  info: "#0369A1"
  on-info: "#FFFFFF"
  info-container: "#E0F2FE"
  on-info-container: "#0C4A6E"
  light:
    primary: "#003D9B"
    on-primary: "#FFFFFF"
    primary-container: "#0052CC"
    on-primary-container: "#FFFFFF"
    secondary: "#00639A"
    on-secondary: "#FFFFFF"
    secondary-container: "#E0F2FE"
    on-secondary-container: "#00385A"
    tertiary: "#7B2600"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#FFDBCF"
    on-tertiary-container: "#5B1A00"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F5F7FC"
    on-background: "#131B2E"
    surface: "#FAF8FF"
    surface-dim: "#E8ECF7"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F2F3FF"
    surface-container: "#EAEDFF"
    surface-container-high: "#E2E7FF"
    surface-container-highest: "#DAE2FD"
    on-surface: "#131B2E"
    surface-variant: "#DFE2F3"
    on-surface-variant: "#434654"
    outline: "#737685"
    outline-variant: "#C3C6D6"
    inverse-surface: "#283044"
    inverse-on-surface: "#EEF0FF"
    inverse-primary: "#B2C5FF"
  dark:
    primary: "#B2C5FF"
    on-primary: "#002B73"
    primary-container: "#0052CC"
    on-primary-container: "#FFFFFF"
    secondary: "#96CCFF"
    on-secondary: "#003353"
    secondary-container: "#004A76"
    on-secondary-container: "#CEE5FF"
    tertiary: "#FFB59B"
    on-tertiary: "#5B1A00"
    tertiary-container: "#812800"
    on-tertiary-container: "#FFDBCF"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#0B1326"
    on-background: "#DAE2FD"
    surface: "#0B1326"
    surface-dim: "#060E20"
    surface-bright: "#31394D"
    surface-container-lowest: "#060E20"
    surface-container-low: "#131B2E"
    surface-container: "#171F33"
    surface-container-high: "#222A3D"
    surface-container-highest: "#2D3449"
    on-surface: "#DAE2FD"
    surface-variant: "#434654"
    on-surface-variant: "#C3C6D6"
    outline: "#8D90A0"
    outline-variant: "#434654"
    inverse-surface: "#DAE2FD"
    inverse-on-surface: "#283044"
    inverse-primary: "#0C56D0"
```

## Typography

All visible text uses **Vazirmatn** (hosted on Google Fonts) for crisp Persian rendering, balanced x-height, and clean tabular numerals (`tabular-nums`). *Note: Anjoman is not hosted on Google Fonts, so Vazirmatn ExtraBold/Bold serves as the heading family while preserving geometric Persian clarity.* **JetBrains Mono** is used strictly for barcodes, SKUs, and technical identifiers.

- **Numbers & Currency:** All monetary figures (تومان / ریال), quantities, percentages, timestamps, and Jalali dates use `tabular-nums` and Persian digits where appropriate.
- **Scale:** Compact, high-density desktop hierarchy with `-mobile` counterparts for levels above `32px` to support the dedicated mobile barcode scanner.

```yaml
typography:
  display-lg:
    fontFamily: "Vazirmatn"
    fontSize: 36px
    fontWeight: 800
    lineHeight: 44px
    letterSpacing: -0.2px
  display-lg-mobile:
    fontFamily: "Vazirmatn"
    fontSize: 28px
    fontWeight: 800
    lineHeight: 36px
    letterSpacing: 0px
  headline-lg:
    fontFamily: "Vazirmatn"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 32px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Vazirmatn"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 28px
    letterSpacing: 0px
  headline-sm:
    fontFamily: "Vazirmatn"
    fontSize: 17px
    fontWeight: 700
    lineHeight: 24px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Vazirmatn"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Vazirmatn"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Vazirmatn"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Vazirmatn"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Vazirmatn"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Vazirmatn"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  label-md:
    fontFamily: "Vazirmatn"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Vazirmatn"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.2px
```

## Layout & Spacing

The desktop shell uses a **RTL Fluid Grid** (`dir="rtl"`): a fixed-width collapsible right sidebar (`256px` expanded, `72px` collapsed) paired with a sticky compact header (`56px` height) and a fluid 12-column main workspace with `24px` page margins and `16px`–`20px` card gutters. Spacing follows a strict `4px` / `8px` base rhythm.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established primarily through **tonal surface stepping** (`surface` → `surface-container-lowest` / `surface-container-low`) and **soft layered ambient shadows**, augmented by **subtle functional glassmorphism** (`backdrop-blur-md` with translucent surface fills) on floating overlays, header bars, and key summary cards. Hairline borders (`outline-variant` at low opacity) are used sparingly to separate table rows and form inputs without visual clutter.

## Shapes

Corners are refined and commercial—never overly bubbly, never harsh. Cards use `12px` (`md`), panels and modals use `16px` (`lg`), buttons and inputs use `8px` (`DEFAULT`), and status badges/pills use `full` or `6px` (`sm`).

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp, immediate, and functional—never decorative. State transitions land within `120ms`, while drawers and modals decelerate smoothly over `220ms`.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Language:** 100% natural, professional Persian (Farsi) across every visible element. Zero English placeholders or bilingual labels.
- **Tone:** Direct, calm, commercially accurate, and respectful.
- **Action Labels:** Verb-object phrases naming the outcome (e.g., «تأیید و ثبت فروش»، «ایجاد نسخه پشتیبان»، «افزودن کالای جدید») rather than generic «تأیید» or «ارسال».
- **Currency & Dates:** Default currency is «تومان» (switchable to «ریال» in تنظیمات). All dates use the Jalali calendar (e.g., ۱۴۰۵/۰۹/۲۹).
- **Do's and Don'ts:**
  - **Do** place the primary sidebar on the RIGHT (`dir="rtl"`) with **exactly 8 primary navigation groups**: داشبورد، فروش، کالا و موجودی، خرید و تأمین، اشخاص، مالی و حسابداری، گزارش‌ها، تنظیمات.
  - **Do** keep secondary items collapsed/nested inside their parent group and expand only the active group.
  - **Do** clearly distinguish confirmed accounting figures from estimates on dashboards and reports.
  - **Don't** create separate primary menus for barcodes, tools, calculators, notifications, or products/inventory.
  - **Don't** allow barcode scanning to finalize a sale automatically; always route to the product confirmation step with «تأیید و ثبت فروش».
  - **Don't** use generic Tailwind color classes (`bg-blue-500`) or arbitrary hexes; use only design system tokens.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
