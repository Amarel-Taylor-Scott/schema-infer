# Contributing

Thanks for helping improve **schema-infer**!

## Dev setup

```bash
pip install -e ".[dev]"
pytest -q                    # runs fully offline; no network, no fixtures to download
```

## Where things live

- **Inference (types, required/optional, merging, formats, enums)** -> `schema_infer/infer.py`
- **Subset validator** -> `schema_infer/validate.py`
- **CLI (`infer` / `check` / `version`)** -> `schema_infer/cli.py`

Keep it **dependency-free** (json + re + argparse). New behavior comes with tests that
assert on the inferred schema *and*, where relevant, that the validator accepts the
original samples (round-trip).

## Design rules

- **Never invent constraints the samples don't justify.** Inference is conservative by
  default; anything that could over-fit (like `--enum`) is opt-in.
- Merging must stay **associative**: `merge(merge(a, b), c)` and `merge(a, merge(b, c))`
  produce the same schema. `_explode()` exists to keep that true when re-merging
  already-merged nodes.
- The emitted schema must be valid JSON Schema draft 2020-12 that real validators
  (e.g. `jsonschema`) accept unchanged.

## Reporting issues

Use the issue templates. For anything security-sensitive, see [SECURITY.md](SECURITY.md).
