#!/bin/sh
# Install cager-mcp from a GitHub release into ~/.local/bin.
#
#   curl -fsSL https://raw.githubusercontent.com/necto-technologies/cager-mcp-releases/main/install.sh | sh
#
# Detects the platform, downloads cager-mcp-<target> and SHA256SUMS from the release, checks the binary against
# SHA256SUMS and installs it. SHA256SUMS itself is signed keylessly (SHA256SUMS.bundle); the cosign command that
# checks it is in README.md.
#
# Settings (environment):
#   CAGER_MCP_VERSION   a tag such as v0.3.0 (default: the latest release)
#   CAGER_MCP_BIN_DIR   where to install (default: ~/.local/bin)
#   CAGER_MCP_BASE_URL  where the release assets are (default: the GitHub release of CAGER_MCP_VERSION)
set -eu

repo="necto-technologies/cager-mcp-releases"
bin_dir="${CAGER_MCP_BIN_DIR:-$HOME/.local/bin}"

fail() { echo "install: $*" >&2; exit 1; }

case "$(uname -s)/$(uname -m)" in
  Darwin/arm64)   target="aarch64-apple-darwin" ;;
  Darwin/x86_64)  target="x86_64-apple-darwin" ;;
  Linux/x86_64)   target="x86_64-unknown-linux-gnu" ;;
  *) fail "no cager-mcp build for $(uname -s) $(uname -m); build it from source (README)" ;;
esac

if [ -n "${CAGER_MCP_BASE_URL:-}" ]; then
  base="${CAGER_MCP_BASE_URL%/}"
elif [ -n "${CAGER_MCP_VERSION:-}" ]; then
  base="https://github.com/$repo/releases/download/$CAGER_MCP_VERSION"
else
  base="https://github.com/$repo/releases/latest/download"
fi

if command -v sha256sum >/dev/null 2>&1; then sha() { sha256sum "$1" | cut -d' ' -f1; }
elif command -v shasum >/dev/null 2>&1; then sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
else fail "need sha256sum or shasum"; fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT INT TERM

asset="cager-mcp-$target"
curl -fsSL --proto '=https,file' -o "$tmp/$asset" "$base/$asset" || fail "could not download $base/$asset"
curl -fsSL --proto '=https,file' -o "$tmp/SHA256SUMS" "$base/SHA256SUMS" || fail "could not download $base/SHA256SUMS"

want="$(awk -v f="$asset" '$2 == f || $2 == "*" f { print $1 }' "$tmp/SHA256SUMS")"
[ -n "$want" ] || fail "SHA256SUMS has no line for $asset"
got="$(sha "$tmp/$asset")"
[ "$want" = "$got" ] || fail "checksum mismatch for $asset: expected $want, got $got"

mkdir -p "$bin_dir"
chmod 0755 "$tmp/$asset"
if [ "$(uname -s)" = Darwin ]; then xattr -d com.apple.quarantine "$tmp/$asset" 2>/dev/null || true; fi
mv -f "$tmp/$asset" "$bin_dir/cager-mcp"
echo "installed $bin_dir/cager-mcp ($target, sha256 $got)"

case ":$PATH:" in
  *":$bin_dir:"*) ;;
  *) echo "add $bin_dir to your PATH, for example: echo 'export PATH=\"$bin_dir:\$PATH\"' >> ~/.zshrc" ;;
esac
