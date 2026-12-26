# Diagnosis v1 handoff

## Any topic

`GET /api/v1/diagnosis/subjects` returns only `custom`. Its `ai_provider` field is the display name of the configured provider, or null when unavailable. The student form always uses free text and does not request `/topics`. The deprecated `/topics` returns an empty array. New sessions require a free-text topic. Saved sessions and reports remain readable. Private generated topics never appear in public lists.

With the same bearer token used for the other diagnosis requests, submit this example to `POST /api/v1/diagnosis/sessions` after the learner opts in.

```json
{
  "subject_id": "custom",
  "topic": "Python recursion",
  "level": "Beginner",
  "difficulty": "easy",
  "objective": "Understand base cases",
  "confidence": 3,
  "consent": true
}
```

The server asks the configured model for a target, one or more prerequisites and a variable set of questions. Clients read `max_questions`, `min_evidence`, `generation_timeout_seconds` and `followup_timeout_seconds` from the custom entry in `/subjects`. It validates the structure, then saves the curriculum and session together. Continue with `/assessment/start` using the returned session ID. A malformed topic or refusal returns 422. Provider rate limits return 429, invalid or incomplete model output returns 502, configuration or availability issues return 503 and timeouts return 504. The server can retry generation once within the configured generation timeout. A failed generation saves no partial assessment. Consent for reviewing subsequent free-text answers remains separate.

Each skill has a planned question count. Consistently correct, confident answers with sound explanations can finish a skill early. The session freezes the configured presentation limit in `budget`. Use `state` to detect completion. For new questions, `kind` is `binary` or `choice` with answer strings in `options`, or `number` with empty options and an exact numeric answer entered as text. After skips, the server uses unseen saved items first. A newly created custom session can request one batch of replacements from its original provider. The request includes skill names, rules, existing prompts and level. Student answers and explanations are excluded. If replacements fail, grading and report generation still work.

Graph details include `attempts`, `scored`, `correct`, `skipped` and `answer_only` per skill. The last count includes graded answers used for mastery without a reviewed explanation. Skips earn no score. A skill needs two scored observations. Stored reports remain unchanged.

Generated concepts have opaque IDs beginning with `ai_`, scoped to a single session. Never parse the ID as a title or assume it exists in the static JSON catalog. The v1 report still includes the inferred subject, topic name and names of strong and weak concepts. For all node names and descriptions use the owner's `GET /api/v1/diagnosis/graph/{session_id}` response, keyed by `details[concept_id]`. The assessment status includes `topic_name` for custom sessions. The roadmap link and the report schema are unchanged.

Aaditya produces a saved [DiagnosisReport](../backend/app/contracts/diagnosis_report.py). Review the [schema](diagnosis-report.schema.json), [synthetic example](sample-diagnosis.json) and [catalog](concept-catalog.json) together before freezing v1. The example UUIDs are illustrative and cannot open a live report.

## Consumer boundary

- The **Start Personalized Learning** link goes to `/learn/roadmap?diagnosisId=<uuid>`. Gireesh owns this destination and the learning start operation. The body for that operation is `{"diagnosis_id":"<uuid>"}`.
- Inside the same FastAPI app use `app.diagnosis.repository.get_owned_report(diagnosis_id, actor_id)`. Supply UUIDs. Obtain `actor_id` from `Depends(app.core.auth.actor)`. Never accept it from the browser. The function returns a validated snapshot or raises HTTP 404.
- HTTP clients use `GET /api/v1/diagnosis/reports/{diagnosis_id}` with the current bearer token. Keep the report immutable. No tokens or raw responses belong in the URL.
- Use the same signed-in guest for both pages. The frontend uses a tab-local opaque token from `POST /api/v1/auth/guest` in SQLite mode only. With Supabase, sign in anonymously using the shared client and pass its current access token. Configure the client base URL ending in `/api/v1`.
- [Diagnosis requests](../frontend/src/features/diagnosis/services/diagnosis.ts) and learning requests use the [shared Axios client](../frontend/src/lib/api-client.ts). The browser obtains public authentication settings from `GET /api/v1/auth/config`.

## Meaning of fields

Concept IDs are catalog strings. Session, assessment, attempt and report IDs are UUIDs. Timestamps use UTC. Arrows point from prerequisite to dependent. The ordered arrays contain IDs. `prerequisite_order` includes untested skills and the target. `recommended_focus` includes only supported gaps. An empty focus list can mean strong performance or insufficient evidence. Use node status and scored counts to distinguish them.

`total_questions` counts graded answers. Skips are excluded. If this count is zero display “No score yet” and omit the run from score comparisons. `mastery_score: null` means unknown. Multiple findings can share a report. Interpret estimates as heuristics and keep reassessment scores separate.

## Producer calls

The integrated client can request `POST /api/v1/diagnosis/sessions?begin=true` to create the session and assessment in one transaction. Its response includes the status and first public `question`. An in-progress answer returns the next public `question` at the new revision. Replaying the same submission returns the same response. On reload use `GET /api/v1/diagnosis/assessment/{id}/status?include_question=true`. A complete assessment has no current question. Clients can still use the separate start, status and next calls.

`GET /api/v1/diagnosis/reports` lists the current guest's 12 most recent reports in descending creation order. Each summary includes `diagnosis_id`, `topic_name` and `created_at`. The library uses these IDs to reopen a report or resume its learning plan. Authentication and ownership are checked on every request.

See [interactive API docs](http://127.0.0.1:8000/docs) for bodies. Under `/api/v1/diagnosis`, read `/subjects` for availability and limits, post session preferences, then post the session ID to `/assessment/start`. Use the returned assessment UUID in `/assessment/{id}/status`, `/assessment/{id}/next` and `/assessment/{id}/answer`. Refresh is safe. A retry needs the original submission UUID and unchanged payload. On 409 reload status. On 422 correct input. At `ready_for_report` post the assessment ID to `/reports/generate`. Repeat calls return the same snapshot. The private `/graph/{session_id}` endpoint adds per-concept counts and descriptions.

## Learning consumer

The shared FastAPI host registers both routers. The browser reads public settings from `GET /api/v1/auth/config` and authenticates once through Supabase or the local guest endpoint. The same bearer token authorizes both modules. `GET /api/v1/learning/capabilities` reports available AI feedback and voice input.

`POST /api/v1/learning/start` accepts only the diagnosis ID. The server verifies ownership, snapshots private materials, and returns the same plan when resumed. Another learner receives 404. The public report excludes the curriculum and answer keys. Generated lessons use an interactive misconception check. Practice revisits saved items and has no improvement delta. The host migration `learn_v1` follows `c409ee1255e2`.
