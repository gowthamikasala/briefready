# BriefReady

**Live demo:** https://briefready-three-orcin.vercel.app

Built by Gowthami Kasala (individual participant).

**Quick try:** click "Clothing shop sample", then "Review this request".

Paste a client's message and see what is agreed, unclear and missing before work starts.

## How it works
React and Tailwind send the text to FastAPI. Gemini proposes items and quotes. Pydantic validates them, and Python rules assign the status: a point is Confirmed only when its exact words are in the request (or in a recorded client reply). If the AI fails, a rules-only review is shown.

## Features
Quote checks, Gap Check, decision impact notes, editable brief and checklist, prioritised questions, client reply recording, copy buttons.

## Run and test
- Screens: `npm install`, then `npm run build`
- Tests: `pip install -r requirements.txt pytest`, then `cd backend && pytest`
- Set `GEMINI_API_KEY` on the server. Never commit it.

## Services and disclosures
Google Gemini API, Vercel, FastAPI, Pydantic, HTTPX, React, Vite, Tailwind CSS, Google Fonts. Code and documents were written with help from Claude (Anthropic).

## Limitations
English text, mainly website and app requests. Drafts are saved in this browser only. The rate limit is basic. A brief is not a contract.

See ARCHITECTURE.md for design decisions and differences from the Round 1 plan.
