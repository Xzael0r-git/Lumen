# Lumen — interface premium pour yt-dlp

Application desktop **PySide6** (Windows 10/11) : coller un lien, choisir vidéo ou audio, télécharger.

## Architecture

```
Lumen/
├── main.py              Point d'entrée : lance l'interface (lumen.ui.run)
├── media.py             Analyse ffprobe : prêt pour montage vidéo (module isolé, cf. runner.py absent)
├── lumen/
│   ├── __init__.py      Constantes d'application
│   ├── core.py          Moteur : réglages, historique SQLite, yt-dlp, file d'attente
│   ├── ui.py            Interface : fenêtres, pages (Télécharger, Téléchargements, Historique, Paramètres)
│   ├── widgets.py       Composants Qt réutilisables
│   └── theme.py         Thème, palette, styles Qt
├── tests/
│   ├── test_core.py     Tests du moteur (serveur HTTP local, aucun accès à YouTube)
│   └── ui_smoke.py      Smoke test UI hors-écran, captures dans tests/shots
├── run.bat              Lancement : crée .venv, installe les dépendances et FFmpeg (winget)
└── requirements.txt     PySide6-Essentials + yt-dlp[default]
```

- **Moteur (core.py)** : les fonctions pures (`build_opts`, `run_download`, `fetch_info`, `friendly_error`)
  ne dépendent pas de Qt ; les classes Qt sont une fine enveloppe asynchrone par-dessus.
- **Données** : `%APPDATA%\Lumen` (réglages JSON, historique SQLite).
- **yt-dlp + FFmpeg** : FFmpeg est requis pour fusionner vidéo+audio HD, convertir l'audio et
  intégrer sous-titres/miniatures (PATH, dossier `ffmpeg/bin` à côté de `main.py`, ou chemin dans
  Paramètres › Outils).

## Installation et développement

```bat
run.bat            :: première exécution : crée .venv, installe dépendances + FFmpeg
```

Manuellement :

```bat
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

FFmpeg : `winget install Gyan.FFmpeg` (ou dossier local `ffmpeg\bin`).

## Lancement en développement

```bat
cd C:\Users\Informatics\Desktop\Lumen
.venv\Scripts\pythonw main.py
```

## Tests

```bat
.venv\Scripts\python -m unittest tests.test_core -v
.venv\Scripts\python tests\ui_smoke.py
```

Les tests `Engine`/`Manager` nécessitent FFmpeg ; les tests `Pure` non.

## Fonctionnalités

- Analyse automatique du lien (miniature, titre, auteur, durée, qualité max, playlist), détection discrète du presse-papiers.
- Vidéo MP4/MKV/WebM jusqu'à 4K, audio MP3/M4A/Opus/FLAC/WAV/AAC/Vorbis, sous-titres, miniature et métadonnées intégrées.
- File d'attente (1–4 simultanés), progression, vitesse, ETA, annulation, réessai, historique SQLite, mise à jour de yt-dlp.
- Raccourcis : `Ctrl+L`, `Ctrl+Maj+V`, `Ctrl+Entrée`, `Ctrl+1…4`, `Ctrl+O`, `Échap`.

## Notes

- YouTube évolue vite : si un téléchargement échoue, utilisez Paramètres › Outils › *Mettre à jour* (yt-dlp).
  Certaines vidéos YouTube peuvent aussi nécessiter un runtime JavaScript (Deno) — voir la documentation yt-dlp.

## Historique

Projet récupéré en décembre 2026 : code source retrouvé dans l'archive d'origine, application
compilée PyInstaller isolée. `main.py` (point d'entrée) absent de l'archive a été reconstitué.
