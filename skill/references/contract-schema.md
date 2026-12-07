# HarnessGuard Task Contract Schema (v0.1)

```json
{
  "version": "0.1",
  "provider": "github",
  "operation": "pr.create",
  "target": {
    "owner": "example",
    "repo": "project"
  },
  "resource": {
    "type": "pull_request",
    "number": 12
  },
  "assertions": [
    {
      "field": "title",
      "operator": "equals",
      "expected": "Add authentication",
      "required": true
    },
    {
      "field": "base.ref",
      "operator": "equals",
      "expected": "main",
      "required": true
    },
    {
      "field": "checks.status",
      "operator": "equals",
      "expected": "completed",
      "required": false
    }
  ]
}
```

## Supported Operators

- `equals`
- `not_equals`
- `contains`
- `in`
- `exists`
- `is_true`
- `is_false`
