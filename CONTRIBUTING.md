# Contributing

New to Git? Follow the [PowerShell walkthrough](docs/publishing.md) to review, scan and push a change.

Use Python 3.12 and `uv sync --frozen --extra dev --extra explain`. Work on a feature branch. Keep generated resources under runtime and use synthetic fixtures. Run the README checks and update uv.lock with uv lock whenever dependencies change.

Run `python scripts/check_docs.py` before submitting documentation. The check validates local links, headings, the README comparison and locked library badges. See the [pre-publication checklist](.github/PRE_PUBLICATION.md) for online and manual checks.

For feature changes, perturb future observations and compare earlier predictions. For evaluation changes, preserve the untouched holdout and record the exact cutoffs. Attach synthetic benchmarks, adverse cases and assumptions. Keep API changes compatible under /api/v1 or introduce a new version. Generate a new Alembic revision for schema changes and test it against an empty database and an upgraded copy. Never commit private datasets, keys or executable model files.
