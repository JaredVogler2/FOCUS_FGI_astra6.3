"""Exercise the WSGI gateway without access to any Connect installation."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from connect_review import bundle_release, mounted
from workspace import App, DOCS, WEB, schema


class Connect(unittest.TestCase):
    prefix = "/content/demo-fgi"

    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.model = App(Path(tmp.name) / "local.sqlite")

    def request(self, path, query="", method="GET", body=b"", **headers):
        env = {}
        setup_testing_defaults(env)
        env.update(
            REQUEST_METHOD=method,
            PATH_INFO=self.prefix + path,
            QUERY_STRING=query,
            **headers,
        )
        if body:
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
                env["CONTENT_TYPE"] = "application/json"
            env["CONTENT_LENGTH"] = str(len(body))
        env["wsgi.input"] = BytesIO(body)
        response = []

        def begin(status, headers, exc_info=None):
            response.extend([int(status.split()[0]), dict(headers)])

        with patch("connect_review.snapshot", return_value=self.model):
            it = validator(mounted(self.prefix))(env, begin)
            try:
                result = b"".join(it)
            finally:
                it.close()
        return (*response, result)

    def test_only_a_staged_bundle_identifies_its_source(self):
        with (
            TemporaryDirectory() as folder,
            patch("connect_review.__file__", str(Path(folder) / "connect_review.py")),
        ):
            marker = Path(folder) / "review-commit.txt"
            self.assertIsNone(bundle_release())
            marker.write_bytes(b"b" * 40 + b"\n")
            release = bundle_release()
            self.assertEqual(release, "connect-bundle/" + "b" * 40)
            with patch("connect_review.BUNDLE_RELEASE", release):
                status, headers, _ = self.request("/ping", HTTP_X_FGI_RELEASE="spoof")
                self.assertEqual(status, 200)
                self.assertEqual(headers["X-FGI-Release"], release)
            marker.write_bytes(b"b" * 40 + b"\nextra\n")
            with self.assertRaises(ValueError):
                bundle_release()

    def test_documentation(self):
        for url in sorted(DOCS):
            status, h, body = self.request(url)
            self.assertEqual(status, 200, url)
            self.assertEqual(body, (WEB / url[1:]).read_bytes())
            self.assertEqual(int(h["Content-Length"]), len(body))
            self.assertEqual(h["X-Content-Type-Options"], "nosniff")
            self.assertEqual(h["X-Frame-Options"], "DENY")
            if url.endswith(".zip"):
                self.assertEqual(h["Content-Type"], "application/zip")
        for name in ["guide", "api-docs"]:
            self.assertEqual(
                self.request("/" + name)[1]["Location"], name + "/index.html"
            )
            self.assertEqual(
                self.request("/" + name + "/")[2],
                self.request("/" + name + "/index.html")[2],
            )
        self.assertEqual(json.loads(self.request("/openapi.json")[2]), schema())

    def test_content_root_and_prefix(self):
        status, h, body = self.request(
            "", "cut=busy&x=1", HTTP_X_FORWARDED_HOST="invalid.example"
        )
        self.assertEqual(
            (status, h["Location"], body), (308, self.prefix + "/?cut=busy&x=1", b"")
        )
        for path in ("/", "/customer", "/analytics", "/guide/", "/api-docs/"):
            status, h, src = self.request(path)
            self.assertEqual(status, 200, path)
            self.assertNotIn(b'href="/', src)
            self.assertNotIn(b'src="/', src)
            self.assertEqual(h["X-FGI-Workspace"], "synthetic-tab")
        status, h, body = self.request("/app.js", method="HEAD")
        self.assertEqual((status, body), (200, b""))
        self.assertEqual(int(h["Content-Length"]), (WEB / "app.js").stat().st_size)

    def test_rejects_other_routes(self):
        for path in [
            "/guide/../model.py",
            "/guide/./index.html",
            "/api-docs/../openapi.json",
            "//external",
            "/a\\b",
        ]:
            self.assertEqual(self.request(path)[0], 400, path)
        self.assertEqual(self.request("/guide/not-present.txt")[0], 404)
        self.assertEqual(self.request("/guide/kit/match_catalog.py")[0], 404)
        self.assertEqual(
            self.request("/api/index", "__fgi_path=api/v1/snapshot")[0], 404
        )
        self.assertEqual(self.request("/api/v1/snapshot", method="DELETE")[0], 405)
        self.assertEqual(
            self.request(
                "/api/v1/ask",
                method="POST",
                body=b"x" * 16500,
                CONTENT_TYPE="application/json",
            )[0],
            400,
        )
        with self.assertRaises(ValueError):
            mounted("//external")

    def test_release_integrity_failure_is_not_a_bad_request(self):
        import fleet_release
        import forward_release

        for timeline, reader in (
            ("economics", "study"),
            ("outlook", "projected_study"),
        ):
            for exc in (
                ValueError("wrong benchmark"),
                FileNotFoundError("hidden/simulation"),
                KeyError("unavailable key"),
                json.JSONDecodeError("broken", "data", 1),
            ):
                with (
                    self.subTest(
                        timeline=timeline, reader=reader, error=type(exc).__name__
                    ),
                    patch("fleet_study_view." + reader, side_effect=exc),
                ):
                    route = "/api/v1/" + timeline + "/study"
                    status, headers, body = self.request(route)
                    self.assertEqual(status, 503)
                    self.assertEqual(headers["Cache-Control"], "no-store")
                    self.assertEqual(
                        json.loads(body), {"error": fleet_release.UNVERIFIED}
                    )
                    self.assertEqual(self.request(route, "against=bogus")[0], 400)
        for service, factory in (
            (fleet_release, "Replay"),
            (forward_release, "ForwardReplay"),
        ):
            failure = ValueError("rejected version")
            with (
                patch.object(service, factory, side_effect=failure),
                self.assertRaises(fleet_release.ArtifactError) as error,
            ):
                service.replay.__wrapped__()
            self.assertIs(error.exception.__cause__, failure)
        with patch(
            "fleet_explain.replay",
            side_effect=fleet_release.ArtifactError("hidden detail"),
        ):
            status, _, body = self.request(
                "/api/v1/ask",
                method="POST",
                body={"question": "How much better?", "context": "economics:busy"},
            )
            self.assertEqual(status, 503)
            self.assertEqual(json.loads(body), {"error": fleet_release.UNVERIFIED})

    def test_ask_and_hosted_journal_are_distinct(self):
        status, headers, body = self.request(
            "/api/v1/ask", method="POST", body={"question": "Why WO-4111?"}
        )
        self.assertEqual(status, 200)
        self.assertIn("WO-4111", json.loads(body)["answer"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(
            self.request(
                "/api/v1/ask",
                method="POST",
                body={"question": "Why?"},
                HTTP_SEC_FETCH_SITE="cross-site",
            )[0],
            403,
        )
        for item in ("reviews", "handoffs"):
            self.assertEqual(
                self.request("/api/v1/" + item, method="POST", body={"job": "WO-4111"})[
                    0
                ],
                409,
            )
        self.assertEqual(json.loads(self.request("/api/v1/reviews")[2]), [])

    def test_synthetic_read_identity(self):
        for shift in ("day", "night"):
            r = json.loads(self.request("/api/v1/snapshot", "shift=" + shift)[2])
            self.assertEqual(r["shift"], shift)
            self.assertEqual(r["revision"], self.model.view(shift).data["revision"])
            self.assertEqual(
                r["frozen"],
                json.loads(self.request("/api/v1/baseline", "shift=" + shift)[2]),
            )


if __name__ == "__main__":
    unittest.main()
