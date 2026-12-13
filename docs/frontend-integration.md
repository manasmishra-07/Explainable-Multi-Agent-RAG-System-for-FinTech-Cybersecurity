# Sentinel frontend integration

The supplied Project Frontend design is integrated into the existing React/Vite application. Its dark/orange theme, typography and topology illustration are adapted for the five-stage FinPay workflow. Downloads source files remain unchanged.

## Connected pages

- Dashboard: backend overview, alert trends, severity totals and priority queue.
- Threat Overview: server search, filtering, sorting and pagination.
- Investigations: incident details, five-stage execution, event timeline, retrieved passages, risk factors, recommendations, feedback and JSON export.
- AI Agents: recorded workflow stage timings and incident links.
- Knowledge Base: indexed source search and source-type filters.
- MITRE Mapping: authenticated technique catalog, official source passages and provisional incident mappings.
- Evidence Viewer: incident event references and retrieved knowledge.
- Reports: completed investigations.
- Evaluation: measured results with unavailable model baselines explicitly marked.
- Settings: runtime inspection and validated analyst session token.

The template's mock authentication and fabricated metrics are replaced by FastAPI data. Login uses ANALYST_TOKEN from the local server .env; Gemini keys never belong in frontend code. Sessions are tab-scoped. The current runtime remains demo mode with synthetic events. No payment or account action is executed.

## Run locally

From the project root, start the API in one PowerShell terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal:

```powershell
cd frontend
npm.cmd run dev -- --port 5175 --strictPort
```

Open http://127.0.0.1:5175 and select Analyst access. Use the configured ANALYST_TOKEN, not the Gemini API key.

## Validation

Production frontend build and all 24 backend tests pass. Browser checks cover valid/rejected login, dashboard rendering, investigation completion through all five stages, saved feedback and MITRE filtering. Mobile dashboard has no horizontal page overflow at 390px. Screenshots are in docs/screenshots. Frontend entry point: src/sentinel/Application.tsx; connected workspace views: src/WorkspacePages.tsx; additional evidence/agent/MITRE views: src/sentinel/ConnectedPages.tsx.
