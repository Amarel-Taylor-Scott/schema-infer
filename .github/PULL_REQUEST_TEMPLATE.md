## What does this PR do?

<!-- Inference change? validator keyword? new CLI flag? -->

## Checklist

- [ ] Tests added/updated and `pytest -q` passes (offline)
- [ ] `python -m compileall schema_infer` is clean
- [ ] Inference stays conservative (no constraints the samples don't justify; over-fitting is opt-in)
- [ ] Stays dependency-free (json + re + argparse)
