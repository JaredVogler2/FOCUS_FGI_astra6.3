"""Exercise the release transfer safeguards without a Connect server or full replay."""

from hashlib import md5, sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import check_connect_stage as probe
import fleet_benchmark
import package_connect as transfer


class Inventory(unittest.TestCase):
    def test_application_inventory(self):
        selected = transfer.allowlist()
        self.assertTrue(set(fleet_benchmark.COMPONENTS) <= set(transfer.MODULES))
        self.assertIn("forward_benchmark.py", selected)
        self.assertIn("connect_review.py", selected)
        for folder in ("web", "web/guide", "web/api-docs"):
            root = transfer.HERE / folder
            self.assertEqual(
                {
                    str(p.relative_to(transfer.HERE))
                    for p in root.iterdir()
                    if p.is_file() and not p.name.startswith(".")
                },
                {name for name in selected if Path(name).parent == Path(folder)},
            )
        self.assertEqual(len([f for f in selected if "fleet-artifacts/" in f]), 14)
        self.assertEqual(len([f for f in selected if f.endswith(".jsonl.gz")]), 7)
        self.assertIn("fleet_views.py", selected)
        self.assertIn("evidence/shift-views/inventory.json", selected)
        self.assertEqual(
            {f for f in selected if f.endswith(".json.gz")},
            {
                f"evidence/shift-views/{timeline}-{scene}.json.gz"
                for scene in transfer.SCENES
                for timeline in ("economics", "outlook")
            }
            | {f"evidence/decisions/{scene}.json.gz" for scene in transfer.SCENES},
        )
        self.assertFalse(
            any(
                name.startswith((".git", "results/", "/", "migration/"))
                or ".." in Path(name).parts
                for name in selected
            )
        )

    def test_incomplete_tree(self):
        with patch.object(transfer, "git", return_value=b"connect_review.py\0"):
            with self.assertRaisesRegex(ValueError, "Release incomplete"):
                transfer.committed("a" * 40, transfer.allowlist())

    def test_archive_inventory(self):
        payload = BytesIO()
        with ZipFile(payload, "w") as zipfile:
            zipfile.writestr("../index.html", "wrong directory")
            zipfile.writestr("index.html", "correct")
        with self.assertRaisesRegex(ValueError, "inventory"):
            transfer.unpack(payload.getvalue(), {"index.html"})
        with self.assertRaisesRegex(ValueError, "inventory"):
            transfer.unpack(payload.getvalue(), {"style.css", "index.html"})

    def test_bundle_separation(self):
        source = {"connect_review.py": b"example"}
        for key in transfer.STATIC.values():
            source["web/" + key] = (transfer.HERE / "web" / key).read_bytes()
        with patch.object(transfer, "committed", return_value=source):
            files = transfer.contents("b" * 40)
        info = json.loads(files.pop("review-inventory.json"))
        self.assertEqual(info["commit"], "b" * 40)
        self.assertEqual(files["fgi-review/review-commit.txt"], b"b" * 40 + b"\n")
        self.assertEqual(
            info["sha256"], {n: sha256(d).hexdigest() for n, d in files.items()}
        )
        self.assertTrue(info["synthetic"])
        self.assertEqual(
            files[transfer.APP + "/requirements.txt"], transfer.REQUIREMENTS
        )
        self.assertIn("fgi-api-docs/index.html", files)
        self.assertIn("fgi-guide/catalog.json", files)
        self.assertNotIn("fgi-api-docs/catalog.json", files)
        self.assertNotIn("fgi-api-docs/kiro-kit.zip", files)
        self.assertFalse(
            any(
                name.endswith(".py") and not name.startswith(transfer.APP + "/")
                for name in files
            )
        )


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stage = Path(tmp.name) / "review"
        self.service = self.stage / transfer.APP
        self.manifest = self.service / "manifest.json"
        self.files = {
            transfer.APP + "/connect_review.py": b"test",
            transfer.APP + "/requirements.txt": transfer.REQUIREMENTS,
            "fgi-guide/index.html": b"guide",
        }
        transfer.stage(self.stage, self.files)

    def cli(self):
        return dict(
            version=1,
            locale="C.UTF-8",
            metadata=dict(appmode="python-api", entrypoint="connect_review:app"),
            python=dict(
                version="3.12.14",
                package_manager=dict(
                    name="pip", version="26.2.2", package_file="requirements.txt"
                ),
            ),
            environment={"python": {"requires": "~=3.12.0"}},
            files={
                name.split("/", 1)[1]: {
                    "checksum": md5(data, usedforsecurity=False).hexdigest()
                }
                for name, data in self.files.items()
                if name.startswith(transfer.APP + "/")
            },
        )

    def verify(self):
        transfer.inspect(self.stage, self.files)

    def test_exact_inventory_before_and_after_manifest(self):
        self.verify()
        with self.assertRaisesRegex(ValueError, "new staging"):
            transfer.stage(self.stage, self.files)
        self.manifest.write_text(json.dumps(self.cli()))
        self.verify()

    def test_extra_files_and_directories(self):
        extra = self.service / "journal.sqlite"
        extra.write_bytes(b"example")
        with self.assertRaisesRegex(ValueError, "unexpected files"):
            self.verify()
        extra.unlink()
        (self.service / "__pycache__").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected directory"):
            self.verify()

    def test_changed_or_missing(self):
        page = self.stage / "fgi-guide/index.html"
        page.write_text("edited")
        with self.assertRaisesRegex(ValueError, "differs"):
            self.verify()
        page.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.verify()

    def test_linked_content(self):
        linked = self.service / "alias"
        linked.symlink_to(self.service / "requirements.txt")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.verify()

    def test_manifest_tampering(self):
        for group, key, value in (
            ("metadata", "entrypoint", "alternate:app"),
            ("metadata", "appmode", "static"),
            ("python", "version", "3.13.1"),
            ("files", "connect_review.py", {"checksum": "wrong"}),
            ("files", "unexpected.txt", {"checksum": ""}),
            ("environment", "other", {}),
        ):
            with self.subTest(group=group, key=key):
                m = self.cli()
                m[group][key] = value
                self.manifest.write_text(json.dumps(m))
                with self.assertRaises(ValueError):
                    self.verify()
        m = self.cli()
        del m["files"]["requirements.txt"]
        self.manifest.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.verify()
        self.manifest.write_text('{"files":{},"files":{}}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.verify()

    def test_profile_uses_only_staged_data_and_rechecks_files(self):
        files = dict(self.files, **{"review-inventory.json": b"{}"})
        (self.stage / "review-inventory.json").write_bytes(b"{}")
        with patch.object(transfer.subprocess, "run") as run:
            run.return_value.stdout = b'{"threads": 4}'
            doc = transfer.profile(self.stage, files, "d" * 40)
            self.assertEqual(doc["threads"], 4)
            self.assertEqual(doc["app_commit"], "d" * 40)
            self.assertEqual(doc["inventory"], sha256(b"{}").hexdigest())
            self.assertEqual(run.call_args.args[0][1:4], ["-I", "-S", "-B"])
            self.assertEqual(run.call_args.args[0][-1], "--profile")
            self.assertEqual(run.call_args.kwargs["cwd"], self.service)

            def altered(*a, **kw):
                (self.service / "extra.txt").write_bytes(b"changed")
                return run.return_value

            run.side_effect = altered
            with self.assertRaisesRegex(ValueError, "unexpected files"):
                transfer.profile(self.stage, files, "d" * 40)
            run.reset_mock()
            with self.assertRaisesRegex(ValueError, "unexpected files"):
                transfer.profile(self.stage, files, "d" * 40)
            run.assert_not_called()

    def test_smoke_only_uses_isolated_runtime(self):
        with patch.object(transfer.subprocess, "run") as run:
            transfer.smoke(self.stage)
        self.assertEqual(run.call_args.args[0][1:4], ["-I", "-S", "-B"])
        self.assertEqual(run.call_args.kwargs, {"cwd": self.service, "check": True})


class ReadProfile(unittest.TestCase):
    def test_concurrent_gets_preserve_every_response(self):
        paths = ["one", "two", "three", "four"]
        baseline = probe.measure(str.encode, paths)
        burst = probe.measure(str.encode, paths, overlap=True)
        probe.same_responses(baseline, burst)
        self.assertEqual(burst["reads"]["three"]["bytes"], 5)
        self.assertGreaterEqual(burst["wall_s"], 0)
        for drift in [
            probe.measure(str.encode, paths[1:]),
            probe.measure(lambda p: p.upper().encode(), paths),
        ]:
            with self.assertRaisesRegex(ValueError, "changed"):
                probe.same_responses(baseline, drift)
        with self.assertRaisesRegex(ValueError, "failed"):
            probe.measure(lambda _: probe.require(False, "failed"), paths, overlap=True)

    def test_origin_board_and_size_must_match(self):
        from unittest.mock import Mock

        replay = Mock()
        replay.run_info = dict(commit="e" * 40)
        row = dict(
            inputs={"open": 50000},
            placed=50000,
            plan_id="a" * 64,
            board=sha256(b"/api/v1/outlook/board?scene=busy").hexdigest(),
        )
        with patch.object(probe, "fetch", side_effect=lambda app, path: path.encode()):
            replay.row.return_value = row
            metrics = probe.profile(None, lambda: replay, 0.125)
            self.assertEqual(metrics["plan"], row["plan_id"])
            self.assertEqual(metrics["threads"], 4)
            self.assertEqual(len(metrics["warm_parallel_panels"]["reads"]), 4)
            probe.same_responses(
                metrics["first_parallel_panels"], metrics["warm_serial_panels"]
            )
            self.assertEqual(metrics["import_s"], 0.125)
            for update in (dict(placed=49999), dict(board="b" * 64)):
                replay.row.return_value = row | update
                with self.assertRaisesRegex(ValueError, "unmatched"):
                    probe.profile(None, lambda: replay, 0.125)


if __name__ == "__main__":
    unittest.main()
