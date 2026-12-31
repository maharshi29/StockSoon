# Pre-publication checklist

Use this checklist for each proposed public revision of StockSoon. The checked items record local review of the portfolio copy. A public release requires a separate decision by Maharshi Patel.

## Source and evidence

- [x] Inspect the [README](../README.md) and [license](../LICENSE) for author attribution, reproducible claims and third-party exclusions.
- [x] Tie all eight model rows to the [validation CSV](../reports/demo/comparison.csv). Label the final holdout separately.
- [x] Reproduce the [independent check](../reports/demo/independent_check.json) on generated data. Confirm that the 90% interval target and measured coverage differ.
- [x] Verify the [inventory comparison](../reports/demo/simulation.json) includes unmet units, fill rate and mean inventory.
- [x] Capture all eight [application pages](../docs/dashboard.md) with generated data. Inspect captions and synthetic labels.
- [x] Render Mermaid diagrams locally and compare database relationships with SQLAlchemy foreign keys.
- [x] Check relative paths and headings using `python scripts/check_docs.py`. Exercise local links and the README API request.
- [x] Inspect Git exclusions and the Docker build context for settings, raw datasets, development environments, caches and trained models.
- [x] Run the locked Python installation, dependency compatibility check, Ruff, automated tests and [reproduction steps](../docs/reproduce.md).

## Before making a repository public

- [ ] Confirm the account, repository name, intended visibility and authorization to publish.
- [ ] Review the actual staged file list and diff with `git status --short`, `git diff --cached --stat` and `git diff --cached --check`. Scan staged content and any imported history for secrets and private data.
- [ ] Recheck the LinkedIn profile in a browser. Automated access was restricted. Check the public profile and dataset links again at publication time.
- [ ] Preview the rendered README, badge sizes, images and diagrams on GitHub. Set the description and topics. Leave the website field empty until a real demo exists.
- [ ] Verify Docker Compose on a Docker host and check Windows and macOS launches before advertising platform support. Keep untested environments in the [verification notes](../docs/verification.md).
- [ ] Check hosted Actions after an authorized push. Only add a live workflow badge once the workflow exists and has run.
- [ ] After publication, repeat the quick start from a fresh clone. Keep the official M5 benchmark and customer outcomes out of claims unless measured separately.
