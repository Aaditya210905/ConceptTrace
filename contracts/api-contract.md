# Diagnosis v1 handoff

Aaditya produces a saved [DiagnosisReport](../backend/app/contracts/diagnosis_report.py). Review the [schema](diagnosis-report.schema.json), [synthetic example](sample-diagnosis.json) and [catalog](concept-catalog.json) together before freezing v1. The example UUIDs are illustrative and cannot open a live report.

## Consumer boundary

- The **Start Personalized Learning** link goes to `/learn/roadmap?diagnosisId=<uuid>`. Gireesh owns this destination and the learning start operation. The body for that operation is `{"diagnosis_id":"<uuid>"}`.
- Inside the same FastAPI app use `app.diagnosis.repository.get_owned_report(diagnosis_id, actor_id)`. Supply UUIDs. Obtain `actor_id` from `Depends(app.core.auth.actor)`. Never accept it from the browser. The function returns a validated snapshot or raises HTTP 404.
- HTTP clients use `GET /api/v1/diagnosis/reports/{diagnosis_id}` with the current bearer token. Keep the report immutable. No tokens or raw responses belong in the URL.
- Use the same signed-in guest for both pages. The isolated preview uses a tab-local opaque token from `POST /api/v1/auth/guest` in SQLite mode only. With Supabase, sign in anonymously using the shared client and pass its current access token. Configure the client base URL ending in `/api/v1`.
- The merge point in the diagnosis UI is [services/diagnosis.ts](../frontend/src/features/diagnosis/services/diagnosis.ts). Replace its preview authentication adapter with the shared authenticated Axios client when available. The root page can re-export the default [Landing](../frontend/src/features/diagnosis/components/Landing.tsx) component. Avoid duplicating navigation if the shared layout includes it.

## Meaning of fields

Concept IDs are catalog strings. Session, assessment, attempt and report IDs are UUIDs. Timestamps use UTC. Arrows point from prerequisite to dependent. The ordered arrays contain IDs. `prerequisite_order` includes untested skills and the target. `recommended_focus` includes only supported gaps. An empty focus list can mean strong performance or insufficient evidence. Use node status and scored counts to distinguish them.

`total_questions` counts graded answers. Skips are excluded. If this count is zero display “No score yet” and omit the run from score comparisons. `mastery_score: null` means unknown. Multiple findings can share a report. Interpret estimates as heuristics and keep reassessment scores separate.

## Producer calls

See [interactive API docs](http://127.0.0.1:8000/docs) for bodies. Under `/api/v1/diagnosis`, list subjects and topics, post session preferences, then post the session ID to `/assessment/start`. Use the returned assessment UUID in `/assessment/{id}/status`, `/assessment/{id}/next` and `/assessment/{id}/answer`. Refresh is safe. A retry needs the original submission UUID and unchanged payload. On 409 reload status. On 422 correct input. At `ready_for_report` post the assessment ID to `/reports/generate`. Repeat calls return the same snapshot. The private `/graph/{session_id}` endpoint adds per-concept counts and descriptions.

The backend entry point currently registers only diagnosis and guest access. Register the learning router once supplied. Coordinate Alembic changes from the current head. Verify both users stay isolated on the integrated deployment.
