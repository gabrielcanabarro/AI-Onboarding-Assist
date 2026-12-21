# Setup and operations

[Back to the project README](../README.md)

This guide covers live configuration, deployment, troubleshooting, and responsible handling of customer data. Run all terminal commands from the repository root unless stated otherwise.

## Configuration

Start with the included template:

```bash
cp .env.example .env
```

The `.env` file is ignored by Git. Keep credentials on your computer or in the secret manager for your deployment. Use the sections below to configure each integration.

### Prerequisites at a glance

| Requirement | Offline demo | Live execution |
|---|---|---|
| Python 3.11+ | Required | Required |
| Google Calendar and Gmail access | No | Required |
| Google OAuth client credentials | No | Required |
| API key and compatible model from your chosen LLM provider | No | Required |
| CRM access and API documentation | No | Optional, for onboarding |
| tl;dv API key/access | No | Required for follow-up lookup only |
| GitHub Actions | No | Optional |

### Configuration reference

For live execution, these are the most common settings:

| Environment variable | Description | Default / guidance |
|---|---|---|
| `REPORT_RECIPIENT` | Destination for reports | Must match the connected Gmail account |
| `GOOGLE_ORGANIZER_EMAIL` | Organizer to match | Authenticated email if omitted |
| `GOOGLE_CALENDAR_ID` | Calendar to monitor | `primary` |
| `ONBOARDING_KEYWORDS` | Comma-separated terms to recognize meeting titles | `onboarding` |
| `INTERNAL_DOMAINS` | Additional comma-separated internal domains to exclude | Set for your organization |
| `TIMEZONE` | Calendar day boundary and displayed meeting times | `America/Sao_Paulo`; align with workflow schedule |
| `FOLLOWUP_KEYWORDS` | Comma-separated follow-up meeting title/type terms | `follow-up,follow up,followup` |
| `TLDV_API_KEY` | API key from your own tl;dv account | Secret; needed only for follow-up |
| `TLDV_LOOKBACK_DAYS` | Maximum prior-meeting history; searched in 90-day windows | `730` (1–3650) |
| `LLM_PROVIDER` | LLM provider: `openai` or `anthropic` (Claude) | `openai` for backward compatibility |
| `LLM_MODEL` | Model available to the selected API, supporting native web search | Required |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | API key for the selected provider only | Secret; never commit |
| `PRODUCT_NAME`, `PRODUCT_CONTEXT` | Product name and verified workflow context | Optional |
| `REPORT_LANGUAGE` | Report language | `en` or `pt-BR` |
| `CRM_MODE` | CRM integration strategy | `none`, `api`, or `json` |

The complete set of environment variables is documented in [`.env.example`](../.env.example).

### 1. Google Calendar and Gmail

In Google Cloud, enable Google Calendar API and Gmail API, configure the OAuth consent screen, and create a Desktop application OAuth client. Download its JSON locally as `client_secret.json`.

```bash
python -m pip install google-auth-oauthlib
python authorize_google.py
```

Authorize using the account that will receive these reports. The helper saves `google_token.private.json` on your computer. Use its three values in your local environment or protected GitHub secrets:

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`

The scopes are calendar read-only, Gmail read-only for duplicate checks, and Gmail send. Your organization may require administrator approval. A long-running job needs a valid refresh token; token lifetime depends on Google OAuth and organization settings.

### 2. AI provider and product context

Choose one supported LLM provider. The Python prompts and meeting workflow do not depend on a specific model brand. No chat subscription or account with the other provider is required.

| Provider | `LLM_PROVIDER` | Required secret | Web capability |
|---|---|---|---|
| OpenAI | `openai` | `OPENAI_API_KEY` | Responses API web search |
| Anthropic (Claude) | `anthropic` | `ANTHROPIC_API_KEY` | Messages API web search server tool |

Set `LLM_MODEL` to an exact model ID available to your API account that supports the corresponding native search tool. Enable web search in the provider's console if required. Do not set both API keys unless you explicitly need both for separate deployments. The code selects only the configured provider and does not fall back to a different one automatically.

For Claude, for example, configure your private `.env` or the corresponding repository variables/secrets:

```dotenv
LLM_PROVIDER=anthropic
LLM_MODEL=
ANTHROPIC_API_KEY=
```

Fill in your selected model ID and API key. Leave the OpenAI key empty. For existing OpenAI deployments, the legacy `OPENAI_MODEL` variable remains supported when `LLM_MODEL` is unset. A chat subscription is not an API key.

The adapter boundary is `Intelligence.ask()`; additional providers can be integrated by implementing the same interface, including a separate public web-search mode with provider-supplied citations. Other LLM APIs are not automatically compatible. Both supported adapters have mocked tests; live access and quality must be verified with your own provider credentials.

Configure the implementation context for the product you work with:

```dotenv
PRODUCT_NAME='Your SaaS product'
PRODUCT_CONTEXT='Describe the product, supported workflows, typical implementation milestones, and success criteria.'
REPORT_LANGUAGE=en
TIMEZONE=America/Sao_Paulo
ONBOARDING_KEYWORDS=onboarding,kickoff
FOLLOWUP_KEYWORDS='follow-up,follow up,followup'
```

Use `pt-BR` to receive Brazilian Portuguese reports. If you leave the product context empty, the agent gives general implementation recommendations rather than inventing product capabilities. Keep the product context free of secrets or sensitive client information.

LLM API usage is billed according to your chosen provider and may be separate from a chat subscription. Check API project budgets before activating scheduled runs. A live dry run may still use billable API calls; the offline demo does not.

### 3. Optional CRM — bring your own provider

The project does not depend on any particular CRM. Choose the approach that matches your provider:

| Mode | Use case |
|---|---|
| `none` | Run using only Calendar + AI. Missing CRM context is explicitly flagged. |
| `api` | Use an HTTPS JSON search endpoint from your CRM or your own lightweight adapter. |
| `json` | Test locally with a private JSON export. |

For `api` mode, look up the documented endpoint and authentication method for your chosen CRM. Configure your credentials, search parameters and response mapping. The program never assumes that different CRM providers use the same endpoint or field names.

#### Example: generic GET-based CRM lookup

This is a fictional example — replace the URL, field names and token with your provider's documented values:

```dotenv
CRM_MODE=api
CRM_API_URL=https://crm.example/api/customers/search
CRM_API_TOKEN='YOUR_PRIVATE_TOKEN'
CRM_API_METHOD=GET
CRM_AUTH_HEADER=Authorization
CRM_AUTH_SCHEME=Bearer
CRM_EMAIL_PARAM=email
CRM_ITEMS_PATH=results
CRM_FIELD_MAP='{"email":"properties.email","company":"properties.company","package":"properties.plan","sales_owner":"properties.owner","sales_impact":"properties.handoff_notes"}'
```

The lookup calls the configured endpoint with the booking email as a query parameter. If your provider uses a raw API key header, set `CRM_AUTH_HEADER` to the documented header name and `CRM_AUTH_SCHEME=none`.

The example expects this kind of response:

```json
{
  "results": [
    {
      "properties": {
        "email": "contact@company.example",
        "company": "Fictional Company",
        "plan": "Professional Annual",
        "owner": "Example Seller",
        "handoff_notes": "Customer wants to improve sales team efficiency."
      }
    }
  ]
}
```

The JSON path `CRM_ITEMS_PATH=results` locates the records; leave it empty if the endpoint returns a record or array at the root. `CRM_FIELD_MAP` maps the provider's nested paths to the normalized customer fields. The normalized fields are `email`, `company`, `package`, `sales_owner`, and `sales_impact`. Only the exact account email is accepted; multiple exact records are treated as ambiguous.

#### Example: generic POST-based CRM search

Some CRM APIs require a POST request to search without modifying records:

```dotenv
CRM_API_METHOD=POST
CRM_API_BODY_TEMPLATE='{"filters":[{"field":"email","operator":"eq","value":"{{email}}"}]}'
CRM_ITEMS_PATH=results
```

The assistant replaces the literal `{{email}}` placeholder in JSON string values. Adjust the template, response path, and mapping to the actual provider specification. Optional static query parameters can be specified with `CRM_API_QUERY_JSON`.

**Important:** use a read-only search endpoint, not a write endpoint. This generic HTTP interface does not implement provider-specific OAuth refresh flows, CRM pagination, multiple requests for related notes, or provider-specific search behavior. If your CRM requires those, build a small authenticated read-only adapter that handles them and returns the normalized record shown below. Set the adapter URL and credentials in the same `api` mode.

#### Normalized adapter / JSON data format

An adapter can return a record or a list directly using these fields:

```json
{
  "email": "contact@company.example",
  "company": "Fictional Company",
  "package": "Professional Annual",
  "sales_owner": "Example Seller",
  "sales_impact": "Main pain, purchase reason, and relevant sales handoff notes."
}
```

Return an empty list when no customer is found. For local `json` mode, place an array of normalized customer records in `crm.private.json` and set `CRM_JSON_FILE=crm.private.json`. That file is ignored by Git. The fictional example is under `examples/`.

Only the email field is required to match an account. Missing sales notes and other fields remain unidentified. A purchased plan is not evidence of the customer's core pain.

### 4. Connect tl;dv for follow-up

Generate an API key for the same user's tl;dv account in [personal API settings](https://tldv.io/app/settings/personal-settings/api-keys). Confirm your plan and organization authorize API access to meeting transcripts/notes. Add the key to your private `.env` or GitHub Actions secret named `TLDV_API_KEY`; never put it in repository variables or commit it.

The adapter uses the tl;dv meeting-list, transcript and notes REST endpoints with read-only requests. It searches only meetings the key owner participated in, verifies the customer account or confirmed invitee by exact email, and selects the most recent prior meeting before both the run and today's appointment. A different corporate-domain consultant email is not accepted as the sole match. It checks all pages within a time window, then extends the lookback (default 730 days, configurable). If the last verified transcript is unavailable, it attempts notes from that very meeting. If neither exists or no matching meeting is found, the report explicitly identifies the missing evidence. Authentication or transient API failures fail that meeting's processing without stopping other meetings; see job status and retry manually while still on the same day.

The transcript/notes are sent to the configured AI provider for summarization without web search. Obtain the required customer/organization approval before using real recordings.

### 5. Run locally

```bash
# Edit the .env created above with your own secrets and settings.
set -a
source .env
set +a

python assistant.py               # live dry run: no email, aggregate logs only
python assistant.py --send        # deliver to the authenticated manager mailbox
```

Normal and manual runs check today's local calendar window (midnight to the next midnight, exclusive), regardless of booking creation date. They do not scan tomorrow's or later appointments. The Gmail sent marker is checked before generating a brief and again before sending. Meetings added after the morning run are covered only if you rerun manually that day; there is no hourly polling or retroactive backfill.

For reliable matching, ask customers for their SaaS account email during booking. The parser can also use an explicit invitee or one unambiguous external attendee. Ambiguous, cancelled, internal and group meetings are skipped; recurring customer follow-ups may be processed, but recurring onboardings are excluded. Event types are identified from titles or an explicitly labelled event type in the description. Configure keyword variations for your booking forms.

### Execution modes

| Command | Network access | Generates a live report | Sends email |
|---|---|---|---|
| `python assistant.py --demo` | No | No — fictional sample | No |
| `python assistant.py` | Yes | Yes, if eligible bookings exist | No |
| `python assistant.py --send` | Yes | Yes, if eligible bookings exist | Yes |

A live dry run performs the API work but logs only aggregate counts, not customer information or full report contents.

**Example scenario:** at 08:00, the manager's calendar has an onboarding at 10:00 and a follow-up at 14:00. The first generates a CRM/public research brief; the second finds the most recent verified previous meeting and summarizes what was discussed, the explicitly recorded pending tasks, and suggested next topics. Each eligible event gets its own email; if there are no eligible meetings or all are already reported, no new emails are sent.

## Deployment with GitHub Actions

Publish this repository as a portfolio project. For an actual customer-data deployment, prefer a **private repository** and obtain organizational approval. GitHub repository variables are not suitable for secret information.

After creating an empty GitHub repository:

```bash
git init
git add .
git commit -m "Initial AI onboarding assistant"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/ai-onboarding-assistant.git
git push -u origin main
```

If your GitHub repository already exists, do not initialize another repository. Copy the updated project files (including the hidden `.github/workflows/` directory and `.env.example`) into its local clone, then review and push the changes:

```bash
git status
python -m unittest discover -s tests -v
git add assistant.py README.md CHANGELOG.md .env.example .github/workflows/onboarding.yml tests/ docs/
git commit -m "Add daily onboarding and tl;dv follow-up preparation"
git push
```

Leave your populated local `.env` and credentials untouched. Check the complete migration notes in [CHANGELOG.md](../CHANGELOG.md).

Go to **Settings → Secrets and variables → Actions**.

| Secrets | Variables |
|---|---|
| GOOGLE_CLIENT_ID | GOOGLE_CALENDAR_ID (default primary) |
| GOOGLE_CLIENT_SECRET | FOLLOWUP_KEYWORDS |
| GOOGLE_REFRESH_TOKEN | TLDV_LOOKBACK_DAYS (default 730) |
| GOOGLE_ORGANIZER_EMAIL (optional) | TIMEZONE (default America/Sao_Paulo) |
| REPORT_RECIPIENT | ONBOARDING_KEYWORDS |
| INTERNAL_DOMAINS (optional) | PRODUCT_NAME, PRODUCT_CONTEXT (non-sensitive only) |
| OPENAI_API_KEY (only for OpenAI) | LLM_PROVIDER, LLM_MODEL, REPORT_LANGUAGE |
| ANTHROPIC_API_KEY (only for Claude) | OPENAI_MODEL (legacy fallback only) |
| TLDV_API_KEY (for follow-ups) | |
| CRM_API_URL (optional) | CRM_MODE (none or api) |
| CRM_API_TOKEN (optional) | CRM_API_METHOD, CRM_AUTH_HEADER, CRM_AUTH_SCHEME |
| | CRM_EMAIL_PARAM, CRM_ITEMS_PATH, CRM_FIELD_MAP |
| | CRM_API_QUERY_JSON, CRM_API_BODY_TEMPLATE |
| | ENABLE_AUTOMATION, ENABLE_EMAIL_SEND |

The workflow is disabled until `ENABLE_AUTOMATION=true`. It runs in dry-run mode until `ENABLE_EMAIL_SEND=true`. Use Actions → AI Onboarding Assistant → Run workflow to test manually. It is scheduled every day at 08:00 in `America/Sao_Paulo` (including weekends). If you change `TIMEZONE`, update the workflow's schedule timezone as well. Existing `START_AT` and `HORIZON_DAYS` variables may be removed; they are no longer used. GitHub scheduling can be delayed or dropped during high load; public inactive repositories may have their schedules disabled after 60 days. Set up a monitored private production scheduler if delivery timing is critical.

Pause any existing parallel onboarding automation before enabling real sends from this repository. Deduplication markers are not guaranteed to match across separate implementations.

## Troubleshooting

| Symptom | What to check |
|---|---|
| No eligible meetings | Confirm the calendar ID, organizer, local timezone, and onboarding/follow-up keywords. Ensure the customer-specific event is confirmed and starts today. |
| No prior follow-up evidence | Check the booking account/invitee email, authorized tl;dv key, lookback, and recording/transcript access. Notes from the same meeting may be used. |
| tl;dv authentication or API failure | Verify `TLDV_API_KEY`, key-owner access and API limits. Retry manually on the same day after fixing the issue; other events continue. |
| No CRM match | Confirm the booking account email, API response path, field mapping and access permissions. The lookup must return one exact email match. |
| Wrong or incomplete purchase context | Map the sales handoff field to `sales_impact`. Some providers need a separate adapter to collect related notes. |
| Google authentication failure | Verify API enablement, consent and scopes, OAuth client values and refresh token validity. Re-authorize locally if required. |
| LLM API failure | Check the selected provider, its API key, model availability, web search support and usage limits. |
| Job succeeds but no email arrives | Check the duplicate count, `--send` flag or GitHub `ENABLE_EMAIL_SEND` variable, and the authenticated recipient. |
| Scheduled job does not start | Confirm `ENABLE_AUTOMATION=true`, Actions is enabled and the workflow is on the default branch. |

## Privacy, safety and reliability

- No real client records or credentials are included. Never commit private exports, OAuth files or API keys.
- The recipient must match the authenticated Gmail account. Reports are not sent to customers.
- API calls use HTTPS and do not forward credentials through redirects.
- Public web research receives only a corporate domain or public company name, not individual email addresses, account notes or private product context. If the provider returns no citations, company details remain unconfirmed.
- Private CRM context and tl;dv transcripts/notes are analyzed separately without a web tool. Obtain organizational consent for processing customer material with your configured AI provider and follow privacy and data-retention requirements.
- Private data is not written to the repository. CI logs show aggregate counts, not report contents.
- Missing or ambiguous information remains unknown rather than being inferred as fact. An unconfirmed CRM match is never assigned based solely on company similarity.
- Best-effort email deduplication uses a stable event-ID hash in sent messages. Deleting sent messages, concurrent external runs or new event IDs can cause duplicates. This is not an exactly-once delivery guarantee.

## Measuring impact in your own workflow

The repository does not claim a measured productivity gain. If you pilot it with your team, track:

- Preparation time per onboarding and follow-up before and after introducing the assistant.
- Percentage of follow-ups with a verified previous meeting, transcript/notes and accurate pending items.
- Percentage of bookings that match an exact CRM account.
- Percentage of matched handoffs that explain the purchase motivation.
- Accuracy and usefulness of the briefing, reviewed by the Implementation Manager.
- Successful delivery rate and duplicate-report rate.

These measures help determine whether the automation is reducing administrative work without compromising the quality of the onboarding.

## API references

- [Google Calendar Events.list](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)
- [Gmail message listing and search](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list)
- [Gmail sending messages](https://developers.google.com/workspace/gmail/api/guides/sending)
- [Google OAuth 2.0 for desktop applications](https://developers.google.com/identity/protocols/oauth2/native-app)
- [OpenAI Responses API web search](https://developers.openai.com/api/docs/guides/tools-web-search)
- [Anthropic Claude Messages API web search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool)
- [tl;dv REST API](https://doc.tldv.io/index.html)
- [GitHub Actions scheduled workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

