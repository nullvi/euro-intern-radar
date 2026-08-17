# Euro Intern Radar

A data pipeline that collects internship, Werkstudent, and junior-level job listings across Europe from multiple sources, then cleans, deduplicates, and exposes them for search and analysis.

## Why

Internship listings in Europe are scattered across job boards, university portals, and company pages. Each uses a different schema, and the same role often appears on several of them. This project consolidates them into a single queryable dataset.

## Stack

| Layer | Tool |
|---|---|
| Sources | Arbeitnow API, erasmusintern.org |
| Storage | PostgreSQL |
| Transformation | dbt |
| Orchestration | GitHub Actions (scheduled) |
| Interface | Streamlit |

## Pipeline

1. **Ingest** - pull raw listings from each source on a schedule
2. **Stage** - land raw records in Postgres with source metadata
3. **Transform** - normalize schemas, parse locations and dates, deduplicate across sources with dbt
4. **Serve** - search and analytics through a Streamlit app

## Status

In development.
