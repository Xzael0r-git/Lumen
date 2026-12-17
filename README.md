# Lumen — interface premium pour yt-dlp

Application desktop PySide6 (Windows 10/11) : coller un lien, choisir vidéo ou audio, télécharger.

## Lancer
Double-cliquez sur `run.bat` (crée `.venv`, installe les dépendances, installe FFmpeg via winget si absent).
Manuellement : `pip install -r requirements.txt` puis `python main.py`.

## Fonctions
- Analyse automatique du lien (miniature, titre, auteur, durée, qualité max, playlist), détection discrète du presse-papiers.
- Vidéo MP4/MKV/WebM jusqu'à 4K, audio MP3/M4A/Opus/FLAC/WAV/AAC/Vorbis, sous-titres, miniature et métadonnées intégrées.
- File d'attente (1–4 simultanés), progression, vitesse, ETA, annulation, réessai, historique SQLite, mise à jour de yt-dlp.
- Raccourcis : `Ctrl+L`, `Ctrl+Maj+V`, `Ctrl+Entrée`, `Ctrl+1…4`, `Ctrl+O`, `Échap`.

## Notes
- FFmpeg est requis pour fusionner vidéo+audio HD, convertir l'audio et intégrer sous-titres/miniatures
  (PATH, ou dossier `ffmpeg/bin` à côté de `main.py`, ou chemin dans Paramètres › Outils).
- YouTube évolue vite : si un téléchargement échoue, utilisez Paramètres › Outils › *Mettre à jour* (yt-dlp).
  Certaines vidéos YouTube peuvent aussi nécessiter un runtime JavaScript (Deno) — voir la documentation yt-dlp.
- Données : `%APPDATA%\Lumen` (réglages, historique).

## Tests
`python -m unittest tests.test_core -v` (serveur HTTP local, aucun accès à YouTube) · `python tests/ui_smoke.py` (UI hors-écran, captures dans `tests/shots`).
