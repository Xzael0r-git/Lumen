"""Smoke test UI hors-écran : pilote la vraie interface avec un serveur HTTP local, capture des PNG dans tests/shots."""
import http.server, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp(); os.environ["XDG_CONFIG_HOME"] = tmp
# Isoler les données (Windows ignore XDG_CONFIG_HOME ; on patche data_dir)
from lumen import core as _core_patch
_core_patch.data_dir = lambda: Path(tmp)
www = Path(tmp) / "www"; www.mkdir()
subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=15:duration=2", "-f", "lavfi", "-i",
                "sine=frequency=440:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-metadata", "title=Clip de démonstration",
                str(www / "Clip de démonstration.mp4")], check=True)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: Q(*a, directory=str(www), **k))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}/Clip%20de%20d%C3%A9monstration.mp4"

from PySide6.QtWidgets import QApplication
from lumen import core
from lumen.theme import STYLE, base_font, make_palette
from lumen.ui import MainWindow
app = QApplication([]); app.setStyle("Fusion"); app.setFont(base_font(13)); app.setPalette(make_palette()); app.setStyleSheet(STYLE)
s = core.Settings(); s.set("dest_dir", str(Path(tmp) / "out")); h = core.History(); m = core.DownloadManager(s, h)
w = MainWindow(s, h, m); w.resize(1200, 780); w.show()
shots = ROOT / "tests" / "shots"; shots.mkdir(exist_ok=True)
def pump(sec=0.3):
    t = time.time()
    while time.time() - t < sec: app.processEvents(); time.sleep(0.01)
def shot(n): pump(0.35); w.grab().save(str(shots / f"{n}.png"))
def until(cond, to=30):
    t = time.time()
    while not cond() and time.time() - t < to: app.processEvents(); time.sleep(0.02)
    assert cond(), "timeout"

pump(0.8); shot("1_home_empty")
w.home.url.setValue(url); w.home.analyze(url)
pump(0.1); shot("2_home_busy")
until(lambda: w.home._info is not None); shot("3_home_info")
w.home.adv.toggle(); pump(0.5); shot("4_home_advanced")
w.home.mode.setValue("audio"); pump(0.3); shot("5_home_audio")
w.home.start_download(); pump(0.1)
assert len(m.jobs) == 1 and w.home._info is None
w.go(1); shot("6_downloads_running")
until(lambda: m.jobs[0].state == "done"); shot("7_downloads_done")
out = m.jobs[0].path; print("OUT", out, os.path.getsize(out)); assert out.endswith(".mp3")
w.go(2); shot("8_history"); assert len(h.list()) == 1
w.go(3); shot("9_settings")
w.home.analyze("http://127.0.0.1:9/x.mp4"); w.go(0)
until(lambda: w.home.err.isVisible()); shot("10_error")
w.toasts.show_toast("Ajouté aux téléchargements.", "ok"); w.toasts.show_toast("Échec · test\nMessage d'erreur assez long pour passer à la ligne suivante dans la bulle.", "err"); shot("11_toasts")
w.close(); print("UI SMOKE OK")
