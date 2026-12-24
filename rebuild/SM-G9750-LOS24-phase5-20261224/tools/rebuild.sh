#!/usr/bin/env bash
# Independent SM-G9750 phase 5 entry. No implicit build.
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE PYTHONPATH GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_LFS_SKIP_SMUDGE
export PYTHONDONTWRITEBYTECODE=1
addon=$(cd "$(dirname "$0")/.." && pwd -P)
root=$(dirname "$(dirname "$addon")")
kit=$root/rebuild/SM-G9750-LOS24-VoLTE-speaker-20261223
export addon kit
cd "$root"
case ${1:-} in
    check|offline) [[ $# == 1 ]];;
    sync|restore|ims|speaker|package|all) [[ $# == 2 ]];;
    publish) [[ $# == 3 && $3 =~ ^[0-9a-f]{64}$ ]];;
    *) echo "Usage: bash tools/rebuild.sh check|offline|{sync|restore|ims|speaker|package|all} WORK|publish WORK REVIEWED_SHA256" >&2; exit 2;;
esac
sha256sum -c --quiet "$addon/SHA256SUMS"
(cd "$kit"; sha256sum -c --quiet SHA256SUMS; python3 tools/audit.py)
python3 "$addon/tools/layers.py" check
(cd "$addon/offline-inputs"; sha256sum -c --quiet "$addon/tests/inputs.sha256")
case $1 in
    check) exit 0;;
    offline) exec python3 "$addon/tests/offline.py";;
esac
p=$(realpath -m -- "$2")
export p
[[ $2 = /* && $p =~ ^/[a-zA-Z0-9_./-]+$ && $root =~ ^/[a-zA-Z0-9_./-]+$ &&
    "$p/" != "$root/"* && "$root/" != "$p/"* && $EUID != 0 && $(uname -sm) == 'Linux x86_64' ]]
if [[ $1 == publish ]]; then
    test -f "$p/.kit" || { echo "Missing workspace identity" >&2; exit 2; }
else
    [[ ${SYNC_JOBS:-6} =~ ^[1-9][0-9]*$ && ${BUILD_JOBS:-16} =~ ^[1-9][0-9]*$ ]]
    for cmd in git python3 gpg curl make bc bison flex rsync unzip zip openssl flock; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 2; }; done
    git lfs version
    ulimit -Sn 65536
    mkdir -p "$p"
fi
[[ -O "$p" && -w "$p" ]]
exec 9<"$p"
flock -n 9 || { echo 'Workspace in use' >&2; exit 2; }
id=$(sha256sum "$addon/SHA256SUMS" | cut -d' ' -f1)
identity=$(printf '%s\n' "$id" "$addon" "$p")
export stage="$p/stage" source_dir="$p/source" release="$p/candidate"
for path in "$stage" "$source_dir" "$release" "$p/release" "$p/log" "$p/tmp" "$p/ccache" "$p/.kit"; do [[ ! -L "$path" ]]; done
if [[ ! -f "$p/.kit" ]]; then
    [[ $1 != publish && -z "$(ls -A "$p")" ]] || { echo 'Use an empty new workspace' >&2; exit 2; }
    chmod 700 "$p"
    mkdir "$stage" "$source_dir" "$p/log"
    cp -a "$kit/recipe/." "$stage/"
    cp "$kit/manifests/pinned.xml" "$stage/pinned.xml"
    printf '%s\n' "$identity" > "$p/.kit"
fi
[[ $(cat "$p/.kit") == "$identity" ]] || { echo "Wrong workspace or changed inputs" >&2; exit 2; }
if [[ $1 == publish ]]; then
    grep -qx 'exit=0' "$p/log/package.status"
    python3 "$addon/tools/candidate.py" publish "$p" "$3"
    exit 0
fi
for step in sync restore ims speaker package; do
    status="$p/log/$step.status"
    if [[ -f "$status" ]] && grep -qx 'exit=0' "$status"; then
        echo "$step already completed"
    else
        echo "$(date -u +%FT%TZ) $step -> $p/log/$step.log"
        rc=0
        bash "$addon/tools/step.sh" "$step" >>"$p/log/$step.log" 2>&1 || rc=$?
        printf 'exit=%s\nfinished_utc=%s\n' "$rc" "$(date -u +%FT%TZ)" > "$status.tmp"
        mv -T "$status.tmp" "$status"
        if ((rc)); then tail -30 "$p/log/$step.log" >&2; exit "$rc"; fi
    fi
    if [[ $step == "$1" ]]; then break; fi
done
case $1 in
    sync)
        cmp "$source_dir/.repo/manifest.xml" "$kit/manifests/pinned.xml"
        (cd "$source_dir"; python3 "$stage/pins.py"; sha256sum -c "$stage/ota-cert.sha256")
        ;;
    restore|ims|speaker)
        cmp "$stage/patch-report.json" "$kit/reference/patch-report.json"
        state=ims
        if [[ -e "$stage/speaker-ready" ]]; then state=speaker; fi
        python3 "$addon/tools/layers.py" "$state"
        if [[ $1 != restore ]]; then
            [[ $1 != speaker || $state == speaker ]]
            test -s "$source_dir/out/target/product/beyond2qlte/obj/PACKAGING/target_files_intermediates/lineage_beyond2qlte-target_files.zip"
            (cd "$source_dir"; sha256sum -c "$stage/kernel.sha256")
        fi
        ;;
    all|package) python3 "$addon/tools/candidate.py" inspect "$p";;
esac
