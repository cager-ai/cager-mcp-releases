# cager-mcp releases

Signed release binaries of `cager-mcp`, the Cager MCP server, plus its installer and a starter agent.
This repository holds release assets only; it has no source.

## Install (macOS arm64/x86_64, Linux x86_64)

```sh
curl -fsSL https://raw.githubusercontent.com/cager-ai/cager-mcp-releases/main/install.sh | sh
```

`install.sh` downloads `cager-mcp-<target>` and `SHA256SUMS` from the latest release, checks the checksum and installs
to `~/.local/bin`. Pin a version with `CAGER_MCP_VERSION=v0.6.1`.
`cager-mcp --version` prints the installed version.

## Verify the signature

`SHA256SUMS` is signed keylessly with cosign by the release workflow of cager-ai/cager-mcp. Releases up to and
including v0.6.1 were signed before the repository was renamed, by cager-ai/necto-mcp. Set `TAG` to the release
you downloaded and `REPO` to the repository that signed it:

```sh
TAG=v0.6.1 REPO=necto-mcp   # releases after v0.6.1: REPO=cager-mcp
cosign verify-blob --bundle SHA256SUMS.bundle \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/cager-ai/$REPO/.github/workflows/release.yml@refs/tags/$TAG \
  SHA256SUMS
shasum -a 256 -c SHA256SUMS --ignore-missing
```

## Use with Claude Code (Cager dev)

```sh
claude mcp add --scope user cager -- cager-mcp --host push.dev.cager.ai
```

Then, in Claude Code (an account: https://dev.cager.ai, **Log in**, then **Create account** on the `id.dev.cager.ai`
sign-in page):

1. Ask: *"Create a Cager agent called my-agent and push it."* `cager_new` writes the starter agent (embedded in
   `cager-mcp`, also in `templates/python-agent` here) into a new directory with that name in `pyproject.toml` and
   `uv.lock`; its `AGENTS.md` (Claude Code reads it through `CLAUDE.md`) tells the agent how to keep it pushable. The first push needs a sign-in: it shows a
   code and a link to `https://dev.cager.ai/device`; approve there, then tell it you approved.
2. In the console (https://dev.cager.ai, **Agent library**), press **Deploy** on the version, then **Approve**.
3. Ask it to start a run of your agent in dev and read it until it finishes (running is its own sign-in, approved the
   same way). Logs and signed evidence are in the console.

Free to install and use with Cager; redistribution and modification are not permitted.
