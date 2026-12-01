#!/bin/sh
# Copies the conformance cases and examples from a checkout of the vpf repository.
# Usage: scripts/sync-conformance.sh path/to/vpf
set -eu
source="${1:?give the path to a checkout of the vpf repository}"
root="$(cd "$(dirname "$0")/.." && pwd)"
rm -rf "$root/conformance" "$root/examples"
cp -R "$source/conformance" "$root/conformance"
cp -R "$source/examples" "$root/examples"
commit="$(git -C "$source" rev-parse HEAD)"
printf 'These files are copied from https://github.com/verifiableplanformat/vpf at commit %s.\nRun scripts/sync-conformance.sh to copy them again.\n' "$commit" > "$root/conformance/SOURCE.md"
