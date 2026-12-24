#!/usr/bin/env bash
set -euo pipefail
: "${addon:?use rebuild.sh}" "${kit:?use rebuild.sh}" "${stage:?}" "${source_dir:?}" "${p:?}" "${release:?}"
unset PYTHONOPTIMIZE
umask 077
cd "$source_dir"
product=out/target/product/beyond2qlte
native_target=$source_dir/$product/obj/PACKAGING/target_files_intermediates/lineage_beyond2qlte-target_files.zip
export SMG9750_VENDOR_ADDITIONS="$stage/vendor-additions.txt"
export SMG9750_BASELINE_KIT="$kit" SMG9750_VENDOR_FILES="$stage/vendor-files.txt"
phase() { date -u "+%FT%TZ $1" | tee -a "$p/log/phases"; }
if [[ $1 == sync || $1 == restore ]]; then
    bash "$kit/tools/step.sh" "$1"
    if [[ $1 == restore ]]; then
        phase applying_phase1_to_5
        python3 "$addon/tools/layers.py" apply
    fi
    exit 0
fi
phase "$1"
manifest=$(cat "$stage/official-manifest-commit")
test "$(git -C .repo/manifests rev-parse HEAD)" = "$manifest"
cmp .repo/manifest.xml "$kit/manifests/pinned.xml"
cmp "$stage/pinned.xml" "$kit/manifests/pinned.xml"
python3 "$stage/pins.py"
sha256sum -c "$stage/ota-cert.sha256"
cmp "$stage/patch-report.json" "$kit/reference/patch-report.json"
python3 "$stage/prepare.py" "$source_dir" verify
if [[ -e "$stage/speaker-ready" ]]; then
    python3 "$addon/tools/layers.py" speaker
else
    python3 "$addon/tools/layers.py" ims
fi
cpp=frameworks/av/services/audiopolicy/managerdefault/AudioPolicyManager.cpp
lib=$product/system/lib64/libaudiopolicymanagerdefault.so
if [[ $1 == speaker ]]; then
    if [[ ! -e "$stage/speaker-ready" ]]; then
        test -s "$native_target"
        sha256sum -c "$stage/before.sha256"
        test -z "$(git -C frameworks/av status --porcelain)"
        cp "$lib" "$stage/libaudiopolicymanagerdefault.so.before"
        git -C frameworks/av apply --check --whitespace=error "$stage/frameworks-av.patch"
        git -C frameworks/av apply --whitespace=error "$stage/frameworks-av.patch"
        git -C frameworks/av diff --check
        touch "$stage/speaker-ready"
    fi
fi
if [[ $1 == ims ]]; then
    test ! -e "$stage/speaker-ready"
    cmp "$cpp" "$kit/reference/AudioPolicyManager.cpp.before"
    export BUILD_DATETIME=1798084800 BUILD_NUMBER=eng.user.los24.20261224.ims
elif [[ $1 == speaker || $1 == package ]]; then
    test -e "$stage/speaker-ready"
    printf 'fbf9b3681c1f55defd2416455f85842f89a8ae3ddbe2f3ea428049d1ddfc4c14  %s\n' "$cpp" | sha256sum -c -
    python3 "$addon/tools/layers.py" speaker
    export BUILD_DATETIME=1798088400 BUILD_NUMBER=eng.user.los24.20261224.phase5
else
    exit 2
fi
printf '%s\n' "$BUILD_DATETIME" > "$stage/build-datetime"
# shellcheck source=/dev/null
source "$kit/tools/build-environment.sh"
if [[ $1 == package ]]; then
    test ! -e "$release" && test ! -e "$p/release" || exit 2
    umask 077
    # shellcheck source=/dev/null
    source "$addon/tools/package.sh"
else
    # shellcheck source=/dev/null
    source "$kit/tools/compile.sh"
    if [[ $1 == ims ]]; then
        sha256sum -c "$stage/before.sha256"
        cp "$stage/kernel.sha256" "$stage/ims-kernel.sha256"
    else
        printf 'ee92d47d487031cf1340e0f88a26472ac06341ee1fe792ea89a5515a47f01ec6  %s\n' "$lib" | sha256sum -c -
    fi
fi
