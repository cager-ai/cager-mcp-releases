# cager-mcp releases

Signed release binaries of `cager-mcp`, the Cager MCP server, plus its installer and a starter agent.
This repository holds release assets only; it has no source.

## Install (macOS arm64/x86_64, Linux x86_64)

```sh
curl -fsSL https://raw.githubusercontent.com/necto-technologies/cager-mcp-releases/main/install.sh | sh
```

`install.sh` downloads `cager-mcp-<target>` and `SHA256SUMS` from the latest release, checks the checksum and installs
to `~/.local/bin`. Pin a version with `CAGER_MCP_VERSION=v0.3.0`.

## Verify the signature

`SHA256SUMS` is signed keylessly with cosign by the release workflow of necto-technologies/necto-mcp:

```sh
cosign verify-blob --bundle SHA256SUMS.bundle \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/necto-technologies/necto-mcp/.github/workflows/release.yml@refs/tags/v0.3.0 \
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

Its `CLAUDE.md` tells Claude Code how to keep it pushable. Then ask Claude Code to sign in to Cager and push it;
approve the release in the Cager console and run it there.

Free to install and use with Cager; redistribution and modification are not permitted.
