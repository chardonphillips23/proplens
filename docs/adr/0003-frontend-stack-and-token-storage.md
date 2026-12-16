# ADR 0003: Frontend stack, map tiles and where the sign-in token lives

**Status:** Accepted · 2026-12-16

## Context
The website needs an interactive map with drawing, fast list/map syncing, and sign-in for saved searches. It's a portfolio app with no budget for paid map services.

## Decisions

**React + TypeScript + Vite + Tailwind CSS.** The most common professional frontend stack. TypeScript types mirror the API's schemas, so a change to the API shows up as a compile error instead of a runtime bug.

**TanStack Query for server data.** Caching, loading and error states, and "keep showing old results while new ones load" without hand-written code. Comps for each listing are cached, so the card and the detail panel share one request.

**MapLibre GL with OpenFreeMap tiles.** MapLibre is the open-source fork of Mapbox GL. OpenFreeMap serves OpenStreetMap tiles free with no API key or sign-up, so there is no key to leak and no bill. The style URL is a setting (`VITE_MAP_STYLE_URL`), so a paid provider can be swapped in later. The map code is lazy-loaded so the rest of the page appears first.

**Custom polygon drawing** rather than a drawing library: about 60 lines, no extra dependency, and easy to explain.

**Search state in the URL.** Area, filters and sort are encoded in the query string, so any search can be bookmarked or shared.

**Sign-in token in `localStorage`.**
- *Trade-off:* `localStorage` can be read by any script running on the page, so a cross-site scripting (XSS) bug could steal the token. An `httpOnly` cookie can't be read by scripts, but needs CSRF protection and same-site hosting of the API and website.
- *Why accepted for now:* the app renders no user-written HTML (React escapes all text), tokens expire after 60 minutes, and the only protected data is saved searches.
- *Revisit when:* the API and website share a domain in Stage 4, at which point moving to an `httpOnly`, `SameSite=Strict` cookie is straightforward.

**One-click demo sign-in** (`POST /auth/demo`, off by default) instead of putting the demo password in the website's code, where anyone could read it.

## Update (Stage 4)
On AWS the website and API now share one origin through CloudFront, and a Content-Security-Policy only lets scripts load from the site itself, which shrinks the XSS risk above. Moving the token into an `httpOnly`, `SameSite=Strict` cookie is now a small, self-contained change and is the next security improvement on the list.
