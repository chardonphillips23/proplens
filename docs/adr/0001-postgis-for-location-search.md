# ADR 0001: Use PostgreSQL + PostGIS for location search

**Status:** Accepted · 2026-12-16

## Context
PropLens's core feature is "show homes inside the shape I drew on the map". Comps need "sales within 1 mile". Both are spatial questions.

## Options considered
1. **Plain PostgreSQL with latitude/longitude columns.** Filter with a bounding box, then check each point against the polygon in Python. Simple, but slow as data grows and wrong near polygon edges unless written carefully.
2. **A separate search engine (OpenSearch / Elasticsearch).** Good geo search, but a second system to run, secure, keep in sync and pay for.
3. **PostgreSQL with the PostGIS extension.** Spatial types, spatial indexes (GIST) and tested functions (`ST_Within`, `ST_DWithin`) inside the database we already use.

## Decision
Option 3. Locations are `geometry(POINT, 4326)` with GIST indexes. Distances cast to `geography`, so they're in meters on the real Earth.

## Consequences
- One database to operate. AWS RDS supports PostGIS, so production matches local.
- Spatial queries are one indexed SQL statement each.
- If full-text search or very high search volume is needed later, OpenSearch can be added as a read copy without changing the API.
