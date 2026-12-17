"""Analyse d'un média : est-il prêt pour un logiciel de montage ?

Module pur : ni Qt, ni FFmpeg. Il ne lance rien, il interprète un dict déjà obtenu par
`ffprobe -show_format -show_streams -of json` (l'appel à ffprobe vit dans runner.py).

Les critères sont volontairement prudents : est « sûr » ce qui est H.264 8 bits 4:2:0 + AAC/MP3/PCM dans un
conteneur MP4/MOV, à cadence constante. Tout le reste est signalé, avec une raison lisible (en français).
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Iterable

# --- voies de traitement (valeur de MediaInfo.route)
READY = "ready"            # rien à faire
REMUX = "remux"            # même flux, nouveau conteneur MP4 (sans ré-encodage)
COPY_VIDEO = "copy_video"  # vidéo copiée telle quelle, audio converti en AAC
TRANSCODE = "transcode"    # ré-encodage complet (H.264/AAC, cadence constante)
AUDIO = "audio"            # fichier audio seul
UNSUPPORTED = "unsupported"

# --- état de la cadence (valeur de MediaInfo.vfr)
CFR, VFR, UNKNOWN = "cfr", "vfr", "unknown"  # "cfr" = aucun signe de VFR (pas une preuve), voir vfr_checked

SAFE_VIDEO_CODEC = "h264"
SAFE_PIX_FMT = "yuv420p"          # 8 bits 4:2:0 ; yuvj420p, 4:2:2, 10 bits... : ré-encodage par prudence
SAFE_AUDIO = {"aac", "mp3"}
SAFE_PCM = {"pcm_s16le", "pcm_s24le"}  # acceptés seulement s'ils sont déjà dans un conteneur MOV/MP4
MAX_PLAUSIBLE_FPS = 250           # au-delà, r_frame_rate est un artefact de base de temps (ex. 90000/1)
RATE_TOL = 0.02                   # écart relatif r_frame_rate / avg_frame_rate au-delà duquel on suspecte du VFR
PTS_TOL = 0.15                    # écart relatif d'un intervalle à la médiane (absorbe l'arrondi à la ms du MKV)
PTS_OUTLIERS = 0.01               # part d'intervalles hors tolérance à partir de laquelle on conclut au VFR
PTS_MIN_POINTS = 8


@dataclass(frozen=True)
class MediaInfo:
    kind: str                 # "video" | "audio" | "unknown"
    route: str
    reasons: tuple            # raisons lisibles (français) : pourquoi cette voie
    container: str = ""       # "mov" (famille MP4/MOV/M4A), "matroska" (MKV ou WebM), sinon 1er nom ffprobe
    vcodec: str = ""
    pix_fmt: str = ""
    width: int = 0
    height: int = 0
    fps: float | None = None
    vfr: str = UNKNOWN
    vfr_checked: bool = False  # True si la cadence vient des horodatages réels, False si seulement des métadonnées
    acodec: str = ""
    n_audio: int = 0
    sample_rate: int = 0
    channels: int = 0
    duration: float | None = None
    size: int = 0

    @property
    def has_audio(self) -> bool:
        return self.n_audio > 0


# --------------------------------------------------------------------------- lecture tolérante du JSON

def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _int(x) -> int:
    v = _num(x)
    return int(v) if v is not None else 0


def parse_rate(s) -> float | None:
    """'30000/1001' -> 29.97 ; None pour '0/0', 'N/A', valeur absente ou négative."""
    num, _, den = str(s if s is not None else "").partition("/")
    n, d = _num(num), (_num(den) if den else 1.0)
    if n is None or d is None or n <= 0 or d <= 0:
        return None
    return n / d


def vfr_from_rates(r_frame_rate, avg_frame_rate) -> str:
    """Cadence d'après les métadonnées ffprobe seules : rapide mais indicatif (r_frame_rate est la cadence « de base »,
    avg_frame_rate la moyenne réelle ; un écart net trahit du VFR). UNKNOWN si les valeurs sont absentes ou absurdes."""
    r, a = parse_rate(r_frame_rate), parse_rate(avg_frame_rate)
    if r is None or a is None or r > MAX_PLAUSIBLE_FPS or a > MAX_PLAUSIBLE_FPS:
        return UNKNOWN
    return VFR if abs(r - a) / r > RATE_TOL else CFR


def vfr_from_pts(pts: Iterable) -> str:
    """Cadence d'après les horodatages réels des images (secondes, dans n'importe quel ordre) : plus fiable que les
    métadonnées. UNKNOWN s'il y a trop peu de points."""
    vals = sorted({v for v in (_num(p) for p in pts) if v is not None})
    if len(vals) < PTS_MIN_POINTS:
        return UNKNOWN
    gaps = [b - a for a, b in zip(vals, vals[1:])]
    med = statistics.median(gaps)
    if med <= 0:
        return UNKNOWN
    out = sum(1 for g in gaps if abs(g - med) / med > PTS_TOL)
    return VFR if out / len(gaps) >= PTS_OUTLIERS else CFR


def _container(fmt: dict) -> str:
    toks = [t.strip() for t in str(fmt.get("format_name") or "").lower().split(",") if t.strip()]
    if "mov" in toks:
        return "mov"
    if "matroska" in toks:
        return "matroska"
    return toks[0] if toks else ""


def _attached_pic(s: dict) -> bool:
    disp = s.get("disposition")
    return isinstance(disp, dict) and disp.get("attached_pic") in (1, "1", True)


# --------------------------------------------------------------------------- classification

def classify_media(probe, vfr: str | None = None) -> MediaInfo:
    """Interprète la sortie JSON de ffprobe. Ne lève jamais d'exception : une entrée inexploitable donne
    route=UNSUPPORTED. `vfr` ("cfr"/"vfr") permet de fournir une cadence mesurée sur les horodatages (vfr_from_pts)."""
    probe = probe if isinstance(probe, dict) else {}
    fmt = probe.get("format") if isinstance(probe.get("format"), dict) else {}
    streams = [s for s in (probe.get("streams") or []) if isinstance(s, dict)]
    videos = [s for s in streams if s.get("codec_type") == "video" and not _attached_pic(s)]  # pochette MP3/M4A ignorée
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    container = _container(fmt)
    duration = _num(fmt.get("duration"))
    if duration is None and streams:
        duration = _num(streams[0].get("duration"))
    common = dict(container=container, duration=duration, size=_int(fmt.get("size")))
    a = audios[0] if audios else {}
    acodec = str(a.get("codec_name") or "").lower()
    audio = dict(acodec=acodec, n_audio=len(audios), sample_rate=_int(a.get("sample_rate")), channels=_int(a.get("channels")))

    if not videos and not audios:
        return MediaInfo("unknown", UNSUPPORTED, ("Aucun flux audio ou vidéo exploitable dans ce fichier.",), **common)
    if not videos:
        return MediaInfo("audio", AUDIO, ("Fichier audio seul.",), **common, **audio)

    v = videos[0]
    vcodec, pix_fmt = str(v.get("codec_name") or "").lower(), str(v.get("pix_fmt") or "").lower()
    if vfr in (CFR, VFR):
        cadence, checked = vfr, True
    else:
        cadence, checked = vfr_from_rates(v.get("r_frame_rate"), v.get("avg_frame_rate")), False
    fps = parse_rate(v.get("avg_frame_rate")) or parse_rate(v.get("r_frame_rate"))
    if fps is not None and fps > MAX_PLAUSIBLE_FPS:
        fps = None

    problems: list[str] = []
    video_ok = vcodec == SAFE_VIDEO_CODEC and pix_fmt == SAFE_PIX_FMT
    if vcodec != SAFE_VIDEO_CODEC:
        problems.append(f"Vidéo {vcodec.upper() or 'inconnue'} : ré-encodage en H.264 prévu.")
    elif pix_fmt != SAFE_PIX_FMT:
        problems.append(f"H.264 en {pix_fmt or 'format inconnu'} (pas du 8 bits 4:2:0) : ré-encodage prévu par prudence.")
    if cadence == VFR:
        problems.append("Cadence variable (VFR) détectée : ré-encodage en fréquence constante prévu.")
    audio_ok = (not audios) or acodec in SAFE_AUDIO or (acodec in SAFE_PCM and container == "mov")
    if not audio_ok:
        problems.append(f"Audio {acodec.upper() or 'inconnu'} : conversion en AAC prévue.")
    if container != "mov":
        problems.append(f"Conteneur {container or 'inconnu'} : emballage en MP4 prévu.")

    if not video_ok or cadence == VFR:
        route = TRANSCODE
    elif not audio_ok:
        route = COPY_VIDEO
    elif container != "mov":
        route = REMUX
    else:
        route = READY
    if not problems:
        problems.append("Aucun problème détecté (H.264 8 bits, audio compatible, conteneur MP4/MOV).")
    return MediaInfo("video", route, tuple(problems), vcodec=vcodec, pix_fmt=pix_fmt, width=_int(v.get("width")),
                     height=_int(v.get("height")), fps=fps, vfr=cadence, vfr_checked=checked, **common, **audio)
