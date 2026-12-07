# HarnessGuard

**Independent verification for AI coding agents.**

HarnessGuard is a local-first, downloadable skill and Python verification engine that independently verifies whether AI coding agents have actually completed GitHub operations (issues, pull requests, and CI checks) according to explicit task contracts.

## Core Principles

1. **Read-only verification boundary**: HarnessGuard never performs write operations; it independently reads external state.
2. **Explicit separation of execution and verification**: An agent claiming success is not proof of completion.
3. **Three-state status model**:
   - `VERIFIED`: All required assertions passed against authoritative observations.
   - `FAILED`: A required assertion contradicted an authoritative observation, or the resource does not exist with confirmed access.
   - `UNKNOWN`: Insufficient verification evidence (missing permissions, rate limits, network/API errors, or pending CI checks).

## Installation

### Python SDK & CLI

```bash
pip install -e .
```

### Install as an Agent Skill

Copy `skill/` into your agent's skills directory:
- `.agents/skills/harnessguard/`
- `.claude/skills/harnessguard/`
- `.github/skills/harnessguard/`

## Quick Start

### Python SDK

```python
from harnessguard import HarnessGuard

guard = HarnessGuard(provider="github")

result = guard.verify({
    "operation": "issue.create",
    "target": {"owner": "example", "repo": "project"},
    "resource": {"number": 42},
    "assertions": [
        {"field": "title", "operator": "equals", "expected": "Fix login bug"}
    ],
})

print(result.status)
print(result.evidence)
```

### CLI

```bash
harnessguard verify examples/create-issue.json
harnessguard verify examples/create-pr.json
```

## Running Tests

```bash
pytest
# or with unittest:
PYTHONPATH=src python -m unittest discover -s tests
```
