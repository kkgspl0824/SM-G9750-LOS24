#!/usr/bin/env bash
# Materialize a separate build kit without modifying either frozen kit.
set -euo pipefail
umask 077
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
here=$(cd "$(dirname "$0")" && pwd -P)
cd "$here/../.."
base=rebuild/SM-G9750-LOS24-phase5-20261224
dest=rebuild/SM-G9750-LOS24-mifare-20261225
[[ $# == 1 ]] || { echo "Usage: bash prepare-build.sh PATH_TO_PINNED_NFC_PROJECT" >&2; exit 2; }
[[ ! -e $dest && ! -L $dest ]] || { echo "Already exists: $dest" >&2; exit 1; }
(cd "$here"; sha256sum --quiet -c SHA256SUMS)
echo "daf1471e4e41e9096bf3161ea79ef98b14cfa7c169d7f64d8abb524d6c96fa16  $base/SHA256SUMS" | sha256sum -c -
sha256sum --quiet -c "$base/SHA256SUMS"
(cd "$base/offline-inputs"; sha256sum --quiet -c ../tests/inputs.sha256)
tmp=$(mktemp -d rebuild/.mifare.XXXXXXXX)
cp -r "$base"/{tools,tests,offline-inputs} "$tmp/"
(cd "$tmp"; GIT_CEILING_DIRECTORIES="$(dirname "$PWD")" git apply --whitespace=error "$here/build-tools.patch")
for f in libnfc-nci/src/nfc/{nfc/nfc_main,nci/nci_hmsgs}.cc; do
    install -D -m 600 "$1/$f" "$tmp/offline-inputs/packages/modules/Nfc/$f"
done
(cd "$tmp/offline-inputs"; sha256sum --quiet -c ../tests/inputs.sha256)
{
    grep -Fv "  $base/" "$base/SHA256SUMS"
    sha256sum patches/los24-mifare-20261225/SHA256SUMS
    for f in "$tmp"/tools/* "$tmp"/tests/*; do
        [[ -f "$f" && ! -L "$f" ]] || exit 1
        printf '%s  %s/%s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$dest" "${f#"$tmp"/}"
    done
} > "$tmp/SHA256SUMS"
mv -T --no-clobber "$tmp" "$dest"
test ! -e "$tmp"
sha256sum --quiet -c "$dest/SHA256SUMS"
echo "Prepared $dest/tools/rebuild.sh"
