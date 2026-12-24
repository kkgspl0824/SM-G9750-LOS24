"""Keep a changed build quarantined until its exact files and difference report are reviewed."""
import hashlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from layers import HERE, KIT, load

ROM = "lineage-24.0-20261224-UNOFFICIAL-beyond2qlte.zip"
HAL = "VENDOR/bin/hw/android.hardware.power-service.beyond2qlte"
RC = "VENDOR/etc/init/android.hardware.power-service.beyond2qlte.rc"
SF = "SYSTEM/bin/surfaceflinger"
EPOCH = "1798088400"
REQUIRED = {"BOOT/kernel", "IMAGES/boot.img", "IMAGES/vendor.img", "IMAGES/system.img",
            "SYSTEM/build.prop", "VENDOR/build.prop", HAL, RC, SF, "SYSTEM/bin/keystore2"}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(4 << 20), b""):
            h.update(data)
    return h.hexdigest()


def check_comparison(diff, ref):
    assert diff["complete"] and not diff["matches_reference"]
    assert diff["baseline_ROM_sha256"] == ref["latest_ROM_sha256"]
    assert diff["compared_files"] == 10326 and not diff["missing"] and not diff["added"]
    assert REQUIRED <= diff["changed"].keys(), REQUIRED - diff["changed"].keys()


def validate(folder):
    diff = load(folder / "payload-comparison.json")
    ref = load(KIT / "metadata/reproduction-contract.json")
    check_comparison(diff, ref)
    with ZipFile(folder / "target-files.zip") as tf:
        props = dict(row.split("=", 1) for row in tf.read("SYSTEM/build.prop").decode().splitlines()
                     if "=" in row and not row.startswith("#"))
        assert props["ro.build.date.utc"] == EPOCH and props["ro.product.system.device"] == "beyond2qlte"
        assert tf.read("VENDOR/build.prop").splitlines().count(b"persist.vendor.delta_time.enable=true") == 1
        assert b"debug.beyondq.scroll\0" in tf.read(SF)
        hal = tf.read(HAL)
        assert hal[:5] == b"\x7fELF\x02" and int.from_bytes(hal[18:20], "little") == 183
        for key in (b"interaction", b"launch", b"scroll_boost"):
            assert b"debug.beyondq." + key + b"\0" in hal
        assert b"debug.beyondq.prefer_idle" in tf.read(RC)
        assert tf.read("VENDOR/etc/vintf/manifest/android.hardware.power-service.beyond2qlte.xml")
        # Link this comparison to the actual files, including all unanticipated changes.
        baseline = {**ref["runtime_files"], **ref["image_files"]}
        for name, pair in diff["changed"].items():
            assert pair["expected"] == baseline[name]
            with tf.open(name) as stream:
                h = hashlib.sha256()
                for data in iter(lambda: stream.read(4 << 20), b""):
                    h.update(data)
                assert pair["actual"] == h.hexdigest() != pair["expected"], name
    print("Review required:", len(diff["changed"]), "changed payload entries")


def manifest(folder):
    assert not folder.is_symlink() and folder.is_dir()
    files = {}
    for path in sorted(folder.rglob("*")):
        assert not path.is_symlink() and (path.is_file() or path.is_dir()), path
        if path.is_file() and path != folder / "review.json":
            files[str(path.relative_to(folder))] = sha(path)
    return json.dumps(files, indent=2, sort_keys=True) + "\n"


def verify_reports(folder, files):
    for name in ("kernel.sha256", "kernel-banner.txt", "freezer-symbols.txt",
                 "kernel-net-opt-symbols.txt", "signature.log", "vintf.log", "native-files.log"):
        assert name in files, name
    assert files["patch-report.json"] == sha(KIT / "reference/patch-report.json")
    assert files["official-manifest-commit"] == sha(KIT / "recipe/official-manifest-commit")
    assert (folder / "SHA256SUMS").read_text() == "".join(
        f"{files[name]}  {name}\n" for name in (ROM, "target-files.zip", "pinned.xml"))
    diff = load(folder / "payload-comparison.json")
    check_comparison(diff, load(KIT / "metadata/reproduction-contract.json"))
    assert (folder / "phase5-inputs.sha256").read_bytes() == (HERE / "SHA256SUMS").read_bytes()
    assert (folder / "pinned.xml").read_bytes() == (KIT / "manifests/pinned.xml").read_bytes()
    ota = load(folder / "ota-verification.json")
    assert ota["complete"] and ota["no_wipe"] and ota["Recovery_write"] and not ota["vbmeta_write"]
    assert ota["ROM_sha256"] == files[ROM] and ota["ROM_bytes"] == (folder / ROM).stat().st_size
    for part in ("system", "vendor"):
        assert ota["full_block_payloads"][part]["reconstruction"] == "passed"
    for name in ("ims-verification", "speaker-verification", "vendor-finalization"):
        assert load(folder / (name + ".json"))["complete"]
    vendor = load(folder / "vendor-finalization.json")
    assert vendor["fixed_epoch"] == int(EPOCH)
    assert all(vendor[k] for k in ("AVB_verified", "fsck", "file_readback", "metadata_unchanged"))
    assert load(folder / "ims-verification.json")["timestamp"] == int(EPOCH)
    assert load(folder / "speaker-verification.json")["epoch"] == int(EPOCH)


def seal(folder):
    inventory = manifest(folder)
    verify_reports(folder, json.loads(inventory))
    with (folder / "review.json").open("x") as out:
        out.write(inventory)


def inspect(work, approval=None):
    candidate, release = work / "candidate", work / "release"
    folder = candidate if candidate.exists() else release
    assert not folder.is_symlink() and not (candidate.exists() and release.exists())
    index = folder / "review.json"
    assert not index.is_symlink() and index.read_text() == manifest(folder)
    verify_reports(folder, load(index))
    token = sha(index)
    if approval is not None:
        assert token == approval, "Approval does not match these files"
        assert folder == candidate and not os.path.lexists(release)
        candidate.rename(release)
        print("Reviewed release:", release)
    else:
        print(folder, "review.json SHA-256", token)


if __name__ == "__main__":
    action, path, *args = sys.argv[1:]
    assert action in ("validate", "seal", "inspect", "publish")
    assert len(args) == (1 if action == "publish" else 0)
    if action == "validate":
        validate(Path(path))
    elif action == "seal":
        seal(Path(path))
    else:
        inspect(Path(path), *args)
