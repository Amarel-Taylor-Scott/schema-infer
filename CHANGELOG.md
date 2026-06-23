# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-06-23

### Added
- `schema-infer infer` — infer a JSON Schema (draft 2020-12) from JSON / JSONL samples:
  type unions (incl. nullable), required-vs-optional from presence across samples,
  recursive object merging, merged array `items`, `anyOf` for mixed structures,
  conservative `format` detection (`date-time`/`date`/`email`/`uri`), and opt-in `enum`
  inference.
- `schema-infer check` — validate data against a schema using a built-in, dependency-free
  subset validator (`type`, `properties`, `required`, `items`, `enum`, `anyOf`; opt-in
  `format`).
- Library API: `infer_schema`, `validate`, `is_valid`, `SCHEMA_URI`.
- Pure-standard-library implementation (json + re + argparse), offline test suite, and CI
  on Python 3.10–3.12.

[0.1.0]: https://github.com/Amarel-Taylor-Scott/schema-infer/releases/tag/v0.1.0
