# Security Policy

`schema-infer` reads JSON/JSONL locally and makes no network calls. It parses input with
the standard-library `json` module and never executes input data.

- Inputs (and inferred schemas) may contain sensitive field names or values; handle them
  under your own data-governance rules.

## Reporting

Email **amarel.taylor.s@gmail.com** for any security concern rather than opening a public
issue.
