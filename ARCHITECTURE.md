# Architecture

Browser (React, Tailwind) -> FastAPI on Vercel -> Gemini (proposes items and quotes)
-> Pydantic (rejects malformed output) -> engine.py (status, gaps, impact) -> editable brief.

## Decisions
- The AI proposes; code decides status. An invented quote cannot be Confirmed.
- Negation is read per clause, so "ordering, but no payment" gives one wanted and one Excluded point.
- Questions are ordered by how many deliverables each affects.
- If Gemini fails, a keyword rules review is shown and labelled.
- Drafts stay in browser localStorage. There are no accounts or database.

## Differences from the Round 1 plan
- Added: Excluded status, so a clear "no" is not treated as unclear.
- Hosting is Vercel only (the plan also named Render).
- Gap matching uses code (exact words and plurals), not model suggestions.
- No saved example for outages; the samples run on the rules fallback.
- The accuracy targets (10 hand-labelled requests, user test) are not yet measured.

## Services, libraries, AI
Google Gemini API, Vercel, FastAPI, Pydantic, HTTPX, React, Vite, Tailwind CSS, Google Fonts.
Claude (Anthropic) helped plan the project and write code, design and documents, including the Round 2 fixes and redesign.

## Contribution
Gowthami Kasala, individual participant: Idea and Round 1 plan, design choices and approval, GitHub, Vercel and AI key setup, deployment and live checks.
