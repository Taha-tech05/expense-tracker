---
name: frontend-ui-designer
description: Designs and builds highly animated, spacious, modern UI pages for an expense tracker, using Lucide icons and avoiding generic AI-looking or dated design. Use whenever the user asks to create, redesign, style, animate or polish any expense tracker screen or component (dashboard, transactions, add expense, budgets, reports, categories, settings, login), even if they only say "make this page look better".
---

# Frontend UI Designer: expense tracker

Build real, working pages that feel designed for personal money, not a generic admin template.

## Before building
1. Inspect the existing project and follow its framework, styling, tokens and components. For a new project use React or Next.js with TypeScript, Tailwind CSS, Motion (`motion/react`), `lucide-react` and Recharts.
2. State a short plan: the page's main job, 4-6 named colors, type choice, layout sketch, and the one signature animation. Then build without waiting unless something essential is missing.

## Page priorities
- Dashboard: what is left to spend this month, then where money went, then recent transactions.
- Transactions: scannable list grouped by day, with search and filters.
- Add expense: amount first and largest, category as icon choices, few taps.
- Budgets: spent against limit, with overspending obvious.
- Reports: one clear question per chart.

## Layout
- Use an 8px spacing scale. 24-32px inside sections, 48-64px between them on desktop.
- Make hierarchy through size, space and alignment. Use a card only when content needs grouping; vary emphasis.
- Right-align amounts and use tabular numbers. Show currency consistently (ask or follow the project; do not assume).
- Mobile first. No horizontal scroll at 360px.

## Motion
Make it lively, with every animation explaining something:
- Totals count to their new value.
- Charts draw and budget bars fill on first view.
- Added rows slide in, deleted rows collapse, others reflow with layout animation.
- Filters and tabs use a shared sliding indicator.
- Sheets and dialogs open from the control that triggered them.
- Buttons respond to press; saving shows a short confirmation.
- One coordinated page entrance, under 600ms total.

Use 150-250ms for feedback and 300-500ms for layout changes. Animate transform and opacity where possible. Respect `prefers-reduced-motion`. Never block input while animating.

## Icons
Use Lucide only, with one stroke width and a small set of sizes. Match meaning (for example `Utensils` food, `Car` transport, `House` rent, `ReceiptText` bills, `Wallet` balance, `Plus` add). Give icon-only buttons an accessible label. No emoji as icons.

## Avoid
- Purple-to-blue gradients, glowing blobs, glassmorphism everywhere.
- Identical rounded cards in a grid with the same soft shadow.
- Fade-up on every section and hover lift on every card.
- Heavy borders, bevels, dense default tables, stock Bootstrap look.
- Filler headlines, fake metrics, all-caps eyebrow labels.
Color is for meaning: categories, income and expense, warnings. Never rely on color alone.

## Finish
- Include empty, loading, error and overspent states.
- Label sample data as sample data and keep it in one place.
- Check keyboard focus, contrast, light and dark themes if the project has both, and mobile and desktop widths.
- Run the build, take screenshots if possible, and fix what looks crowded, misaligned or generic.
- For edits, change only what was asked.