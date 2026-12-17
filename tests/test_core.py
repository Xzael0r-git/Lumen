"""Tests du moteur (sans réseau externe) : un serveur HTTP local sert un petit MP4 généré par FFmpeg."""
import http.server, os, shutil, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QCoreApplication
from lumen import core

HAS_FF = core.find_ffmpeg()[0]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.src = os.path.join(cls.tmp, "www"); os.makedirs(cls.src)
        if HAS_FF:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=15:duration=3",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", os.path.join(cls.src, "clip.mp4")], check=True)
        h = lambda *a, **k: Quiet(*a, directory=cls.src, **k)
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}/clip.mp4"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); shutil.rmtree(cls.tmp, ignore_errors=True)


class Pure(unittest.TestCase):
    def test_formatters(self):
        self.assertEqual(core.fmt_time(65), "1:05"); self.assertEqual(core.fmt_time(3725), "1:02:05")
        self.assertEqual(core.fmt_bytes(1536), "1,5 Ko"); self.assertEqual(core.fmt_bytes(10), "10 o")

    def test_friendly_errors(self):
        self.assertIn("pas pris en charge", core.friendly_error("ERROR: Unsupported URL: x"))
        self.assertIn("privée", core.friendly_error("ERROR: [youtube] a: Private video"))
        self.assertIn("Connexion", core.friendly_error("<urlopen error [Errno -2] Name or service not known>"))
        self.assertEqual(core.friendly_error("ERROR: [x] id: boom"), "boom")

    def test_build_opts_video(self):
        j = core.Job(url="u", dest="/d", height="720", container="mp4")
        o = core.build_opts(j)
        self.assertIn("height<=720", o["format"]); self.assertEqual(o["merge_output_format"], "mp4")
        self.assertTrue(o["noplaylist"])
        self.assertIn("h264", " ".join(o["format_sort"]))

    def test_build_opts_audio_and_nofffmpeg(self):
        j = core.Job(url="u", dest="/d", mode="audio", audio_fmt="mp3", audio_q="320")
        pp = core.build_opts(j)["postprocessors"][0]
        self.assertEqual((pp["key"], pp["preferredcodec"], pp["preferredquality"]), ("FFmpegExtractAudio", "mp3", "320K"))
        o = core.build_opts(j, ff_ok=False)
        self.assertNotIn("postprocessors", o); self.assertIn("bestaudio", o["format"])
        self.assertNotIn("preferredquality", core.build_opts(core.Job(url="u", dest="d", mode="audio", audio_fmt="flac"))["postprocessors"][0])

    def test_thumb_and_subs_rules(self):
        j = core.Job(url="u", dest="d", mode="audio", audio_fmt="wav", embed_thumb=True)
        self.assertFalse(core.can_embed_thumb(j)); self.assertNotIn("writethumbnail", core.build_opts(j))
        j = core.Job(url="u", dest="d", subs=True, embed_thumb=True)
        o = core.build_opts(j)
        self.assertTrue(o["writesubtitles"]); keys = [p["key"] for p in o["postprocessors"]]
        self.assertEqual(keys[0], "FFmpegThumbnailsConvertor"); self.assertEqual(keys[-1], "EmbedThumbnail")

    def test_playlist_template_and_custom_name(self):
        self.assertIn("playlist_title", core.build_opts(core.Job(url="u", dest="d", is_playlist=True))["outtmpl"])
        o = core.build_opts(core.Job(url="u", dest="d", name='a/b:c%'))
        self.assertEqual(o["outtmpl"], "a_b_c%%.%(ext)s")

    def test_settings_and_history(self):
        d = tempfile.mkdtemp()
        s = core.Settings(Path(d) / "s.json"); seen = []
        s.changed.connect(lambda k, v: seen.append((k, v)))
        s.set("mode", "audio"); s.set("mode", "audio")
        self.assertEqual(seen, [("mode", "audio")]); self.assertEqual(core.Settings(Path(d) / "s.json").get("mode"), "audio")
        self.assertEqual(s.get("height"), "best")
        h = core.History(Path(d) / "h.db"); h.add(core.Job(url="u", title="Hello", state="done"))
        self.assertEqual(len(h.list("ell")), 1); self.assertEqual(len(h.list("zzz")), 0)
        h.delete(h.list()[0]["id"]); self.assertEqual(h.list(), [])


@unittest.skipUnless(HAS_FF, "FFmpeg requis")
class Engine(Base):
    def run_dl(self, job, cancel_after=None):
        ev = []; t0 = time.time()
        def cancelled(): return cancel_after is not None and len([e for e in ev if e[0] == "progress"]) >= cancel_after
        res = core.run_download(job, core.find_ffmpeg(), lambda k, p: ev.append((k, p)), cancelled)
        return res, ev

    def test_info(self):
        info = core.fetch_info(self.url)
        self.assertEqual(info["title"], "clip"); self.assertFalse(info["is_playlist"])

    def test_info_bad_url(self):
        with self.assertRaises(Exception) as c: core.fetch_info("http://127.0.0.1:9/nope.mp4")
        self.assertTrue(core.friendly_error(str(c.exception)))

    def test_video_download(self):
        out = os.path.join(self.tmp, "v")
        res, ev = self.run_dl(core.Job(url=self.url, dest=out, name="Mon test"))
        self.assertTrue(os.path.isfile(res["paths"][0])); self.assertTrue(res["paths"][0].endswith("Mon test.mp4"))

    def test_audio_conversions(self):
        for fmt in ("mp3", "flac", "wav", "m4a", "opus"):
            out = os.path.join(self.tmp, "a_" + fmt)
            res, ev = self.run_dl(core.Job(url=self.url, dest=out, mode="audio", audio_fmt=fmt, audio_q="192"))
            self.assertTrue(res["paths"][0].endswith("." + fmt), fmt)
            self.assertGreater(os.path.getsize(res["paths"][0]), 1000)
            self.assertIn(("state", "converting"), ev)

    def test_cancel_cleans(self):
        out = os.path.join(self.tmp, "c")
        j = core.Job(url=self.url, dest=out)
        with self.assertRaises(core.Cancelled): self.run_dl(j, cancel_after=0)
        self.assertEqual([f for f in os.listdir(out) if f.endswith((".mp4", ".part"))] if os.path.isdir(out) else [], [])


@unittest.skipUnless(HAS_FF, "FFmpeg requis")
class Manager(Base):
    def test_queue_events_history(self):
        app = QCoreApplication.instance() or QCoreApplication([])
        d = tempfile.mkdtemp(); s = core.Settings(Path(d) / "s.json"); s.set("concurrent", "1")
        h = core.History(Path(d) / "h.db"); m = core.DownloadManager(s, h)
        out = os.path.join(self.tmp, "m")
        jobs = [core.Job(url=self.url, dest=out, name=f"q{i}") for i in range(2)]
        bad = core.Job(url="http://127.0.0.1:9/x.mp4", dest=out)
        for j in jobs + [bad]: m.add(j)
        self.assertEqual(len(m.tasks), 1)  # limite de simultanéité respectée
        t0 = time.time()
        while m.pending() and time.time() - t0 < 60: app.processEvents(); time.sleep(0.02)
        states = {j.name or "bad": j.state for j in m.jobs}
        self.assertEqual(states, {"q0": "done", "q1": "done", "bad": "error"})
        self.assertTrue(bad.error); self.assertEqual(len(h.list()), 3)
        m.retry(bad); self.assertEqual(bad.state, "analyzing")
        m.cancel(bad)
        t0 = time.time()
        while m.pending() and time.time() - t0 < 30: app.processEvents(); time.sleep(0.02)
        self.assertIn(bad.state, ("cancelled", "error"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
