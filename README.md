# playwright-ada-scanner
ADA / WCAG 2.2 accessibility scanner built with Playwright, Python and axe-core (work in progress)

## Bug tickets

When a scan finds blocking violations, it files **one ticket per rule**, for example `[ADA] image-alt: Checkout`, with the failing elements, how to fix them, and screenshots. If an open ticket with the same title already exists, it's reused and not filed twice.

- **By default (local runs):** tickets are written as Markdown drafts in `reports/<scan name>/tickets/`, and nothing is sent.
- **Real tickets:** set `ADA_TICKETS=1` (for example in CI) and the board's settings. Copy `.env.example` to `.env` and fill in the board your team uses.

Every scan also saves `reports/<scan name>/results.json`, with all violations, items to check by hand, and the filed tickets.
