# Cager agent (Python)

This directory is pushed to Cager with the `cager_push` tool (`path` = this directory). Keep it pushable:
- Python layout: `pyproject.toml` plus `uv.lock` at the root. After any change to dependencies or to `[project].name` run `uv lock`, or the build's `uv sync --frozen` fails.
- Entrypoint: `main.py` at the root, or exactly one `[project.scripts]` entry. Not both styles mixed with several scripts.
- Exactly one language layout: no `package.json`, `go.mod` or `requirements.txt` here. A root `Dockerfile` replaces all of this.
- No symbolic links, no paths outside printable ASCII. `.git/` is never sent.
- The process must exit 0 on success. It runs with no environment and no open internet.
- Model calls go through the gateway: read `api_key`, `endpoint`, `model` from `/run/secrets/gateway`, POST `<endpoint>/chat/completions`.
- Never print the key or write secrets into the source.
- New agent: `cager_new` with `name` and `dir` writes this template into an empty directory; then push that directory.
- Login: do not sign in first. Call `cager_push` or `cager_run` directly; only when it is refused for a missing or expired login (`login-required` or `login-expired`), call `cager_login` with `wait_seconds: 15` and the scope it needs (`draft:push` to push; `run:start` and `run:read` to run), show the human the code and URL, call it again once they say they approved, then repeat the refused call.
- Push: `cager_push` with `path` and no `name`: the draft is named after `[project].name` in `pyproject.toml` (the directory's name if there is none). The agent id is the draft id without its `.vN` suffix (`tn-…-<name>`).
- Release: the human presses Deploy and Approve in the console, under Agent library. You cannot approve a release.
- Run: `cager_run` with `action: start`, the agent id and `environment: dev`, then `cager_runs` with the run id until it is `succeeded` or `failed`. Logs and signed evidence are in the console.
