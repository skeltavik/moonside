#!/usr/bin/env bash
# Install the immutable Aikido Safe Chain release on ephemeral Linux CI runners.
set -euo pipefail

version=1.5.30
case "$(uname -s):$(uname -m)" in
  Linux:x86_64)
    asset=safe-chain-linuxstatic-x64
    digest=ad551abb1d6450150a2687f3e8f72c1d584a7d6f436c911956cba9a2005fdc42
    ;;
  Linux:aarch64)
    asset=safe-chain-linuxstatic-arm64
    digest=42cca675c00b9d0d94e2dc06297d0dfc5785957f2ac5feac29cdfb8967db6676
    ;;
  *)
    printf 'Unsupported Safe Chain runner: %s %s\n' "$(uname -s)" "$(uname -m)" >&2
    exit 1
    ;;
esac
: "${GITHUB_PATH:?This script is for GitHub Actions}"

bin="$HOME/.safe-chain/bin"
mkdir -p "$bin"
download="$(mktemp "$bin/.safe-chain.XXXXXXXX")"
trap 'rm -f -- "$download"' EXIT
curl --fail --silent --show-error --location \
  --proto '=https' --proto-redir '=https' --retry 2 --max-time 120 \
  "https://github.com/AikidoSec/safe-chain/releases/download/$version/$asset" \
  --output "$download"
printf '%s  %s\n' "$digest" "$download" | sha256sum --check --status
chmod 0755 "$download"
mv -f -- "$download" "$bin/safe-chain"
"$bin/safe-chain" setup-ci

# Fail here rather than silently running the underlying package manager unwrapped.
grep -Fx "$HOME/.safe-chain/shims" "$GITHUB_PATH" >/dev/null
for manager in "$@"; do
  test -x "$HOME/.safe-chain/shims/$manager"
done
