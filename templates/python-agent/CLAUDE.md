# Cager agent (Python)

This directory is pushed to Cager with the `cager_push` tool (`path` = this directory). Keep it pushable:
- Python layout: `pyproject.toml` plus `uv.lock` at the root. After any change to dependencies run `uv lock`.
- Entrypoint: `main.py` at the root, or exactly one `[project.scripts]` entry. Not both styles mixed with several scripts.
- Exactly one language layout: no `package.json`, `go.mod` or `requirements.txt` here. A root `Dockerfile` replaces all of this.
- No symbolic links, no paths outside printable ASCII. `.git/` is never sent.
- The process must exit 0 on success. It runs with no environment and no open internet.
- Model calls go through the gateway: read `api_key`, `endpoint`, `model` from `/run/secrets/gateway`, POST `<endpoint>/chat/completions`.
- Never print the key or write secrets into the source.
- Login: call `cager_login` with `draft:push` and `wait_seconds: 0` first, show the human the code and URL, then call it again to poll.
- Push: after login, `cager_push`. Release: `cager_deploy`; a human approves it in the console.
- Run: ask the human to press Run in the console. Logs and evidence are in the console.
