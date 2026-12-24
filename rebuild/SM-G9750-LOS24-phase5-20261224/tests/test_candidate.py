"""Synthetic files only. No Android build or OTA generation."""
import contextlib
import io
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import candidate as c


class CandidateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.folder = self.work / "candidate"
        self.folder.mkdir()
        (self.folder / "phase5-inputs.sha256").write_bytes((c.HERE / "SHA256SUMS").read_bytes())

    def test_release(self):
        folder = self.folder
        self.payload()
        for name in ("kernel.sha256", "kernel-banner.txt", "freezer-symbols.txt",
                     "kernel-net-opt-symbols.txt", "signature.log", "vintf.log", "native-files.log"):
            (folder / name).touch()
        for name in ("reference/patch-report.json", "recipe/official-manifest-commit", "manifests/pinned.xml"):
            (folder / Path(name).name).write_bytes((c.KIT / name).read_bytes())
        (folder / c.ROM).write_bytes(b"fake")
        (folder / "SHA256SUMS").write_text("".join(
            f"{c.sha(folder / name)}  {name}\n" for name in (c.ROM, "target-files.zip", "pinned.xml")))
        def report(name, **values):
            (folder / (name + ".json")).write_text(json.dumps(dict(complete=True, **values)))
        report("ims-verification", timestamp=int(c.EPOCH))
        report("speaker-verification", epoch=int(c.EPOCH))
        report("vendor-finalization", fixed_epoch=int(c.EPOCH), AVB_verified=True, fsck=True,
               file_readback=True, metadata_unchanged=True)
        for wipe in (True, False):
            report("ota-verification", no_wipe=not wipe, Recovery_write=True, vbmeta_write=False,
                   ROM_sha256=c.sha(folder / c.ROM), ROM_bytes=4,
                   full_block_payloads={p: dict(reconstruction="passed") for p in ("system", "vendor")})
            if wipe:
                with self.assertRaises(AssertionError):
                    c.seal(folder)
        c.seal(folder)
        token = c.sha(folder / "review.json")
        with self.assertRaises(AssertionError):
            c.inspect(self.work, "0" * 64)
        marker = folder / "unknown"
        marker.write_bytes(b"unreviewed")
        with self.assertRaises(AssertionError):
            c.inspect(self.work, token)
        marker.unlink()
        (folder / c.ROM).write_bytes(b"edit")
        with self.assertRaises(AssertionError):
            c.inspect(self.work, token)
        (folder / c.ROM).write_bytes(b"fake")
        with contextlib.redirect_stdout(io.StringIO()):
            c.inspect(self.work, token)
        self.assertTrue((self.work / "release").is_dir())
        with self.assertRaises(AssertionError):
            c.inspect(self.work, token)

    def test_incomplete(self):
        index = self.folder / "review.json"
        index.write_text(c.manifest(self.folder))
        with self.assertRaises(AssertionError):
            c.inspect(self.work, c.sha(index))

    def payload(self):
        ref = c.load(c.KIT / "metadata/reproduction-contract.json")
        before = {**ref["runtime_files"], **ref["image_files"]}
        entries = dict.fromkeys(c.REQUIRED, b"changed")
        entries.update({
            "SYSTEM/build.prop": b"ro.product.system.device=beyond2qlte\nro.build.date.utc=1798088400\n",
            "VENDOR/build.prop": b"persist.vendor.delta_time.enable=true\n",
            c.SF: b"debug.beyondq.scroll\0",
            c.HAL: b"\x7fELF\x02" + bytes(13) + b"\xb7\0debug.beyondq.interaction\0debug.beyondq.launch\0debug.beyondq.scroll_boost\0",
            c.RC: b"debug.beyondq.prefer_idle",
        })
        with ZipFile(self.folder / "target-files.zip", "w") as z:
            for name, data in entries.items():
                z.writestr(name, data)
            z.writestr("VENDOR/etc/vintf/manifest/android.hardware.power-service.beyond2qlte.xml", b"test")
        diff = dict(complete=True, matches_reference=False, compared_files=10326,
                    baseline_ROM_sha256=ref["latest_ROM_sha256"], missing=[], added=[],
                    changed={k: dict(expected=before[k], actual=hashlib.sha256(v).hexdigest())
                             for k, v in entries.items()})
        path = self.folder / "payload-comparison.json"
        path.write_text(json.dumps(diff))
        return path, diff

    def test_content(self):
        path, diff = self.payload()
        c.validate(self.folder)
        for key, value in (("missing", ["SYSTEM/bin/foo"]), ("matches_reference", True),
                           ("changed", {}), ("added", ["unreviewed"])):
            path.write_text(json.dumps({**diff, key: value}))
            with self.assertRaises(AssertionError):
                c.validate(self.folder)
        diff["changed"][c.HAL]["actual"] = "0" * 64
        path.write_text(json.dumps(diff))
        with self.assertRaises(AssertionError):
            c.validate(self.folder)


if __name__ == "__main__":
    unittest.main()
