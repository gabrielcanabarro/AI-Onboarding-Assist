<div align="center">

# AI Onboarding Assistant

AI-powered meeting preparation for Implementation Managers and Customer Success professionals.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![Tests](https://img.shields.io/badge/Offline%20Tests-57%20Passing-16a34a)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-MVP-orange)

[Overview](#overview) · [Features](#key-features) · [How it works](#how-it-works) · [Quick start](#quick-start)

</div>

## Overview

Preparing for customer meetings often means switching between calendars, CRM platforms, company websites, and recordings of previous conversations.

The AI Onboarding Assistant is an open-source project designed to automate this preparation process. It uses a configurable large language model (LLM), with built-in adapters for OpenAI and Anthropic Claude. The project is not tied to one AI provider.

Every day at 8:00 AM, the assistant checks Google Calendar, identifies onboarding and follow-up meetings scheduled for that day, and generates personalized preparation reports delivered directly to the Implementation Manager's inbox when email delivery is enabled.

The goal is not to replace Customer Success professionals, but to eliminate repetitive tasks, preserve customer context, and give professionals more time to focus on delivering value.

## Key Features

### Onboarding Preparation

- Company and business overview.
- Customer pain points and purchase motivation, when documented.
- Potential ideal customer profile (ICP).
- Five personalized strategic questions.
- Tailored implementation recommendations.
- Relevant sales information from the CRM, when available.

### Follow-up Preparation

- Summary of the most recent verified customer meeting.
- Analysis of previous meeting transcripts or notes through tl;dv.
- Key discussion points, challenges, and decisions.
- Outstanding tasks and commitments.
- Responsibilities and deadlines, when documented.
- Suggested agenda for the upcoming meeting.

### Automation

- Daily execution at 8:00 AM (America/Sao_Paulo).
- Automatic meeting identification.
- Personalized email reports.
- Best-effort duplicate prevention.
- Configurable CRM integration.
- Separation of private customer information from public web research.

## How It Works

```mermaid
flowchart TD
    A[Daily Schedule - 08:00 AM] --> B[Google Calendar]
    B --> C{Meeting Type}
    C -->|Onboarding| D[Public Company Research]
    C -->|Onboarding| E[CRM Sales Context]
    C -->|Follow-up| F[tl;dv Meeting History]
    F --> G[Transcript or Meeting Notes]
    D --> H[AI Onboarding Report]
    E --> H
    G --> I[AI Follow-up Report]
    H --> J{Delivery Enabled?}
    I --> J
    J -->|Yes| K[Gmail Inbox]
    J -->|No| L[Dry Run]
```

## Tech Stack

| Technology | Purpose |
|---|---|
| Python 3.11+ | Core application and workflow |
| Configurable LLM (OpenAI or Anthropic Claude) | AI research and report generation |
| Google Calendar API | Meeting identification |
| Gmail API | Automated report delivery |
| CRM API / JSON | Optional customer and sales information |
| tl;dv API | Meeting transcripts and conversation history |
| GitHub Actions | Scheduled execution and automated tests |

## LLM Configuration

Choose your preferred supported provider in `.env`:

| Provider | `LLM_PROVIDER` | API key variable |
|---|---|---|
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Anthropic (Claude) | `anthropic` | `ANTHROPIC_API_KEY` |

Set `LLM_MODEL` to a compatible model with native web search. Only the selected provider needs a key. Both adapters support public company research and private meeting analysis; additional providers can be added via the adapter interface. Other LLMs require an adapter. Live validation requires your own API access.

## Quick Start

Run the offline demonstration:

```bash
python assistant.py --demo
```

The demonstration uses fictional customer data and requires no API credentials.

For live configuration, create your environment file:

```bash
cp .env.example .env
```

Follow the [setup guide](docs/SETUP.md) to configure the required integrations.

## Testing

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

The current implementation has passed 57 offline unit and mocked integration tests. Live API integration and end-to-end delivery require validation before production deployment.

## Roadmap

- [x] Google Calendar integration.
- [x] AI-powered company research.
- [x] Configurable CRM integration.
- [x] Automated email delivery.
- [x] Daily meeting preparation.
- [x] tl;dv transcript and notes integration.
- [x] Follow-up report generation.
- [ ] Measure preparation time savings.
- [ ] Expand CRM integrations.
- [ ] Collect feedback from Customer Success professionals.
- [ ] Add operational monitoring.

## Documentation

- [Setup Guide](docs/SETUP.md)
- [Environment Configuration](.env.example)
- [Changelog](CHANGELOG.md)

## Contributing

Suggestions, feedback, and contributions are welcome from developers, Implementation Managers, and Customer Success professionals interested in AI-powered workflows.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

## Author

Gabriel Canabarro — Implementation & Customer Success Professional

---

*Less preparation. More meaningful conversations. Better customer outcomes.*
