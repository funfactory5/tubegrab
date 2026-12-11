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

### Optie 1: op je eigen computer (aanrader ✅)

1. Installeer [Python 3](https://www.python.org/downloads/) (Windows: vink **"Add python.exe to PATH"** aan).
2. Download deze repo (groene knop **Code → Download ZIP**) en pak hem uit.
3. Dubbelklik op **`start.bat`** (Windows) of draai **`./start.sh`** (macOS / Linux).
4. Je browser opent `http://localhost:8000` 🎉

De eerste keer installeert hij alles zelf (yt-dlp, ffmpeg, Deno). Elke keer dat je hem
start wordt yt-dlp automatisch bijgewerkt, zodat hij blijft werken als YouTube iets verandert.

De GitHub Pages-website werkt ook: die zoekt standaard naar een server op `http://localhost:8000`.

### Optie 2: online (Render, gratis)

1. Ga naar [render.com](https://render.com) → **New → Blueprint** → kies deze repo.
2. Render leest `render.yaml` en bouwt de `Dockerfile`.
3. Kopieer het adres (bijv. `https://tubegrab.onrender.com`) en vul het op de website in via **⚙️ rechtsboven**,
   of zet het in `docs/config.js` zodat het voor iedereen de standaard is.

> ⚠️ YouTube blokkeert vaak servers in datacenters ("Sign in to confirm you're not a bot").
> Lukt het online niet, gebruik dan optie 1, of geef de server cookies van een YouTube-account
> mee (`cookies.txt`, zie [yt-dlp FAQ](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp))
> via de omgevingsvariabele `YTDLP_COOKIES_FILE`.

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
| `YTDLP_COOKIES_FILE` | – | Pad naar `cookies.txt` |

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
