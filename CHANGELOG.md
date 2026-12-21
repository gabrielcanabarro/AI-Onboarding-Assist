# Changelog

## v2.1 — Configurable LLM providers

- Added an Anthropic Claude Messages API adapter alongside the existing OpenAI Responses API adapter.
- Select the provider and model with `LLM_PROVIDER` and `LLM_MODEL`; only the selected provider needs an API key. Existing OpenAI deployments can retain `OPENAI_MODEL`.
- Both adapters support public web research and private report generation without web tools. Uncited search responses are not passed to report generation as factual research.
- Updated workflow, environment template, setup guide and offline tests. 57 offline tests passed; no live provider API test was performed.


## v2.0 — Daily onboarding and follow-up preparation

### Changed

- Runs daily at 08:00 in America/Sao_Paulo instead of polling each hour.
- Reads the current local calendar day, regardless of when the appointment was created.
- Preserves individual onboarding briefs, optional CRM handoff, company research, five discovery questions, recommendations, and Gmail deduplication.
- Removes the activation-date and future-lookahead settings and manual backfill mode. Manual runs process only today's eligible meetings.

### Added

- Follow-up classification and a read-only tl;dv REST API integration.
- Exact customer-email matching with paginated prior-meeting history and latest-call selection.
- Private, web-free AI analysis of the selected transcript; fallback to notes from the same meeting when necessary.
- Follow-up report with discussion summary, explicit commitments, owners/dates when documented, suggested agenda, source and recording link.
- Graceful missing-evidence messages, per-meeting failure isolation, and offline onboarding/follow-up examples.
- Configuration for follow-up keywords, tl;dv API key, and historical meeting lookback.

### Validation

45 offline unit and mocked orchestration tests passed in local validation. Live integration requires authorized API keys, appropriate privacy approvals, and end-to-end testing before enabling production email sends.

### Migration

- Replace code, workflow, tests, README and environment template together.
- Add `TLDV_API_KEY` as a repository secret and optionally `FOLLOWUP_KEYWORDS` / `TLDV_LOOKBACK_DAYS` as variables.
- Remove unused `START_AT` and `HORIZON_DAYS` variables. Keep `TIMEZONE` matched to the workflow timezone.
- Leave email sending disabled during a live dry run; avoid parallel schedules processing the same appointments.
