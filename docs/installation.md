# Installing HarnessGuard

## 1. Install the Python Engine & CLI

```bash
pip install -e .
```

## 2. Configure Read-Only GitHub Access

HarnessGuard uses:
1. `HARNESSGUARD_GITHUB_TOKEN` or `GITHUB_TOKEN` / `GH_TOKEN` environment variable (recommended: fine-grained PAT with `Issues: read`, `Pull requests: read`, `Checks: read`).
2. `gh auth token` if the GitHub CLI is authenticated locally.

## 3. Install the Agent Skill

Copy the `skill/` directory to your agent's skill location:
- `.agents/skills/harnessguard/`
- `.claude/skills/harnessguard/`
- `.github/skills/harnessguard/`
