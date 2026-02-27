# Repo Auditor

Multi-model adversarial compliance & code review platform.

Scans your repositories and runs **security**, **banking regulatory**, **specification quality**, and **code review** audits across **2-3 different LLM models** simultaneously. Then compares their findings to produce **delta reports** showing where they agree, disagree, and what each uniquely caught.

## Why Adversarial?

A single model review has blind spots. By running the same audit across GPT-4.1, Claude Sonnet, and Gemini Flash:

- **Consensus findings** (2+ models agree) have high confidence
- **Severity disagreements** highlight subjective risk assessments
- **Unique findings** (only one model caught it) surface blind spots
- **Score spread** shows how much the models disagree overall

## Audit Categories

| Category | What It Checks |
|----------|---------------|
| **Security** | OWASP Top 10, CWE/SANS Top 25, secrets exposure, injection, auth, crypto, dependencies |
| **Regulatory** | SOX, PCI-DSS, GLBA, GDPR/CCPA, FFIEC, BSA/AML — banking & financial compliance |
| **Specification** | README accuracy, spec-to-code alignment, API docs, architecture docs, missing docs |
| **Code Review** | Code quality, error handling, concurrency, performance, testing, architecture patterns |

## Models (Adversarial Triad)

| Provider | Default Model | Config Key |
|----------|--------------|------------|
| OpenAI | `gpt-4.1` | `OPENAI_MODEL` |
| Anthropic | `claude-sonnet-4-20250514` | `ANTHROPIC_MODEL` |
| Google | `gemini-2.0-flash` | `GOOGLE_MODEL` |

Set at least 2 provider API keys for meaningful adversarial comparison. All 3 is ideal.

## Setup

```bash
# Clone
git clone https://github.com/btimmeny/repo-auditor.git
cd repo-auditor

# Virtual environment
python -m venv .venv
source .venv/bin/activate

# Install
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your API keys and target repo paths

# Run
python app.py
# Server starts on http://0.0.0.0:8200
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check — shows configured models and repos |
| `POST` | `/audit/start` | Start an adversarial audit pipeline |
| `GET` | `/audit/runs` | List all pipeline runs |
| `GET` | `/audit/runs/{run_id}` | Get full run details (all findings + deltas) |
| `GET` | `/audit/runs/{run_id}/summary` | Get Markdown summary report |
| `GET` | `/audit/runs/{run_id}/delta/{category}` | Get delta report for one category |
| `GET` | `/models` | List configured LLM models |

## Usage

```bash
# Start the server
python app.py

# Run audits on all configured repos (uses TARGET_REPOS from .env)
curl -X POST http://localhost:8200/audit/start \
  -H "Content-Type: application/json" \
  -d '{}'

# Run on specific repos with specific categories
curl -X POST http://localhost:8200/audit/start \
  -H "Content-Type: application/json" \
  -d '{
    "repo_paths": ["/path/to/repo1", "/path/to/repo2"],
    "categories": ["security", "regulatory"]
  }'

# Check status
curl http://localhost:8200/audit/runs

# Get summary report (Markdown)
curl http://localhost:8200/audit/runs/{run_id}/summary

# Get security delta specifically
curl http://localhost:8200/audit/runs/{run_id}/delta/security
```

## Output

Reports are saved to `audit_reports/{run_id}/`:

```
audit_reports/
  {run_id}/
    SUMMARY.md              # Top-level pipeline summary
    pipeline_run.json       # Full JSON data
    repo-pilot/
      security_delta.md     # Security audit delta report
      security_delta.json
      regulatory_delta.md
      regulatory_delta.json
      specification_delta.md
      code_review_delta.md
    retail-agent-swarm/
      security_delta.md
      ...
```

## Delta Report Format

Each delta report shows:

1. **Score Comparison** — How each model scored the repo (0-10)
2. **Consensus Findings** — Issues flagged by 2+ models (high confidence)
3. **Severity Disagreements** — Where models rate the same issue differently
4. **Unique Findings** — Issues only one model caught (review carefully)
5. **Consensus Rate** — Percentage of findings with multi-model agreement

## License

MIT
