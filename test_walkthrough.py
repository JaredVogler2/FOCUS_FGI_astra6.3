"""Keep the narrated synthetic walkthrough usable on a disconnected review server."""

import hashlib
from html.parser import HTMLParser
from io import BytesIO
import re
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

import connect_review
import package_connect
from workspace import WALKTHROUGH, WEB, video_range


class Lesson(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chapters = []
        self.paragraphs = []
        self.inside = False
        self.assets = set()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for attr in ("src", "poster", "href"):
            if attr in values:
                self.assets.add(values[attr])
        if tag == "a" and values.get("class") == "cue":
            self.chapters.append(
                (values["href"], round(1000 * float(values["data-seconds"])))
            )
        if tag == "p" and values.get("class") == "words":
            self.paragraphs.append("")
            self.inside = True

    def handle_data(self, data):
        if self.inside:
            self.paragraphs[-1] += data

    def handle_endtag(self, tag):
        if tag == "p":
            self.inside = False


def milliseconds(stamp):
    hours, minutes, seconds, ms = map(int, re.split("[:.]", stamp))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + ms


class Walkthrough(unittest.TestCase):
    prefix = "/content/fgi-guide"
    clip = WEB / "walkthrough.mp4"

    def get(self, file, method="GET", **headers):
        app = validator(connect_review.mounted(self.prefix))
        env = {}
        setup_testing_defaults(env)
        env.update(
            REQUEST_METHOD=method,
            PATH_INFO=self.prefix + file,
            QUERY_STRING="",
            **headers,
        )
        env["wsgi.input"] = BytesIO()
        reply = []

        def start(status, items, exc_info=None):
            reply.extend((int(status.split()[0]), dict(items)))

        with patch(
            "connect_review.snapshot",
            side_effect=AssertionError(
                "Reading a video must not load application data"
            ),
        ):
            response = app(env, start)
            try:
                chunks = list(response)
                self.assertTrue(all(len(b) <= 256 * 1024 for b in chunks))
            finally:
                response.close()
        return *reply, b"".join(chunks)

    def test_synthetic_media_and_navigation_are_in_the_bundle(self):
        for path, content_type in WALKTHROUGH.items():
            self.assertIn(path[1:], package_connect.WEB)
            status, headers, body = self.get(path, method="HEAD")
            self.assertEqual((status, body), (200, b""))
            self.assertEqual(
                int(headers["Content-Length"]), (WEB / path[1:]).stat().st_size
            )
            self.assertEqual(headers["Content-Type"].split(";")[0], content_type)
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        data = (WEB / "walkthrough.html").read_text()
        lesson = Lesson()
        lesson.feed(data)
        self.assertTrue(
            {"." + f for f in WALKTHROUGH if f != "/walkthrough.html"} <= lesson.assets
        )
        self.assertTrue(all(k.startswith(("./", "#")) for k in lesson.assets))
        self.assertIn("./?cut=busy#outlook", lesson.assets)
        self.assertNotIn("walkthrough.mp4", (WEB / "index.html").read_text())
        self.assertIn('href="./walkthrough.html"', (WEB / "roles.js").read_text())
        card = (WEB / "shift-card.pdf").read_bytes()
        self.assertTrue(card.startswith(b"%PDF-"))
        self.assertIn(b"https://focus-fgi.vercel.app/walkthrough.html", card)
        # Pinned after decoding the standalone QR and the rendered card at
        # 96, 150 and 300 dpi. Repeat those scans before changing either file.
        self.assertEqual(
            hashlib.sha256(card).hexdigest(),
            "393a5f4accaeb197d81a7d108274472bf26f2d54003004ddfc965c0e3173a8ca",
        )
        self.assertEqual(
            hashlib.sha256((WEB / "video-qr.png").read_bytes()).hexdigest(),
            "94beb4ffbc7c3faed1136be2e729b403e125c94c6815c0372c2bda442a99d413",
        )

    def test_chapters_transcript_and_timed_captions_agree(self):
        page = Lesson()
        page.feed((WEB / "walkthrough.html").read_text())
        self.assertEqual(len(page.chapters), 13)
        self.assertEqual(len(set(url for url, _ in page.chapters)), 13)
        self.assertEqual(len(page.paragraphs), 13)
        vtt = (WEB / "walkthrough.vtt").read_text().strip().split("\n\n")
        self.assertEqual(vtt[0], "WEBVTT")
        self.assertEqual(len(vtt) - 1, 93)
        cues = {}
        end = 0
        for i, block in enumerate(vtt[1:], 1):
            label, times, *body = block.splitlines()
            self.assertEqual(label, str(i))
            start, stop = map(milliseconds, times.split(" --> "))
            self.assertEqual(start, end)
            self.assertGreater(stop, start)
            cues[start] = " ".join(body)
            end = stop
        self.assertEqual(end, 407960)
        starts = [x for _, x in page.chapters] + [end]
        self.assertEqual(starts[0], 0)
        for first, last, wording in zip(starts, starts[1:], page.paragraphs):
            self.assertIn(first, cues)
            self.assertLess(first, last)
            expected = " ".join(t for k, t in cues.items() if first <= k < last)
            self.assertEqual(" ".join(wording.split()), expected)
        self.assertIn(("#tracker", 174600), page.chapters)
        self.assertIn(("#parts", 284000), page.chapters)

    def test_pinned_movie_has_fast_start(self):
        # No media decoder is needed on an offline machine. check_walkthrough.py
        # separately verifies actual playback, seeking and the last frame.
        with self.clip.open("rb") as source:
            self.assertEqual(
                hashlib.file_digest(source, "sha256").hexdigest(),
                "03238735a27584d469cb9260db9117595c7da3a3ccc5fe4a260119560b54c9e8",
            )
        with self.clip.open("rb") as source:
            head = source.read(65536)
        self.assertEqual(head[4:8], b"ftyp")
        self.assertIn(b"moov", head[:256])
        self.assertNotIn(b"mdat", head[:256])
        self.assertIn(b"avc1", head)

    def test_byte_ranges_are_seekable(self):
        size = self.clip.stat().st_size
        for request, left, right in (
            ("bytes=0-1", 0, 2),
            ("bytes=700007-1000456", 700007, 1000457),
            ("bytes=-321", size - 321, size),
            (f"bytes={size - 280}-", size - 280, size),
            (f"bytes={size - 82}-{size + 300}", size - 82, size),
        ):
            with self.subTest(request=request):
                code, h, data = self.get("/walkthrough.mp4", HTTP_RANGE=request)
                self.assertEqual(code, 206)
                self.assertEqual(h["Accept-Ranges"], "bytes")
                self.assertEqual(h["Content-Range"], f"bytes {left}-{right - 1}/{size}")
                self.assertEqual(int(h["Content-Length"]), right - left)
                with self.clip.open("rb") as stream:
                    stream.seek(left)
                    self.assertEqual(data, stream.read(right - left))
        self.assertEqual(video_range("bytes=-100", 10), (0, 10))
        self.assertEqual(video_range("bytes=0-", 10), (0, 10))

    def test_unverifiable_if_range_serves_the_full_movie(self):
        code, headers, data = self.get(
            "/walkthrough.mp4", HTTP_RANGE="bytes=100-", HTTP_IF_RANGE='"old-film"'
        )
        self.assertEqual(code, 200)
        self.assertNotIn("Content-Range", headers)
        self.assertEqual(data, self.clip.read_bytes())

    def test_unsupported_ranges_do_not_fall_through_to_the_app(self):
        for bad in (
            "bytes=-",
            "bytes=-0",
            "bytes=99-98",
            "bytes=0-1,4-9",
            "items=0-3",
            f"bytes={self.clip.stat().st_size}-",
            "bytes=" + "9" * 50 + "-",
        ):
            code, h, data = self.get("/walkthrough.mp4", HTTP_RANGE=bad)
            self.assertEqual((code, data), (416, b""))
            self.assertEqual(h["Content-Range"], f"bytes */{self.clip.stat().st_size}")
        for item in ("/walkthrough.vtt", "/walkthrough.js", "/shift-card.pdf"):
            code, h, data = self.get(item, HTTP_RANGE="bytes=0-1")
            self.assertEqual((code, data), (200, (WEB / item[1:]).read_bytes()))


if __name__ == "__main__":
    unittest.main()
