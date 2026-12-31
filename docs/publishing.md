# Publish a StockSoon change with PowerShell

Git records your project locally. GitHub hosts the commits you push. You can edit a file after staging it, so always check the staged copy before committing.

## 1. Check where you are

Open PowerShell in the folder containing `pyproject.toml`. Run each line separately and read its output.

```powershell
Get-Location
git rev-parse --show-toplevel
git status --short --branch
git remote -v
```

- `Get-Location` prints the current folder.
- `git rev-parse --show-toplevel` prints the root of the repository. Stop if it points to your home folder or another project.
- `git status` shows your branch and changes. The first column shows staged changes, the second shows unstaged changes, and `??` marks new files Git has yet to track.
- `git remote -v` shows the addresses Git uses to fetch and push. Check the owner and repository name. Keep credentials out of URLs.

## 2. Start from the latest main branch

For a new change, start with a clean working tree. If you already have edits, review them before switching branches.

```powershell
git switch main
git pull --ff-only origin main
git switch -c docs/quick-start
```

- `switch main` selects your local main branch.
- `pull --ff-only` downloads changes from the remote named `origin` and stops if updating your branch would require a merge.
- `switch -c` creates a branch and selects it. Choose a fresh name for each change.

## 3. Practice staging

Edit one sentence in `README.md` and save it. Then try these commands.

```powershell
git diff -- README.md
git add -- README.md
git diff --cached --stat
git diff --cached
git diff --cached --check
```

- `diff` shows unstaged edits. Press `q` to close the pager if it opens.
- `add` stages the saved version for the next commit. The `--` separates paths from options.
- `diff --cached --stat` summarizes the staged files. Remove `--stat` to inspect the actual lines.
- `--check` reports whitespace problems and conflict markers. A successful check usually prints nothing.

Try `git restore --staged -- README.md` to unstage your file while keeping the edits. Check `git status --short` and stage the file again when ready.

## 4. Check privacy and run tests

```powershell
git check-ignore -v .env .streamlit/secrets.toml data/raw/sales.csv runtime/local.db
git ls-files -- .env .streamlit/secrets.toml runtime
gitleaks git --staged --redact
uv sync --frozen --python 3.12 --extra dev --extra explain
.\.venv\Scripts\python.exe scripts/check_docs.py
.\.venv\Scripts\python.exe -m pytest -q
```

- `check-ignore -v` names the rule excluding each path. `ls-files` lists tracked matches and should print nothing for these private paths. [GitHub's ignore guide](https://docs.github.com/en/get-started/git-basics/ignoring-files) explains how to handle previously tracked files.
- [Gitleaks](https://github.com/gitleaks/gitleaks) scans the staged changes and redacts findings. Install the CLI first if needed. Stop on any finding or failed command. Inspect screenshots, notebook outputs and data manually. The checked-in sample and demo reports are synthetic. Replacing their contents with private records would publish those records.
- `uv sync` sets up the project environment from the lockfile with development and explanation tools. It can update the packages in `.venv`. The next commands check documentation and run tests in that environment.

If you accidentally publish a credential, revoke or rotate it immediately. Removing the latest copy leaves earlier commits accessible.

## 5. Save and share

```powershell
git commit -m "Clarify the local demo instructions"
git log -1 --oneline
git push -u origin docs/quick-start
git status --short --branch
```

- `commit -m` records the staged snapshot locally with a message describing the change.
- `log -1 --oneline` prints the newest commit's short ID and message.
- `push` uploads commits. The `-u` option connects this branch to its GitHub counterpart so future pushes can use `git push`.
- `status` should show the upstream branch and any remaining edits.

Open a pull request into `main` on GitHub. Review **Files changed** and the [Actions checks](https://github.com/maharshi29/StockSoon/actions) before merging. The hosted scan runs after upload, so run the local scan first.
