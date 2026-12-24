#!/usr/bin/env bash
# Sourced by step.sh using the pinned build environment.
: "${stage:?use rebuild.sh}" "${release:?}" "${source_dir:?}" "${native_target:?}" "${product:?}" "${kit:?}" "${addon:?}"
sha256sum -c "$stage/kernel.sha256"
mkdir -p "$(dirname "$release")"
work=$(mktemp -d "$stage/release.XXXXXX")
printf '%s\n' "$work" > "$stage/pending-release.path"
target=$work/target-files.zip
rom=$work/lineage-24.0-20261224-UNOFFICIAL-beyond2qlte.zip
phase finalizing_vendor_and_vbmeta
python3 "$stage/finalize-target-files.py" "$source_dir" "$native_target" "$target" "$work/vendor-finalization.json" > "$work/vendor-finalization.log" 2>&1
python3 - "$work/vendor-finalization.json" <<'EOF'
import json,sys
r=json.load(open(sys.argv[1]))
assert all(r[k] for k in ('complete','AVB_verified','fsck','file_readback','metadata_unchanged'))
assert r['fixed_epoch']==1798088400
EOF
unzip -p "$target" IMAGES/boot.img > "$work/boot-check.img"
unpack_bootimg --boot_img "$work/boot-check.img" --out "$work/boot-check" > "$work/boot-header.txt"
cmp "$product/kernel" "$work/boot-check/kernel"
rm -- "$work/boot-check.img"
rm -r -- "$work/boot-check"
phase verifying_ims
python3 "$stage/prepare.py" "$source_dir" verify
python3 "$stage/check-ims.py" "$work" "$source_dir" "$BUILD_DATETIME"
python3 "$stage/check-speaker.py" "$work" "$source_dir"
phase comparing_reference_payload
# The frozen comparator exits 2 on any difference. Only a review candidate may differ.
comparison=0
python3 "$kit/tools/verify-target-files.py" "$target" "$work/payload-comparison.json" || comparison=$?
[[ $comparison == 2 ]] || { echo "Expected a new, fully compared payload, got $comparison"; exit 1; }
python3 "$addon/tools/candidate.py" validate "$work"
phase verifying_target_files
key=$source_dir/external/avb/test/data/testkey_rsa4096.pem
validate_target_files --verity_key "$key" --avb_recovery_key_path "$key" "$target" > "$work/native-files.log" 2>&1
check_target_files_vintf -v "$target" > "$work/vintf.log" 2>&1
phase generating_full_ota
ota_from_target_files -k build/make/target/product/security/testkey "$target" "$rom" > "$work/ota-build.log" 2>&1
check_ota_package_signature build/make/target/product/security/testkey.x509.pem "$rom" > "$work/signature.log" 2>&1
phase verifying_full_ota
python3 "$kit/tools/verify-ota.py" "$source_dir" "$target" "$rom" "$work/ota-verification.json" > "$work/ota-verification.log" 2>&1
cp "$stage"/{kernel-banner.txt,kernel-net-opt-symbols.txt,freezer-symbols.txt,kernel.sha256,pinned.xml,official-manifest-commit,patch-report.json} "$work/"
(cd "$work" && sha256sum "${rom##*/}" "${target##*/}" pinned.xml > SHA256SUMS && sha256sum -c SHA256SUMS)
cp "$addon/SHA256SUMS" "$work/phase5-inputs.sha256"
python3 "$addon/tools/candidate.py" seal "$work"
mv -T --no-clobber "$work" "$release"
test -s "$release/SHA256SUMS" && test ! -e "$work"
printf '%s\n' "$release" > "$stage/candidate.path"
phase candidate_verified_pending_review
