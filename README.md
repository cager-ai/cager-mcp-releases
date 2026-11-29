# cager-mcp releases

Signed release binaries of `cager-mcp`, the Cager MCP server, plus its installer and a starter agent.
This repository holds release assets only; it has no source.

## Install (macOS arm64/x86_64, Linux x86_64)

```sh
curl -fsSL https://raw.githubusercontent.com/necto-technologies/cager-mcp-releases/main/install.sh | sh
```

`install.sh` downloads `cager-mcp-<target>` and `SHA256SUMS` from the latest release, checks the checksum and installs
to `~/.local/bin`. Pin a version with `CAGER_MCP_VERSION=v0.4.2`.
`cager-mcp --version` prints the installed version.

## Verify the signature

`SHA256SUMS` is signed keylessly with cosign by the release workflow of necto-technologies/necto-mcp. Set `TAG` to the
release you downloaded (for example `v0.4.2`):

```sh
cosign verify-blob --bundle SHA256SUMS.bundle \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/necto-technologies/necto-mcp/.github/workflows/release.yml@refs/tags/$TAG \
  SHA256SUMS
shasum -a 256 -c SHA256SUMS --ignore-missing
```

## Use with Claude Code (Cager dev)

```sh
claude mcp add --scope user cager -- cager-mcp --host push.dev.cager.ai
```

Start from the starter agent:

```sh
mkdir my-agent && cd my-agent
curl -fsSL https://codeload.github.com/necto-technologies/cager-mcp-releases/tar.gz/main | tar -xz --strip-components=3 cager-mcp-releases-main/templates/python-agent
```

Its `CLAUDE.md` tells Claude Code how to keep it pushable. Then, in Claude Code:

1. Ask it to push the directory. The first push needs a sign-in: it shows a code and a link to
   `https://dev.cager.ai/device`; approve there, then tell it you approved. The draft is named after `[project].name`
   in `pyproject.toml`.
2. In the console (https://dev.cager.ai, **Agent library**), press **Deploy** on the version, then **Approve**.
3. Ask it to start a run of your agent in dev and read it until it finishes (running is its own sign-in, approved the
   same way). Logs and signed evidence are in the console.

Free to install and use with Cager; redistribution and modification are not permitted.
