#!/usr/bin/env bash
# Prepared, not executed in the offline study environment. Upstream unit tests only.
set -euo pipefail
pin=3a69df8f01179fce970693f072b710a8ab8dc6c2
out="${1:-spqr-upstream-evidence}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
checkout="$(mktemp -d)"; trap 'rm -rf "$checkout"' EXIT
command -v cargo; command -v git
{
 git clone https://github.com/signalapp/SparsePostQuantumRatchet.git "$checkout"
 git -C "$checkout" checkout --detach "$pin"
 test "$(git -C "$checkout" rev-parse HEAD)" = "$pin"
 cd "$checkout"; git rev-parse HEAD; rustc --version; cargo --version
 cargo test --locked
} 2>&1 | tee "$out/upstream_test.log"
printf '%s\n' "$pin" > "$out/tested_commit.txt"
