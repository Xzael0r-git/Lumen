"""Interface de Lumen : fenêtre, pages (Télécharger, Téléchargements, Historique, Paramètres)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication, QKeySequence, QPainter, QPixmap, QPen, QColor, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QScrollArea, QStackedWidget, QVBoxLayout,
                               QWidget)

from . import APP_NAME
from .core import (AUDIO_FMTS, AUDIO_Q, CONTAINERS, COOKIES, HEIGHTS, LOSSLESS, NAME_TPLS, DownloadManager, History,
                   InfoJob, Job, Settings, UpdateJob, find_ffmpeg, fmt_bytes, fmt_time)
from .theme import STYLE, P, base_font, make_palette, qc
from .widgets import (Button, Card, Chip, Collapsible, ElideLabel, EmptyState, Field, HLine, IconButton, NavButton,
                      ProgressBar, Segmented, Select, Thumb, Toggle, ToastHost, draw_icon, fade_in, label, make_font,
                      paint_logo, set_label_color, app_icon)

URL_RE = re.compile(r"^https?://\S+$", re.I)
W = QFont.Weight

STATES = {
    "queued": ("En attente", P.muted), "analyzing": ("Analyse", P.info), "downloading": ("Téléchargement", P.accent),
    "converting": ("Conversion", P.warn), "done": ("Terminé", P.ok), "cancelled": ("Annulé", P.muted), "error": ("Erreur", P.err),
}


# --------------------------------------------------------------------------- helpers système

def open_path(p: str) -> bool:
    if not p or not os.path.exists(p):
        return False
    return QDesktopServices.openUrl(QUrl.fromLocalFile(p))


def reveal(p: str) -> bool:
    if not p or not os.path.exists(p):
        return False
    if os.name == "nt" and os.path.isfile(p):
        subprocess.Popen(["explorer", f"/select,{os.path.normpath(p)}"])
        return True
    return open_path(p if os.path.isdir(p) else os.path.dirname(p))


def dark_titlebar(w: QWidget):
    if os.name != "nt":
        return
    try:
        import ctypes
        hwnd, dwm = int(w.winId()), ctypes.windll.dwmapi
        for attr, val in ((20, 1), (19, 1), (35, 0x161212), (36, 0xF1ECEC)):
            v = ctypes.c_int(val)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
    except Exception:
        pass


def bind(w, s: Settings, key: str):
    w.setValue(s.get(key))
    w.valueChanged.connect(lambda v: s.set(key, v))
    s.changed.connect(lambda k, v: w.setValue(v) if k == key else None)


def make_scroll(maxw=780, top=0):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QFrame.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    host = QWidget()
    hl = QHBoxLayout(host)
    hl.setContentsMargins(36, top, 36, 28)
    hl.addStretch(1)
    col = QWidget()
    col.setMaximumWidth(maxw)
    hl.addWidget(col, 10)
    hl.addStretch(1)
    cl = QVBoxLayout(col)
    cl.setContentsMargins(0, 0, 0, 0)
    cl.setSpacing(12)
    sc.setWidget(host)
    return sc, cl


def header(title, sub, *right):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 34, 0, 10)
    box = QVBoxLayout()
    box.setSpacing(4)
    box.addWidget(label(title, 24, P.text, W.Bold))
    box.addWidget(label(sub, 13, P.muted))
    lay.addLayout(box, 1)
    for r in right:
        lay.addWidget(r, 0, Qt.AlignBottom)
    return w


class Labeled(QWidget):
    def __init__(self, caption, widget):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(label(caption, 12, P.muted, W.DemiBold))
        lay.addWidget(widget)


class Notice(QWidget):
    def __init__(self, kind="err"):
        super().__init__()
        self.kind = kind
        lay = QHBoxLayout(self)
        lay.setContentsMargins(44, 12, 16, 12)
        self.lb = label("", 13, P.text, wrap=True)
        lay.addWidget(self.lb)
        self.hide()

    def show_text(self, text, kind=None):
        self.kind = kind or self.kind
        self.lb.setText(text)
        self.show()
        fade_in(self, 200)

    def paintEvent(self, e):
        col = {"err": P.err, "warn": P.warn}.get(self.kind, P.info)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(qc(col, .35), 1))
        p.setBrush(qc(col, .08))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 12, 12)
        draw_icon(p, "alert" if self.kind != "info" else "info", QRectF(16, 14, 18, 18), col, 2.0)


class ToggleRow(QWidget):
    def __init__(self, title, desc="", extra=None):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(label(title, 13, P.text, W.DemiBold))
        if desc:
            box.addWidget(label(desc, 12, P.muted, wrap=True))
        lay.addLayout(box, 1)
        if extra:
            lay.addWidget(extra)
        self.toggle = Toggle()
        lay.addWidget(self.toggle)


class Logo(QWidget):
    def __init__(self, s=30):
        super().__init__()
        self.setFixedSize(s, s)

    def paintEvent(self, e):
        p = QPainter(self)
        paint_logo(p, QRectF(self.rect()))


# --------------------------------------------------------------------------- barre latérale

class Sidebar(QWidget):
    navigate = Signal(int)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(224)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 20, 14, 14)
        lay.setSpacing(4)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        brand.setSpacing(10)
        brand.addWidget(Logo(30))
        brand.addWidget(label(APP_NAME, 17, P.text, W.Bold))
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(22)
        self.btns = []
        for i, (ic, tx) in enumerate([("download", "Télécharger"), ("list", "Téléchargements"), ("history", "Historique"),
                                      ("settings", "Paramètres")]):
            b = NavButton(ic, tx)
            b.clicked.connect(lambda _=False, i=i: self.select(i, True))
            self.btns.append(b)
            lay.addWidget(b)
        lay.addStretch(1)
        self.status = ElideLabel("Aucun téléchargement actif", 12, P.text2)
        self.ver = ElideLabel("", 11, P.muted)
        lay.addWidget(self.status)
        lay.addWidget(self.ver)
        self.btns[0].setChecked(True)

    def select(self, i, emit=False):
        for k, b in enumerate(self.btns):
            b.setChecked(k == i)
        if emit:
            self.navigate.emit(i)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(P.sidebar))
        p.fillRect(self.width() - 1, 0, 1, self.height(), QColor(P.border))


# --------------------------------------------------------------------------- Télécharger (accueil)

class ClipBanner(Card):
    use = Signal()
    dismiss = Signal()

    def __init__(self):
        super().__init__(12, "#1c1b27", "#35314d")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(46, 10, 10, 10)
        lay.setSpacing(10)
        box = QVBoxLayout()
        box.setSpacing(1)
        box.addWidget(label("Lien détecté dans le presse-papiers", 13, P.text, W.DemiBold))
        self.url = ElideLabel("", 12, P.text2)
        box.addWidget(self.url)
        lay.addLayout(box, 1)
        b = Button("Utiliser", None, "subtle", 32)
        b.clicked.connect(self.use)
        lay.addWidget(b)
        x = IconButton("x", "Ignorer", size=30)
        x.clicked.connect(self.dismiss)
        lay.addWidget(x)
        self.hide()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        draw_icon(p, "paste", QRectF(16, self.height() / 2 - 9, 18, 18), P.accent, 1.9)


class HomePage(QWidget):
    submit = Signal(object)
    toast = Signal(str, str)

    def __init__(self, s: Settings):
        super().__init__()
        self.s = s
        self._token, self._info, self._thumb, self._last_url, self._dismissed, self._busy = 0, None, None, "", "", False
        self._jobs = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc, cl = make_scroll(780, 0)
        outer.addWidget(sc)
        cl.setSpacing(14)
        cl.setContentsMargins(0, 48, 0, 0)

        cl.addWidget(label("Que souhaitez-vous télécharger ?", 28, P.text, W.Bold))
        cl.addWidget(label("Collez un lien YouTube ou n'importe quel site pris en charge par yt-dlp.", 14, P.muted, wrap=True))
        cl.addSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.url = Field("https://…", "link", 52)
        self.paste = IconButton("paste", "Coller et analyser  (Ctrl+Maj+V)", size=34)
        self.url.addTrailing(self.paste)
        self.go = Button("Analyser", "search", "primary", 46)
        row.addWidget(self.url, 1)
        row.addWidget(self.go, 0, Qt.AlignVCenter)
        cl.addLayout(row)

        self.busy_bar = ProgressBar(3)
        self.busy_bar.hide()
        cl.addWidget(self.busy_bar)
        self.banner = ClipBanner()
        cl.addWidget(self.banner)
        self.err = Notice("err")
        cl.addWidget(self.err)

        # aperçu
        self.preview = Card(14)
        pl = QHBoxLayout(self.preview)
        pl.setContentsMargins(14, 14, 16, 14)
        pl.setSpacing(16)
        self.pthumb = Thumb(184, 104, 10)
        pl.addWidget(self.pthumb, 0, Qt.AlignTop)
        pb = QVBoxLayout()
        pb.setSpacing(6)
        self.ptitle = ElideLabel("", 16, P.text, W.DemiBold, lines=2)
        self.pmeta = ElideLabel("", 13, P.text2)
        pb.addWidget(self.ptitle)
        pb.addWidget(self.pmeta)
        pb.addSpacing(4)
        self.chips = QHBoxLayout()
        self.chips.setSpacing(6)
        pb.addLayout(self.chips)
        pb.addStretch(1)
        pl.addLayout(pb, 1)
        self.preview.hide()
        cl.addWidget(self.preview)

        # options
        self.opts = Card(14)
        ol = QVBoxLayout(self.opts)
        ol.setContentsMargins(18, 16, 18, 16)
        ol.setSpacing(14)
        top = QHBoxLayout()
        self.mode = Segmented([("video", "Vidéo"), ("audio", "Audio")])
        top.addWidget(self.mode)
        top.addStretch(1)
        ol.addLayout(top)
        self.row_video, self.row_audio = QWidget(), QWidget()
        for rw, a, b in ((self.row_video, ("Qualité maximale", Select(HEIGHTS), "height"), ("Format du fichier", Select(CONTAINERS), "container")),
                         (self.row_audio, ("Format audio", Select(AUDIO_FMTS), "audio_fmt"), ("Débit", Select(AUDIO_Q), "audio_q"))):
            hl = QHBoxLayout(rw)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(14)
            for cap, sel, key in (a, b):
                bind(sel, s, key)
                hl.addWidget(Labeled(cap, sel), 1)
                setattr(self, "sel_" + key, sel)
        ol.addWidget(self.row_video)
        ol.addWidget(self.row_audio)

        self.adv = Collapsible("Options avancées")
        al = self.adv.body_layout
        dest = Field("Dossier de destination", None, 40)
        browse = IconButton("folder", "Parcourir…", size=30)
        browse.clicked.connect(self._browse)
        dest.addTrailing(browse)
        bind(dest, s, "dest_dir")
        self.name = Field("Titre d'origine", None, 40)
        r2 = QHBoxLayout()
        r2.setSpacing(14)
        r2.addWidget(Labeled("Dossier de destination", dest), 3)
        r2.addWidget(Labeled("Nom du fichier (optionnel)", self.name), 2)
        al.addLayout(r2)
        langs = Field("fr,en", None, 34)
        langs.setFixedWidth(110)
        bind(langs, s, "sub_langs")
        self.r_subs = ToggleRow("Sous-titres", "Télécharge les sous-titres disponibles (langues à droite).", langs)
        self.r_esubs = ToggleRow("Incruster les sous-titres", "Sinon, un fichier .srt est enregistré à côté.")
        self.r_thumb = ToggleRow("Intégrer la miniature", "Pochette dans le fichier (MP4, MKV, MP3, M4A, Opus, FLAC).")
        self.r_meta = ToggleRow("Intégrer les métadonnées", "Titre, auteur, chapitres.")
        self.r_pl = ToggleRow("Playlist complète", "Si un lien désigne une vidéo dans une playlist, prend toute la playlist.")
        for r, key in ((self.r_subs, "subs"), (self.r_esubs, "embed_subs"), (self.r_thumb, "embed_thumb"),
                       (self.r_meta, "embed_meta"), (self.r_pl, "playlist")):
            bind(r.toggle, s, key)
            al.addWidget(r)
        ol.addWidget(self.adv)

        foot = QHBoxLayout()
        foot.setSpacing(14)
        self.summary = ElideLabel("", 12, P.muted)
        foot.addWidget(self.summary, 1)
        self.dl = Button("Télécharger", "download", "primary", 44)
        foot.addWidget(self.dl)
        ol.addLayout(foot)
        self.opts.hide()
        cl.addWidget(self.opts)

        self.empty = EmptyState("link", "Collez un lien pour commencer",
                                "Lumen reconnaît la vidéo, la playlist et les qualités disponibles, puis vous laisse choisir.")
        cl.addWidget(self.empty)
        cl.addStretch(1)

        bind(self.mode, s, "mode")
        self.mode.valueChanged.connect(self._refresh)
        self.sel_audio_fmt.valueChanged.connect(self._refresh)
        for k in ("height", "container", "audio_fmt", "audio_q", "dest_dir"):
            s.changed.connect(lambda key, _v, k=k: self._refresh() if key == k else None)
        self._timer = QTimer(self, singleShot=True, interval=550)
        self._timer.timeout.connect(self._auto)
        self.url.textChanged.connect(self._on_text)
        self.url.edit.returnPressed.connect(lambda: self.analyze(self.url.value().strip()))
        self.go.clicked.connect(lambda: self.analyze(self.url.value().strip()))
        self.paste.clicked.connect(self.paste_analyze)
        self.dl.clicked.connect(self.start_download)
        self.banner.use.connect(self._use_clip)
        self.banner.dismiss.connect(self._dismiss_clip)
        QGuiApplication.clipboard().dataChanged.connect(self.check_clipboard)
        self._refresh()

    # -- état de l'affichage
    def _refresh(self, *_):
        s, video = self.s, self.s.get("mode") == "video"
        self.row_video.setVisible(video)
        self.row_audio.setVisible(not video)
        self.sel_audio_q.setEnabled(s.get("audio_fmt") not in LOSSLESS)
        self.r_subs.setVisible(video)
        self.r_esubs.setVisible(video)
        if self._info:
            j = self._make_job()
            tail = "dossier de playlist" if j.is_playlist else os.path.basename(j.dest.rstrip("/\\")) or j.dest
            self.summary.setText(f"{j.label}  →  {tail}")
            self.summary.setToolTip(j.dest)

    def _show_result(self, on):
        for w in (self.preview, self.opts):
            if on and not w.isVisible():
                w.show()
                fade_in(w, 260)
            elif not on:
                w.hide()
        self.empty.setVisible(not on and not self._busy and not self.err.isVisible())

    def _set_busy(self, on):
        self._busy = on
        self.busy_bar.setVisible(on)
        self.busy_bar.setIndeterminate(on)
        self.go.setEnabled(not on)

    def reset(self):
        self._token += 1
        self._info = self._thumb = None
        self._last_url = ""
        self.url.setValue("")
        self.name.setValue("")
        self.err.hide()
        self._set_busy(False)
        self._show_result(False)
        self.check_clipboard()

    def focus_url(self):
        self.url.edit.setFocus()
        self.url.edit.selectAll()

    # -- presse-papiers
    def check_clipboard(self):
        t = QGuiApplication.clipboard().text().strip()
        ok = (self.s.get("clipboard") and not self._info and not self._busy and URL_RE.match(t) and len(t) < 600
              and t not in (self.url.value().strip(), self._dismissed))
        if ok and not (self.banner.isVisible() and self.banner.url.text() == t):
            self.banner.url.setText(t)
            was = self.banner.isVisible()
            self.banner.show()
            if not was:
                fade_in(self.banner, 220)
        elif not ok:
            self.banner.hide()

    def _use_clip(self):
        t = self.banner.url.text()
        self.banner.hide()
        self.url.setValue(t)
        self.analyze(t)

    def _dismiss_clip(self):
        self._dismissed = self.banner.url.text()
        self.banner.hide()

    def paste_analyze(self):
        t = QGuiApplication.clipboard().text().strip()
        if URL_RE.match(t):
            self.url.setValue(t)
            self.analyze(t)
        else:
            self.toast.emit("Aucun lien dans le presse-papiers.", "warn")

    # -- analyse
    def _on_text(self, t):
        t = t.strip()
        if not t:
            if self._info or self.err.isVisible():
                self.reset()
            return
        if URL_RE.match(t) and t != self._last_url:
            self._timer.start()

    def _auto(self):
        t = self.url.value().strip()
        if URL_RE.match(t) and t != self._last_url:
            self.analyze(t)

    def analyze(self, url):
        if not url:
            return
        if not URL_RE.match(url):
            self.err.show_text("Ce n'est pas un lien valide : il doit commencer par http:// ou https://.")
            return
        self._timer.stop()
        self._token += 1
        self._last_url, self._info = url, None
        self.banner.hide()
        self.err.hide()
        self._show_result(False)
        self.empty.hide()
        self._set_busy(True)
        job = InfoJob(self._token, url, self.s.get("cookies"), self.s.get("playlist"))
        job.sig.done.connect(self._on_info)
        job.sig.failed.connect(self._on_fail)
        self._jobs[self._token] = job
        QThreadPool.globalInstance().start(job)

    def _on_fail(self, tok, msg):
        self._jobs.pop(tok, None)
        if tok != self._token:
            return
        self._set_busy(False)
        self.err.show_text(msg)

    def _on_info(self, tok, info, thumb):
        self._jobs.pop(tok, None)
        if tok != self._token:
            return
        self._set_busy(False)
        self._info, self._thumb = info, thumb
        pm = QPixmap()
        if thumb:
            pm.loadFromData(thumb)
        self.pthumb.setImage(pm)
        self.pthumb.setBadge(fmt_time(info["duration"]) if info["duration"] else "")
        self.ptitle.setText(info["title"])
        self.ptitle.setToolTip(info["title"])
        self.pmeta.setText(info["uploader"] or info["site"])
        while self.chips.count():
            it = self.chips.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if info["is_playlist"]:
            n = info["n_items"]
            self.chips.addWidget(Chip(f"Playlist · {n} élément{'s' if n > 1 else ''}", P.accent))
        if info["max_height"]:
            self.chips.addWidget(Chip(f"Jusqu'à {info['max_height']}p", P.ok))
        if info["site"]:
            self.chips.addWidget(Chip(info["site"], P.text2))
        self.chips.addStretch(1)
        self._refresh()
        self._show_result(True)

    # -- lancement
    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier de destination", self.s.get("dest_dir"))
        if d:
            self.s.set("dest_dir", d)

    def _make_job(self) -> Job:
        s, i = self.s, self._info
        return Job(url=i["url"], title=i["title"], uploader=i["uploader"], duration=i["duration"], thumb=self._thumb,
                   mode=s.get("mode"), height=s.get("height"), container=s.get("container"), audio_fmt=s.get("audio_fmt"),
                   audio_q=s.get("audio_q"), subs=s.get("subs"), sub_langs=s.get("sub_langs"), embed_subs=s.get("embed_subs"),
                   embed_thumb=s.get("embed_thumb"), embed_meta=s.get("embed_meta"), dest=s.get("dest_dir"),
                   name=self.name.value().strip(), template=s.get("name_tpl"), is_playlist=i["is_playlist"],
                   n_items=i["n_items"], cookies=s.get("cookies"), ffmpeg_path=s.get("ffmpeg_path"))

    def start_download(self):
        if not self._info:
            return
        job = self._make_job()
        if not job.dest:
            self.toast.emit("Choisissez un dossier de destination.", "warn")
            return
        self.submit.emit(job)
        self.reset()


# --------------------------------------------------------------------------- listes

class ListPage(QWidget):
    toast = Signal(str, str)

    def __init__(self, title, sub, empty, *right):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc, cl = make_scroll(980)
        outer.addWidget(sc)
        cl.addWidget(header(title, sub, *right))
        self.lay = QVBoxLayout()
        self.lay.setSpacing(10)
        cl.addLayout(self.lay)
        self.empty = empty
        cl.addWidget(empty)
        cl.addStretch(1)

    def count(self):
        return self.lay.count()

    def update_empty(self):
        self.empty.setVisible(self.count() == 0)


class DownloadItem(Card):
    cancel, retry, openFile, openFolder, remove = (Signal(object) for _ in range(5))

    def __init__(self, job: Job):
        super().__init__(14)
        self.job = job
        self.setFixedHeight(100)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 14, 12, 14)
        lay.setSpacing(14)
        self.thumb = Thumb(128, 72, 9)
        self.thumb.setKind(job.mode)
        if job.thumb:
            pm = QPixmap()
            pm.loadFromData(job.thumb)
            self.thumb.setImage(pm)
        if job.duration:
            self.thumb.setBadge(fmt_time(job.duration))
        lay.addWidget(self.thumb)
        box = QVBoxLayout()
        box.setSpacing(3)
        self.title = ElideLabel("", 14, P.text, W.DemiBold)
        self.meta = ElideLabel("", 12, P.muted)
        self.bar = ProgressBar(6)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.chip = Chip("", P.muted)
        self.detail = ElideLabel("", 12, P.text2)
        row.addWidget(self.chip)
        row.addWidget(self.detail, 1)
        box.addStretch(1)
        box.addWidget(self.title)
        box.addWidget(self.meta)
        box.addSpacing(3)
        box.addWidget(self.bar)
        box.addSpacing(1)
        box.addLayout(row)
        box.addStretch(1)
        lay.addLayout(box, 1)
        self.b_cancel = IconButton("x", "Annuler")
        self.b_retry = IconButton("retry", "Réessayer")
        self.b_open = IconButton("play", "Ouvrir le fichier")
        self.b_folder = IconButton("folder", "Ouvrir le dossier")
        self.b_remove = IconButton("trash", "Retirer de la liste")
        for b, sig in ((self.b_cancel, self.cancel), (self.b_retry, self.retry), (self.b_open, self.openFile),
                       (self.b_folder, self.openFolder), (self.b_remove, self.remove)):
            b.clicked.connect(lambda _=False, sig=sig: sig.emit(self.job))
            lay.addWidget(b, 0, Qt.AlignVCenter)
        self.refresh()

    def refresh(self):
        j, st = self.job, self.job.state
        txt, col = STATES[st]
        self.chip.set(txt, col)
        self.title.setText(j.title or j.url)
        self.title.setToolTip(j.title or j.url)
        bits = [j.uploader, j.label] + ([f"{j.n_items} éléments"] if j.is_playlist and j.n_items else [])
        self.meta.setText("  ·  ".join(b for b in bits if b))
        self.bar.setIndeterminate(st in ("analyzing", "converting"))
        self.bar.setColor({"done": P.ok, "error": P.err, "cancelled": P.muted, "converting": P.warn}.get(st, P.accent))
        self.bar.setValue(1.0 if st == "done" else (0.0 if st == "queued" else j.pct))
        if st == "downloading":
            parts = ([f"{j.pl_index}/{j.pl_total}"] if j.pl_total else []) + [f"{j.pct * 100:.0f} %"]
            if j.speed:
                parts.append(f"{fmt_bytes(j.speed)}/s")
            if j.total:
                parts.append(f"{fmt_bytes(j.downloaded)} / {fmt_bytes(j.total)}")
            elif j.downloaded:
                parts.append(fmt_bytes(j.downloaded))
            if j.eta is not None:
                parts.append(f"reste {fmt_time(j.eta)}")
            d = "  ·  ".join(parts)
        elif st == "done":
            d = "  ·  ".join(x for x in (fmt_bytes(j.size), j.note, os.path.basename(j.path)) if x)
        elif st == "error":
            d = j.error
        else:
            d = {"queued": "En attente d'un créneau libre", "cancelled": "Téléchargement annulé",
                 "converting": "Conversion et finalisation…"}.get(st, j.note or "Préparation du téléchargement…")
        self.detail.setText(d)
        self.detail.setColor(P.err if st == "error" else P.text2)
        self.detail.setToolTip(d if st == "error" else "")
        active, fin = st in ("queued", "analyzing", "downloading", "converting"), st in ("done", "error", "cancelled")
        self.b_cancel.setVisible(active)
        self.b_retry.setVisible(st in ("error", "cancelled"))
        self.b_open.setVisible(st == "done")
        self.b_folder.setVisible(st == "done")
        self.b_remove.setVisible(fin)


class DownloadsPage(ListPage):
    def __init__(self, mgr: DownloadManager):
        self.mgr = mgr
        clear = Button("Effacer les terminés", "trash", "ghost", 34)
        super().__init__("Téléchargements", "Files d'attente en cours et terminées de cette session.",
                         EmptyState("download", "Aucun téléchargement", "Vos téléchargements apparaîtront ici avec leur progression."),
                         clear)
        self.items: dict[str, DownloadItem] = {}
        clear.clicked.connect(self.clear_done)
        mgr.jobAdded.connect(self.add)
        mgr.jobChanged.connect(lambda j: self.items[j.id].refresh() if j.id in self.items else None)
        self.update_empty()

    def add(self, job):
        it = DownloadItem(job)
        it.cancel.connect(self.mgr.cancel)
        it.retry.connect(self.mgr.retry)
        it.openFile.connect(lambda j: self._open(j, False))
        it.openFolder.connect(lambda j: self._open(j, True))
        it.remove.connect(self._remove)
        self.items[job.id] = it
        self.lay.insertWidget(0, it)
        fade_in(it, 240)
        self.update_empty()

    def _open(self, j, folder):
        if not (reveal(j.path) if folder else open_path(j.path)):
            self.toast.emit("Fichier introuvable : il a été déplacé ou supprimé.", "warn")

    def _remove(self, job):
        self.mgr.remove(job)
        it = self.items.pop(job.id, None)
        if it:
            it.deleteLater()
        QTimer.singleShot(0, self.update_empty)

    def clear_done(self):
        for j in self.mgr.clear_finished():
            it = self.items.pop(j.id, None)
            if it:
                it.deleteLater()
        QTimer.singleShot(0, self.update_empty)

    def count(self):
        return len(self.items)


class HistoryRow(Card):
    openFile, openFolder, again, delete = (Signal(object) for _ in range(4))

    def __init__(self, r):
        super().__init__(14)
        self.r = r
        self.setFixedHeight(76)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 12, 10)
        lay.setSpacing(14)
        t = Thumb(52, 52, 12)
        t.setKind(r["mode"])
        lay.addWidget(t)
        box = QVBoxLayout()
        box.setSpacing(3)
        title = ElideLabel(r["title"] or r["url"], 14, P.text, W.DemiBold)
        title.setToolTip(r["url"])
        when = time.strftime("%d/%m/%Y %H:%M", time.localtime(r["ts"]))
        bits = [r["uploader"], r["fmt"], fmt_bytes(r["size"]) if r["size"] else "", when]
        box.addStretch(1)
        box.addWidget(title)
        box.addWidget(ElideLabel("  ·  ".join(b for b in bits if b), 12, P.muted))
        box.addStretch(1)
        lay.addLayout(box, 1)
        txt, col = STATES.get(r["status"], STATES["error"])
        lay.addWidget(Chip(txt, col), 0, Qt.AlignVCenter)
        ok = r["status"] == "done"
        for ic, tip, sig, show in (("play", "Ouvrir le fichier", self.openFile, ok), ("folder", "Ouvrir le dossier", self.openFolder, ok),
                                   ("retry", "Télécharger à nouveau", self.again, True), ("trash", "Supprimer de l'historique", self.delete, True)):
            b = IconButton(ic, tip)
            b.setVisible(show)
            b.clicked.connect(lambda _=False, sig=sig: sig.emit(self.r))
            lay.addWidget(b)


class HistoryPage(ListPage):
    redownload = Signal(str)

    def __init__(self, hist: History):
        self.h = hist
        self.q = Field("Rechercher…", "search", 38)
        self.q.setFixedWidth(240)
        self.clear = Button("Vider", "trash", "danger", 34)
        super().__init__("Historique", "Tout ce que vous avez téléchargé, conservé entre les sessions.",
                         EmptyState("history", "Historique vide", "Les téléchargements terminés, annulés ou en erreur seront listés ici."),
                         self.q, self.clear)
        self._t = QTimer(self, singleShot=True, interval=200)
        self._t.timeout.connect(self.refresh)
        self.q.textChanged.connect(lambda _: self._t.start())
        self._arm = QTimer(self, singleShot=True, interval=3000)
        self._arm.timeout.connect(lambda: self.clear.setText("Vider"))
        self.clear.clicked.connect(self._clear)

    def showEvent(self, e):
        self.refresh()

    def _clear(self):
        if self._arm.isActive():
            self._arm.stop()
            self.h.clear()
            self.clear.setText("Vider")
            self.refresh()
        else:
            self.clear.setText("Confirmer ?")
            self._arm.start()

    def refresh(self):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        rows = self.h.list(self.q.value())
        for r in rows:
            w = HistoryRow(r)
            w.openFile.connect(lambda r: self._open(r["path"], False))
            w.openFolder.connect(lambda r: self._open(r["path"], True))
            w.again.connect(lambda r: self.redownload.emit(r["url"]))
            w.delete.connect(lambda r, w=w: (self.h.delete(r["id"]), w.deleteLater(), QTimer.singleShot(0, self._chk)))
            self.lay.addWidget(w)
        self.empty.setVisible(not rows)

    def _chk(self):
        self.empty.setVisible(self.lay.count() == 0 or all(self.lay.itemAt(i).widget() is None or self.lay.itemAt(i).widget().isHidden()
                                                           for i in range(self.lay.count())))

    def _open(self, path, folder):
        if not (reveal(path) if folder else open_path(path)):
            self.toast.emit("Fichier introuvable : il a été déplacé ou supprimé.", "warn")


# --------------------------------------------------------------------------- Paramètres

class SettingsPage(QWidget):
    toast = Signal(str, str)

    def __init__(self, s: Settings):
        super().__init__()
        self.s = s
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc, cl = make_scroll(780)
        outer.addWidget(sc)
        cl.setSpacing(16)
        cl.addWidget(header("Paramètres", "Vos préférences sont enregistrées automatiquement."))

        def section(title, rows):
            c = Card(14)
            v = QVBoxLayout(c)
            v.setContentsMargins(20, 16, 20, 16)
            v.setSpacing(14)
            v.addWidget(label(title.upper(), 11, P.accent, W.Bold))
            for i, r in enumerate(rows):
                if i:
                    v.addWidget(HLine())
                v.addWidget(r)
            cl.addWidget(c)

        def row(title, desc, ctl, w=230):
            r = QWidget()
            h = QHBoxLayout(r)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(16)
            b = QVBoxLayout()
            b.setSpacing(2)
            b.addWidget(label(title, 13, P.text, W.DemiBold))
            if desc:
                b.addWidget(label(desc, 12, P.muted, wrap=True))
            h.addLayout(b, 1)
            if w:
                ctl.setFixedWidth(w)
            h.addWidget(ctl, 0, Qt.AlignVCenter)
            return r

        def sel(items, key):
            x = Select(items)
            bind(x, s, key)
            return x

        dest = Field("Dossier", None, 38)
        br = IconButton("folder", "Parcourir…", size=30)
        br.clicked.connect(self._browse)
        dest.addTrailing(br)
        bind(dest, s, "dest_dir")
        conc = Segmented([(str(i), str(i)) for i in range(1, 5)])
        bind(conc, s, "concurrent")
        section("Téléchargement", [
            row("Dossier par défaut", "Où enregistrer vos fichiers.", dest, 330),
            row("Modèle de nom de fichier", "Utilisé quand aucun nom n'est saisi.", sel(NAME_TPLS, "name_tpl")),
            row("Téléchargements simultanés", "Plus = plus rapide, mais plus de charge réseau.", conc, 0),
        ])
        section("Formats par défaut", [
            row("Qualité vidéo maximale", "", sel(HEIGHTS, "height")), row("Conteneur vidéo", "", sel(CONTAINERS, "container")),
            row("Format audio", "", sel(AUDIO_FMTS, "audio_fmt")), row("Débit audio", "Ignoré pour FLAC et WAV.", sel(AUDIO_Q, "audio_q")),
        ])
        tg = []
        for title, desc, key in (("Sous-titres", "Télécharge les sous-titres disponibles.", "subs"),
                                 ("Incruster les sous-titres", "Sinon, un fichier .srt est créé à côté de la vidéo.", "embed_subs"),
                                 ("Intégrer la miniature", "Pochette dans le fichier lorsque le format le permet.", "embed_thumb"),
                                 ("Intégrer les métadonnées", "Titre, auteur et chapitres.", "embed_meta"),
                                 ("Playlist complète", "Prend toute la playlist si un lien vidéo en fait partie.", "playlist")):
            r = ToggleRow(title, desc)
            bind(r.toggle, s, key)
            tg.append(r)
        langs = Field("fr,en", None, 38)
        bind(langs, s, "sub_langs")
        tg.insert(1, row("Langues des sous-titres", "Codes séparés par des virgules.", langs, 160))
        section("Sous-titres, métadonnées et playlists", tg)

        r = ToggleRow("Détection du presse-papiers", "Propose discrètement un lien copié, sans jamais l'ouvrir de force.")
        bind(r.toggle, s, "clipboard")
        section("Comportement", [r, row("Cookies du navigateur", "Pour les vidéos privées ou soumises à une restriction d'âge.", sel(COOKIES, "cookies"))])

        ffp = Field("Dossier FFmpeg (optionnel)", None, 38)
        bind(ffp, s, "ffmpeg_path")
        self.ff_chip = Chip("…", P.muted)
        self.ff_desc = label("", 12, P.muted, wrap=True)
        fr = QWidget()
        fh = QHBoxLayout(fr)
        fh.setContentsMargins(0, 0, 0, 0)
        fb = QVBoxLayout()
        fb.setSpacing(2)
        tl = QHBoxLayout()
        tl.setSpacing(10)
        tl.addWidget(label("FFmpeg", 13, P.text, W.DemiBold))
        tl.addWidget(self.ff_chip)
        tl.addStretch(1)
        fb.addLayout(tl)
        fb.addWidget(self.ff_desc)
        fh.addLayout(fb, 1)
        ffp.setFixedWidth(260)
        fh.addWidget(ffp, 0, Qt.AlignVCenter)
        s.changed.connect(lambda k, v: self.check_ffmpeg() if k == "ffmpeg_path" else None)
        import yt_dlp
        self.ytv = label(f"Version installée : {yt_dlp.version.__version__}", 12, P.muted)
        self.upd = Button("Mettre à jour", "retry", "ghost", 34)
        self.upd.clicked.connect(self._update)
        ur = QWidget()
        uh = QHBoxLayout(ur)
        uh.setContentsMargins(0, 0, 0, 0)
        ub = QVBoxLayout()
        ub.setSpacing(2)
        ub.addWidget(label("yt-dlp", 13, P.text, W.DemiBold))
        ub.addWidget(self.ytv)
        uh.addLayout(ub, 1)
        uh.addWidget(self.upd)
        section("Outils", [fr, ur])

        sh = [("Ctrl + L", "Aller au champ du lien"), ("Ctrl + Maj + V", "Coller et analyser le presse-papiers"),
              ("Ctrl + Entrée", "Lancer le téléchargement"), ("Ctrl + 1 … 4", "Changer de page"),
              ("Ctrl + O", "Ouvrir le dossier de destination"), ("Échap", "Effacer le lien en cours")]
        rows = []
        for k, d in sh:
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(label(d, 13, P.text2), 1)
            h.addWidget(Chip(k, P.accent))
            rows.append(w)
        section("Raccourcis clavier", rows)
        cl.addStretch(1)
        self.check_ffmpeg()

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier par défaut", self.s.get("dest_dir"))
        if d:
            self.s.set("dest_dir", d)

    def check_ffmpeg(self):
        ok, loc = find_ffmpeg(self.s.get("ffmpeg_path"))
        self.ff_chip.set("Détecté" if ok else "Introuvable", P.ok if ok else P.err)
        self.ff_desc.setText((loc or "Disponible dans le PATH.") if ok else
                             "Requis pour fusionner les flux, convertir l'audio et intégrer sous-titres/miniatures. "
                             "Installez-le avec : winget install Gyan.FFmpeg")
        return ok

    def _update(self):
        self.upd.setEnabled(False)
        self.upd.setText("Mise à jour…")
        j = UpdateJob()
        j.sig.done.connect(self._updated)
        self._uj = j
        QThreadPool.globalInstance().start(j)

    def _updated(self, ok, msg):
        self.upd.setEnabled(True)
        self.upd.setText("Mettre à jour")
        self.toast.emit("yt-dlp mis à jour : redémarrez Lumen pour l'utiliser." if ok else f"Échec de la mise à jour : {msg[:120]}",
                        "ok" if ok else "err")


# --------------------------------------------------------------------------- fenêtre principale

class MainWindow(QWidget):
    def __init__(self, s: Settings, hist: History, mgr: DownloadManager):
        super().__init__()
        self.s, self.mgr = s, mgr
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1200, 780)
        self.setMinimumSize(920, 640)
        self.setAutoFillBackground(True)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.side = Sidebar()
        import yt_dlp
        self.side.ver.setText(f"yt-dlp {yt_dlp.version.__version__}")
        self.stack = QStackedWidget()
        self.home = HomePage(s)
        self.downloads = DownloadsPage(mgr)
        self.history = HistoryPage(hist)
        self.settings_page = SettingsPage(s)
        for p in (self.home, self.downloads, self.history, self.settings_page):
            self.stack.addWidget(p)
        root.addWidget(self.side)
        root.addWidget(self.stack, 1)
        self.toasts = ToastHost(self)
        self.toasts.raise_()

        self.side.navigate.connect(self.go)
        for p in (self.home, self.downloads, self.history, self.settings_page):
            p.toast.connect(self.toasts.show_toast)
        self.home.submit.connect(self._submit)
        self.history.redownload.connect(self._again)
        mgr.jobChanged.connect(self._job_changed)
        mgr.statsChanged.connect(self._stats)
        self._seen: dict[str, str] = {}
        t = QTimer(self, interval=1000)
        t.timeout.connect(self._stats)
        t.start()

        for key, fn in (("Ctrl+L", lambda: (self.go(0), self.home.focus_url())), ("Ctrl+Shift+V", lambda: (self.go(0), self.home.paste_analyze())),
                        ("Ctrl+Return", lambda: self.home.start_download() if self.stack.currentIndex() == 0 else None),
                        ("Ctrl+Enter", lambda: self.home.start_download() if self.stack.currentIndex() == 0 else None),
                        ("Ctrl+O", lambda: reveal(self.s.get("dest_dir"))), ("Ctrl+,", lambda: self.go(3)),
                        ("Esc", lambda: self.home.reset() if self.stack.currentIndex() == 0 and self.home.url.value() else None)):
            QShortcut(QKeySequence(key), self, activated=fn)
        for i in range(4):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda i=i: self.go(i))
        QTimer.singleShot(500, self._startup)

    def _startup(self):
        self.home.check_clipboard()
        if not find_ffmpeg(self.s.get("ffmpeg_path"))[0]:
            self.toasts.show_toast("FFmpeg est introuvable : conversions et fusion HD limitées. Voir Paramètres › Outils.", "warn", 7000)

    def go(self, i):
        if self.stack.currentIndex() != i:
            self.stack.setCurrentIndex(i)
            fade_in(self.stack.currentWidget(), 180)
        self.side.select(i)
        if i == 0:
            self.home.check_clipboard()

    def _submit(self, job):
        self.mgr.add(job)
        self.toasts.show_toast("Ajouté aux téléchargements.", "ok", 2400)

    def _again(self, url):
        self.go(0)
        self.home.url.setValue(url)
        self.home.analyze(url)

    def _job_changed(self, j: Job):
        prev = self._seen.get(j.id)
        self._seen[j.id] = j.state
        if prev != j.state and j.state in ("done", "error"):
            name = (j.title or j.url)[:60]
            self.toasts.show_toast(f"Terminé · {name}" if j.state == "done" else f"Échec · {name}\n{j.error}", "ok" if j.state == "done" else "err", 4500)
            if not self.isActiveWindow():
                QApplication.alert(self, 0)

    def _stats(self):
        pend, act = self.mgr.pending(), self.mgr.active()
        self.side.btns[1].setBadge(len(pend))
        if act:
            sp = self.mgr.total_speed()
            self.side.status.setText(f"{len(act)} actif{'s' if len(act) > 1 else ''}" + (f"  ·  {fmt_bytes(sp)}/s" if sp else ""))
            set_label_color(self.side.status, P.accent)
            self.side.status.setColor(P.accent)
        else:
            self.side.status.setText("Aucun téléchargement actif" if not pend else f"{len(pend)} en attente")
            self.side.status.setColor(P.text2)

    def resizeEvent(self, e):
        self.toasts.setGeometry(self.rect())

    def showEvent(self, e):
        dark_titlebar(self)

    def changeEvent(self, e):
        if e.type() == QEvent.ActivationChange and self.isActiveWindow() and self.stack.currentIndex() == 0:
            self.home.check_clipboard()

    def closeEvent(self, e):
        self.mgr.shutdown()
        super().closeEvent(e)


def run():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Lumen.YtDlpStudio")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setFont(base_font(13))
    app.setPalette(make_palette())
    app.setStyleSheet(STYLE)
    s, h = Settings(), History()
    mgr = DownloadManager(s, h)
    w = MainWindow(s, h, mgr)
    w.show()
    code = app.exec()
    sys.exit(code)
