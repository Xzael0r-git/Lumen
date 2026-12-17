# Lumen

## Media Downloader

A modern desktop application for downloading, managing, and converting videos and audio files.

### Screenshots

![Lumen Home](tests/shots/1_home_empty.png)
![Lumen Analysis](tests/shots/2_home_busy.png)
![Lumen Results](tests/shots/3_home_info.png)

### Features

- **Download videos** from YouTube and other supported sites in MP4/MKV/WebM up to 4K
- **Extract audio** as MP3, M4A, Opus, FLAC, WAV, AAC, or Vorbis
- **Choose quality** from selected maximum resolution down to 360p
- **Select format** and bitrate for audio conversions
- **Embed subtitles** (SRT) or download them separately
- **Embed thumbnails** inside media files
- **Embed metadata** (title, author, chapters)
- **Full playlist support** - download entire playlists from a single link
- **Download manager** with queue, progress, speed, ETA, cancellation, and retry
- **History** - view all past downloads with search
- **Keyboard shortcuts** - Ctrl+L, Ctrl+Shift+V, Ctrl+Enter, Ctrl+1-4, Ctrl+O, Esc
- **Clipboard monitoring** - discreetly detects copied links
- **FFmpeg integration** - for stream merging, audio conversion, and subtitle embedding
- **yt-dlp updating** - keep your downloader current with one click
- **Cookies support** - for private videos or age-restricted content

### Supported Platforms

- **Windows 10/11** - Fully supported and tested
- **Linux** - Compatibility work in progress; core engine works on Linux
- **macOS** - Compatibility work in progress; core engine works on macOS

Windows is the only platform for which pre-built releases are provided.

### Installation

#### Windows (recommended)

Download **Lumen-Setup.exe** from the releases page. This autonomous installer:

- Bundles Python, yt-dlp, and FFmpeg
- Creates desktop shortcut and Start Menu entry
- Installs in `%APPDATA%\Lumen` for settings and history
- Provides uninstall via Windows "Add or remove programs"

#### Manual (development)

```powershell
# Create isolated environment
python -m venv .venv
.\.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

### Usage

1. **Launch Lumen** - the home page opens with a link field
2. **Paste a URL** - YouTube or any site supported by yt-dlp
3. **Analyze** - Lumen detects title, thumbnail, duration, available qualities
4. **Choose options** - video quality, audio format, subtitles, metadata, destination
5. **Download** - monitor progress in the downloads list
6. **Access history** - view past downloads, re-download or remove entries

### Languages

- **English** (default) - full interface
- **Français** - full interface

Language is detected from your system at first launch and saved for future sessions. Change anytime in Settings.

### Technologies

- **Python 3.14+** - core language
- **PySide6** - Qt for Python GUI toolkit
- **yt-dlp** - video/audio fetching library (actively maintained fork of youtube-dl)
- **FFmpeg** - audio/video processing for conversion, merging, and subtitle embedding
- **SQLite** - local history database
- **JSON** - settings persistence

### Development

```powershell
# Setup development environment
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Run tests
python -m unittest tests.test_core -v

# Run UI
python main.py

# Lint / format
# (check project setup for available tools)
```

### Compilation and Releases

The Windows installer `Lumen-Setup.exe` is built using PyInstaller to bundle the application and FFmpeg, then Inno Setup to create the installer. The build process:

1. Prepares the compilation environment
2. Runs the test suite
3. Compiles the application with PyInstaller
4. Bundles FFmpeg, yt-dlp, and all resources
5. Generates `Lumen-Setup.exe`
6. Verifies the installed application functions correctly

Source code is not distributed with the installer; only the bundled runtime and dependencies are included.

### License

Lumen is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.

Lumen is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License along with Lumen. If not, see <https://www.gnu.org/licenses/>.

#### Third-party licenses

- **Python** - PSF License (compatible with GPL)
- **PySide6 / Qt for Python** - LGPL-3.0 (Qt libraries provided as separate DLLs)
- **yt-dlp** - Unlicense (public domain)
- **FFmpeg** - varies by build; GPL or LGPL depending on configuration

### Contact

- **Repository**: https://github.com/Xzael0r-git/Lumen.git
- **Issues**: Use the issue tracker on GitHub