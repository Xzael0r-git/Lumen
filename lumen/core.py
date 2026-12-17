"""Moteur de Lumen : réglages, historique SQLite, analyse/téléchargement yt-dlp, file d'attente.

Les fonctions « pures » (build_opts, run_download, fetch_info, friendly_error...) n'ont pas besoin de Qt ;
les classes Qt ne sont qu'une fine enveloppe asynchrone par-dessus.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThread, Signal

APP_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- constantes d'options

HEIGHTS = [("best", "Meilleure qualité"), ("2160", "2160p · 4K"), ("1440", "1440p · 2K"), ("1080", "1080p · Full HD"),
           ("720", "720p · HD"), ("480", "480p"), ("360", "360p")]
CONTAINERS = [("mp4", "MP4"), ("mkv", "MKV"), ("webm", "WebM")]
AUDIO_FMTS = [("mp3", "MP3"), ("m4a", "M4A (AAC)"), ("opus", "Opus"), ("flac", "FLAC · sans perte"),
              ("wav", "WAV · sans perte"), ("aac", "AAC"), ("vorbis", "Vorbis (OGG)")]
AUDIO_Q = [("best", "Meilleur"), ("320", "320 kbps"), ("256", "256 kbps"), ("192", "192 kbps"), ("128", "128 kbps")]
LOSSLESS = {"flac", "wav"}
NAME_TPLS = [("%(title)s.%(ext)s", "Titre"), ("%(uploader)s - %(title)s.%(ext)s", "Auteur - Titre"),
             ("%(title)s [%(id)s].%(ext)s", "Titre [identifiant]")]
COOKIES = [("", "Aucun"), ("firefox", "Firefox"), ("edge", "Edge"), ("chrome", "Chrome"), ("brave", "Brave")]

DEFAULTS = {
    "dest_dir": str(Path.home() / "Downloads"), "name_tpl": NAME_TPLS[0][0], "concurrent": "2",
    "mode": "video", "height": "best", "container": "mp4", "audio_fmt": "mp3", "audio_q": "best",
    "subs": False, "sub_langs": "fr,en", "embed_subs": True, "embed_thumb": False, "embed_meta": True,
    "playlist": True, "clipboard": True, "cookies": "", "ffmpeg_path": "",
    "interface_lang": "system",
}


def data_dir() -> Path:
    base = os.environ.get("APPDATA") if os.name == "nt" else os.environ.get("XDG_CONFIG_HOME")
    d = Path(base or Path.home() / ".config") / "Lumen"
    d.mkdir(parents=True, exist_ok=True)
    return d


# --------------------------------------------------------------------------- formatage / erreurs

def fmt_bytes(n) -> str:
    if not n:
        return "0 o"
    n = float(n)
    for u in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024 or u == "To":
            return f"{n:.0f} {u}" if u == "o" else f"{n:.1f} {u}".replace(".", ",")
        n /= 1024


def fmt_time(s) -> str:
    if s is None:
        return "—"
    s = int(s)
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def friendly_error(msg: str) -> str:
    m = _ANSI.sub("", str(msg or "")).strip()
    low = m.lower()
    rules = [
        (("unsupported url",), "Ce lien n'est pas pris en charge par yt-dlp."),
        (("private video",), "Cette vidéo est privée. Essayez l'option « Cookies du navigateur » dans les paramètres."),
        (("sign in to confirm your age", "age-restricted", "age restricted"),
         "Vidéo soumise à une restriction d'âge : choisissez un navigateur dans « Cookies du navigateur »."),
        (("sign in to confirm you", "confirm you're not a bot", "confirm you’re not a bot"),
         "YouTube demande une vérification. Choisissez un navigateur connecté dans « Cookies du navigateur »."),
        (("http error 429", "too many requests"), "Trop de requêtes : le site limite temporairement l'accès. Réessayez plus tard."),
        (("video unavailable", "this video is not available", "has been removed", "no longer available"),
         "Cette vidéo n'est plus disponible."),
        (("getaddrinfo failed", "name or service not known", "unable to download webpage", "network is unreachable",
          "timed out", "connection reset", "temporary failure in name resolution", "urlopen error"),
         "Connexion impossible. Vérifiez votre accès Internet puis réessayez."),
        (("ffmpeg is not installed", "ffprobe and ffmpeg not found", "ffmpeg not found", "postprocessing"),
         "FFmpeg est introuvable ou a échoué : la conversion n'a pas pu être effectuée."),
        (("geo restricted", "not available in your country"), "Contenu indisponible dans votre pays."),
        (("no space left",), "Espace disque insuffisant."),
        (("permission denied",), "Accès refusé au dossier de destination."),
    ]
    for keys, text in rules:
        if any(k in low for k in keys):
            return text
    m = re.sub(r"^(ERROR:\s*)+", "", m)
    m = re.sub(r"^\[[^\]]+\]\s*[\w\-]+:\s*", "", m)
    return (m[:220] + "…") if len(m) > 220 else (m or "Erreur inconnue.")


def safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:150].replace("%", "%%")


# --------------------------------------------------------------------------- réglages & historique

class Settings(QObject):
    changed = Signal(str, object)

    def __init__(self, path: Path | None = None):
        super().__init__()
        self.path = Path(path) if path else data_dir() / "settings.json"
        self.d: dict = {}
        try:
            self.d = json.loads(self.path.read_text("utf-8"))
        except Exception:
            self.d = {}

    def get(self, k):
        return self.d.get(k, DEFAULTS[k])

    def set(self, k, v):
        if self.get(k) == v and k in self.d:
            return
        self.d[k] = v
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=1), "utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass
        self.changed.emit(k, v)


class History:
    def __init__(self, path: Path | str | None = None):
        self.db = sqlite3.connect(str(path or data_dir() / "history.db"))
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS downloads(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, url TEXT, title TEXT, uploader TEXT, mode TEXT,
            fmt TEXT, path TEXT, status TEXT, size INTEGER, note TEXT)""")
        self.db.commit()

    def add(self, j: "Job"):
        self.db.execute("INSERT INTO downloads(ts,url,title,uploader,mode,fmt,path,status,size,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (time.time(), j.url, j.title, j.uploader, j.mode, j.label, j.path, j.state, j.size, j.error or j.note))
        self.db.commit()

    def list(self, q="", limit=300):
        like = f"%{q.strip()}%"
        return self.db.execute("SELECT * FROM downloads WHERE title LIKE ? OR uploader LIKE ? OR url LIKE ? "
                               "ORDER BY ts DESC LIMIT ?", (like, like, like, limit)).fetchall()

    def delete(self, rid):
        self.db.execute("DELETE FROM downloads WHERE id=?", (rid,))
        self.db.commit()

    def clear(self):
        self.db.execute("DELETE FROM downloads")
        self.db.commit()


# --------------------------------------------------------------------------- FFmpeg

def find_ffmpeg(custom: str = ""):
    """Retourne (trouvé, dossier|None)."""
    exe = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    cands = []
    if custom:
        cands.append(custom)
    cands += [str(APP_DIR / "ffmpeg" / "bin"), str(APP_DIR / "ffmpeg"), str(APP_DIR), str(APP_DIR / "bin")]
    for c in cands:
        d = c if os.path.isdir(c) else os.path.dirname(c)
        if d and os.path.isfile(os.path.join(d, exe)):
            return True, d
    w = shutil.which("ffmpeg")
    return (True, os.path.dirname(w)) if w else (False, None)


# --------------------------------------------------------------------------- job & options yt-dlp

@dataclass
class Job:
    url: str
    title: str = ""
    uploader: str = ""
    duration: int | None = None
    thumb: bytes | None = None
    mode: str = "video"
    height: str = "best"
    container: str = "mp4"
    audio_fmt: str = "mp3"
    audio_q: str = "best"
    subs: bool = False
    sub_langs: str = "fr,en"
    embed_subs: bool = True
    embed_thumb: bool = False
    embed_meta: bool = True
    dest: str = ""
    name: str = ""
    template: str = NAME_TPLS[0][0]
    is_playlist: bool = False
    n_items: int = 0
    cookies: str = ""
    ffmpeg_path: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    state: str = "queued"
    pct: float = 0.0
    speed: float | None = None
    downloaded: int = 0
    total: int | None = None
    eta: int | None = None
    pl_index: int = 0
    pl_total: int = 0
    error: str = ""
    note: str = ""
    path: str = ""
    size: int = 0

    @property
    def label(self) -> str:
        if self.mode == "audio":
            q = "" if (self.audio_q == "best" or self.audio_fmt in LOSSLESS) else f" · {self.audio_q} kbps"
            return f"{self.audio_fmt.upper()}{q}"
        h = "meilleure qualité" if self.height == "best" else f"≤ {self.height}p"
        return f"{self.container.upper()} · {h}"

    def reset(self):
        self.state, self.pct, self.speed, self.downloaded, self.total, self.eta = "queued", 0.0, None, 0, None, None
        self.pl_index = self.pl_total = 0
        self.error = self.note = ""


def can_embed_thumb(j: Job) -> bool:
    if j.mode == "audio":
        return j.audio_fmt in {"mp3", "m4a", "opus", "flac", "vorbis"}
    return j.container in {"mp4", "mkv"}


def build_opts(j: Job, ff_ok: bool = True, ff_loc: str | None = None) -> dict:
    o: dict = {
        "quiet": True, "no_warnings": True, "noprogress": True, "consoletitle": False, "windowsfilenames": True,
        "trim_file_name": 160, "retries": 5, "fragment_retries": 5, "socket_timeout": 20,
        "concurrent_fragment_downloads": 4, "noplaylist": not j.is_playlist, "paths": {"home": j.dest},
        "ignoreerrors": "only_download" if j.is_playlist else False,
    }
    if j.is_playlist:
        tmpl = "%(playlist_title|Playlist)s/%(playlist_index)s - %(title)s.%(ext)s"
    elif j.name.strip():
        tmpl = safe_name(j.name) + ".%(ext)s"
    else:
        tmpl = j.template
    o["outtmpl"] = tmpl
    if ff_loc:
        o["ffmpeg_location"] = ff_loc
    if j.cookies:
        o["cookiesfrombrowser"] = (j.cookies,)
    pps: list[dict] = []
    if j.mode == "audio":
        if ff_ok:
            o["format"] = "bestaudio/best"
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": j.audio_fmt}
            if j.audio_fmt not in LOSSLESS:
                if j.audio_q != "best":
                    pp["preferredquality"] = f"{j.audio_q}K"
                elif j.audio_fmt == "mp3":
                    pp["preferredquality"] = "0"
            pps.append(pp)
        else:  # sans FFmpeg : flux audio d'origine
            o["format"] = "bestaudio[ext=m4a]/bestaudio/best"
    else:
        cap = "" if j.height == "best" else f"[height<={j.height}]"
        if ff_ok:
            o["format"] = f"bv*{cap}+ba/b{cap}" + (f"/b" if cap else "")
            o["merge_output_format"] = j.container
            if j.container == "mp4":
                o["format_sort"] = ["res", "vcodec:h264", "acodec:aac"]
            elif j.container == "webm":
                o["format_sort"] = ["res", "vcodec:vp9", "acodec:opus"]
        else:
            o["format"] = f"b{cap}/b"
        if j.subs and ff_ok:
            o.update(writesubtitles=True, writeautomaticsub=True,
                     subtitleslangs=[s.strip() for s in j.sub_langs.split(",") if s.strip()] or ["en"])
            pps.append({"key": "FFmpegSubtitlesConvertor", "format": "srt"})
            if j.embed_subs:
                pps.append({"key": "FFmpegEmbedSubtitle"})
    if ff_ok and j.embed_meta:
        pps.append({"key": "FFmpegMetadata", "add_chapters": True, "add_metadata": True})
    if ff_ok and j.embed_thumb and can_embed_thumb(j):
        o["writethumbnail"] = True
        pps.insert(0, {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
        pps.append({"key": "EmbedThumbnail"})
    if pps:
        o["postprocessors"] = pps
    return o


class Cancelled(Exception):
    pass


class _Log:
    def __init__(self):
        self.errors: list[str] = []

    def debug(self, m): pass
    def info(self, m): pass
    def warning(self, m): pass

    def error(self, m):
        self.errors.append(_ANSI.sub("", str(m)))


def run_download(j: Job, ff, emit, cancelled, keep_partial=lambda: False) -> dict:
    """Télécharge `j`. emit(kind, payload) ; cancelled() -> bool. Lève Cancelled ou DownloadError."""
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadCancelled

    ff_ok, ff_loc = ff
    os.makedirs(j.dest, exist_ok=True)
    o = build_opts(j, ff_ok, ff_loc)
    log = _Log()
    paths: list[str] = []
    names: set[str] = set()
    st = {"idx": 0, "t": 0.0}

    def prog(d):
        if d.get("filename"):
            names.add(d["filename"])
        if cancelled():
            raise DownloadCancelled()
        info = d.get("info_dict") or {}
        n_streams = len(info.get("requested_formats") or [1]) or 1
        pl_i, pl_n = info.get("playlist_index") or 0, info.get("n_entries") or 0
        if d["status"] == "downloading":
            now = time.monotonic()
            if now - st["t"] < 0.12:
                return
            st["t"] = now
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            frac = min(done / total, 1.0) if total else 0.0
            overall = (st["idx"] + frac) / n_streams
            if pl_n:
                overall = ((pl_i - 1) + overall) / pl_n
            emit("progress", dict(pct=overall, speed=d.get("speed"), downloaded=done, total=total, eta=d.get("eta"),
                                  pl_index=pl_i, pl_total=pl_n))
        elif d["status"] == "finished":
            st["idx"] += 1
            if st["idx"] >= n_streams:
                st["idx"] = 0

    def pp(d):
        if d.get("status") == "started":
            if cancelled():
                raise DownloadCancelled()
            emit("state", "converting")

    o.update(logger=log, progress_hooks=[prog], postprocessor_hooks=[pp], post_hooks=[paths.append])
    try:
        with YoutubeDL(o) as ydl:
            info = ydl.extract_info(j.url, download=True)
    except DownloadCancelled:
        _cleanup(names, keep_partial())
        raise Cancelled()
    except Exception as e:
        if cancelled():
            _cleanup(names, keep_partial())
            raise Cancelled()
        raise
    if cancelled():
        _cleanup(names, keep_partial())
        raise Cancelled()
    if not paths and info:
        entries = info.get("entries") or [info]
        for en in entries:
            for rd in (en or {}).get("requested_downloads") or []:
                if rd.get("filepath"):
                    paths.append(rd["filepath"])
    paths = [p for p in dict.fromkeys(paths) if os.path.exists(p)]
    if not paths:
        raise RuntimeError(log.errors[-1] if log.errors else "Aucun fichier n'a été téléchargé.")
    return {"paths": paths, "errors": log.errors, "info": {"title": (info or {}).get("title")}}


def _cleanup(names, keep):
    if keep:
        return
    for fn in names:
        for suf in (".part", ".ytdl"):
            try:
                os.remove(fn + suf)
            except OSError:
                pass
        for f in glob.glob(glob.escape(fn) + ".part-Frag*"):
            try:
                os.remove(f)
            except OSError:
                pass


def fetch_bytes(url: str, limit=3_000_000) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.read(limit)
    except Exception:
        return None


def fetch_info(url: str, cookies: str = "", playlist: bool = True) -> dict:
    from yt_dlp import YoutubeDL
    o = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist",
         "noplaylist": not playlist, "socket_timeout": 15, "logger": _Log()}
    if cookies:
        o["cookiesfrombrowser"] = (cookies,)
    with YoutubeDL(o) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise RuntimeError("Aucune information trouvée pour ce lien.")
    is_pl = info.get("_type") == "playlist"
    entries = list(info.get("entries") or []) if is_pl else []
    entries = [e for e in entries if e]
    thumb = info.get("thumbnail")
    if not thumb:
        ths = info.get("thumbnails") or (entries[0].get("thumbnails") if entries else None) or []
        thumb = (ths[-1].get("url") if ths else None) or (entries[0].get("thumbnail") if entries else None)
    heights = [f.get("height") for f in (info.get("formats") or []) if f.get("height") and f.get("vcodec") != "none"]
    first = entries[0] if entries else {}
    return {
        "title": info.get("title") or first.get("title") or url,
        "uploader": info.get("uploader") or info.get("channel") or info.get("uploader_id") or info.get("playlist_uploader") or "",
        "duration": None if is_pl else info.get("duration"), "thumb_url": thumb, "is_playlist": is_pl,
        "n_items": info.get("playlist_count") or len(entries), "max_height": max(heights) if heights else None,
        "site": info.get("extractor_key") or "", "url": url,
    }


# --------------------------------------------------------------------------- enveloppes Qt

class _InfoSig(QObject):
    done = Signal(int, dict, object)
    failed = Signal(int, str)


class InfoJob(QRunnable):
    def __init__(self, token: int, url: str, cookies: str, playlist: bool):
        super().__init__()
        self.token, self.url, self.cookies, self.playlist = token, url, cookies, playlist
        self.sig = _InfoSig()

    def run(self):
        try:
            info = fetch_info(self.url, self.cookies, self.playlist)
            thumb = fetch_bytes(info["thumb_url"]) if info.get("thumb_url") else None
            self.sig.done.emit(self.token, info, thumb)
        except Exception as e:
            self.sig.failed.emit(self.token, friendly_error(str(e)))


class _UpdSig(QObject):
    done = Signal(bool, str)


class UpdateJob(QRunnable):
    def __init__(self):
        super().__init__()
        self.sig = _UpdSig()

    def run(self):
        try:
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp[default]"],
                               capture_output=True, text=True, timeout=240, **kw)
            self.sig.done.emit(r.returncode == 0, (r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout) else "")
        except Exception as e:
            self.sig.done.emit(False, str(e))


class DownloadTask(QThread):
    event = Signal(str, str, object)  # job_id, kind, payload

    def __init__(self, job: Job, ff):
        super().__init__()
        self.job, self.ff = job, ff
        self._cancel = False
        self._keep = False

    def cancel(self, keep_partial=False):
        self._keep = keep_partial
        self._cancel = True

    def run(self):
        jid = self.job.id
        self.event.emit(jid, "state", "analyzing")
        try:
            res = run_download(self.job, self.ff, lambda k, p: self.event.emit(jid, k, p),
                               lambda: self._cancel, lambda: self._keep)
            self.event.emit(jid, "done", res)
        except Cancelled:
            self.event.emit(jid, "cancelled", None)
        except Exception as e:
            self.event.emit(jid, "error", friendly_error(str(e)))


class DownloadManager(QObject):
    jobAdded = Signal(object)
    jobChanged = Signal(object)
    statsChanged = Signal()

    def __init__(self, settings: Settings, history: History):
        super().__init__()
        self.settings, self.history = settings, history
        self.jobs: list[Job] = []
        self.tasks: dict[str, DownloadTask] = {}

    # -- API
    def add(self, job: Job):
        self.jobs.insert(0, job)
        self.jobAdded.emit(job)
        self._pump()
        self.statsChanged.emit()

    def cancel(self, job: Job):
        t = self.tasks.get(job.id)
        if t:
            t.cancel()
        elif job.state == "queued":
            job.state = "cancelled"
            self.history.add(job)
            self.jobChanged.emit(job)
            self.statsChanged.emit()

    def retry(self, job: Job):
        if job.state in ("error", "cancelled"):
            job.reset()
            self.jobChanged.emit(job)
            self._pump()
            self.statsChanged.emit()

    def remove(self, job: Job):
        if job.id not in self.tasks and job in self.jobs:
            self.jobs.remove(job)
            self.statsChanged.emit()

    def clear_finished(self):
        gone = [j for j in self.jobs if j.state in ("done", "cancelled", "error")]
        for j in gone:
            self.jobs.remove(j)
        return gone

    def active(self):
        return [j for j in self.jobs if j.state in ("analyzing", "downloading", "converting")]

    def pending(self):
        return [j for j in self.jobs if j.state in ("queued", "analyzing", "downloading", "converting")]

    def total_speed(self):
        return sum(j.speed or 0 for j in self.jobs if j.state == "downloading")

    def shutdown(self):
        for t in list(self.tasks.values()):
            t.cancel(keep_partial=True)
        for t in list(self.tasks.values()):
            t.wait(4000)

    # -- interne
    def _limit(self):
        try:
            return max(1, int(self.settings.get("concurrent")))
        except ValueError:
            return 2

    def _pump(self):
        for j in reversed(self.jobs):  # le plus ancien d'abord
            if len(self.tasks) >= self._limit():
                break
            if j.state == "queued" and j.id not in self.tasks:
                ff = find_ffmpeg(j.ffmpeg_path)
                if not ff[0] and (j.mode == "audio" or j.embed_subs):
                    j.note = "FFmpeg introuvable : pas de conversion, flux d'origine conservé."
                j.state = "analyzing"
                t = DownloadTask(j, ff)
                t.event.connect(self._on_event)
                self.tasks[j.id] = t
                t.start()
                self.jobChanged.emit(j)

    def _job(self, jid):
        return next((j for j in self.jobs if j.id == jid), None)

    def _on_event(self, jid, kind, payload):
        j = self._job(jid)
        if not j:
            return
        if kind == "state":
            j.state = payload
        elif kind == "progress":
            j.state = "downloading"
            for k, v in payload.items():
                setattr(j, k, v)
        else:
            if kind == "done":
                j.state, j.pct = "done", 1.0
                paths = payload["paths"]
                j.size = sum(os.path.getsize(p) for p in paths if os.path.isfile(p))
                j.path = paths[0] if len(paths) == 1 else os.path.dirname(paths[0])
                if j.is_playlist or len(paths) > 1:
                    j.note = f"{len(paths)} fichiers"
                if payload["errors"] and len(paths) > 1:
                    j.note += f" · {len(payload['errors'])} en échec"
                if not j.title and payload["info"].get("title"):
                    j.title = payload["info"]["title"]
            elif kind == "cancelled":
                j.state = "cancelled"
            else:
                j.state, j.error = "error", payload
            j.speed = j.eta = None
            t = self.tasks.pop(jid, None)
            if t:
                t.wait(3000)
            self.history.add(j)
            self.jobChanged.emit(j)
            self._pump()
            self.statsChanged.emit()
            return
        self.jobChanged.emit(j)
