# 🎧 TubeGrab: YouTube naar MP3 & MP4

Zet YouTube-video's om in **alle kwaliteiten**:

| 🎵 Audio | 🎬 Video (MP4) |
|---|---|
| MP3 320 / 256 / 192 / 160 / 128 / 96 / 64 kbps | 144p, 240p, 360p, 480p, 720p, 1080p |
| M4A (origineel AAC) | 1440p (2K), 2160p (4K), 4320p (8K) |
| OPUS (origineel, geen hercodering) | 60 fps waar beschikbaar |
| FLAC & WAV (lossless) | Optie "maximale compatibiliteit" (H.264 + AAC) |

MP3's krijgen titel, artiest en albumhoes mee. 🖼️

🌐 **Website:** https://funfactory5.github.io/tubegrab/

## 🧩 Hoe het werkt

GitHub Pages kan alleen een statische website hosten. Het echte omzetten
(yt-dlp + ffmpeg) gebeurt op een **TubeGrab-server**. De website praat met die server.

```
[ website (GitHub Pages) ]  --->  [ TubeGrab-server (jouw pc of online) ]  --->  YouTube
```

## 🚀 Server starten

### Optie 1: online, niemand hoeft iets te installeren (aanrader ✅)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/funfactory5/tubegrab)

1. Klik op de knop hierboven en log in bij Render (gratis, kan met je GitHub-account).
2. Klik op **Deploy Blueprint** en wacht ±5 minuten tot er **Live** staat.
3. Kopieer het adres (bijv. `https://tubegrab-xxxx.onrender.com`).
4. Zet het in [`docs/config.js`](docs/config.js): `window.TUBEGRAB_API = "https://tubegrab-xxxx.onrender.com";`
   Vanaf dan werkt de website voor **iedereen** direct: link plakken, op Download drukken, klaar. 🎉

💤 Een gratis Render-server valt in slaap na 15 minuten zonder gebruik. De eerste keer daarna duurt
het ±1 minuut voordat hij wakker is; de website wacht daar automatisch op.

> ⚠️ YouTube blokkeert soms servers in datacenters ("Sign in to confirm you're not a bot").
> Krijg je die melding? Exporteer dan je YouTube-cookies als `cookies.txt` met een extensie
> zoals "Get cookies.txt LOCALLY" (gebruik liefst een apart YouTube-account) en plak de inhoud bij Render
> onder **Environment → Add Environment Variable** als `YTDLP_COOKIES`.
> Zie ook de [yt-dlp FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp).

### Optie 2: op je eigen computer

1. Installeer [Python 3](https://www.python.org/downloads/) (Windows: vink **"Add python.exe to PATH"** aan).
2. Download deze repo (groene knop **Code → Download ZIP**) en pak hem uit.
3. Dubbelklik op **`start.bat`** (Windows) of draai **`./start.sh`** (macOS / Linux).
4. Je browser opent `http://localhost:8000` 🎉 (de eerste keer installeert hij alles zelf).

### Optie 3: Docker

```bash
docker build -t tubegrab .
docker run -p 8000:8000 tubegrab
```

## ⚙️ Instellingen (omgevingsvariabelen)

| Variabele | Standaard | Wat |
|---|---|---|
| `MAX_DURATION` | `10800` | Maximale videolengte in seconden |
| `WORKERS` | `2` | Aantal conversies tegelijk |
| `FILE_TTL` | `1800` | Hoe lang klare bestanden bewaard blijven (s) |
| `ALLOWED_ORIGINS` | `*` | Welke websites de server mogen gebruiken |
| `YTDLP_COOKIES` | – | Inhoud van een `cookies.txt` (tegen YouTube bot-check) |
| `YTDLP_COOKIES_FILE` | – | Of: pad naar een `cookies.txt` |

## 📁 Bestanden

```
docs/      website (GitHub Pages)
server/    FastAPI + yt-dlp server
start.bat  / start.sh   server starten met 1 klik
Dockerfile / render.yaml  online hosten
```

## ⚖️ Let op

Download alleen video's waarvan je de rechten hebt, die van jezelf zijn of die vrij
te gebruiken zijn (bijv. Creative Commons). Respecteer de voorwaarden van YouTube en het auteursrecht.
