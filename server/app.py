"""TubeGrab server: YouTube -> MP3 / MP4 (and more) in every quality.

Runs yt-dlp + ffmpeg behind a tiny JSON API that the static website
(GitHub Pages, folder /docs) talks to. Start with:  uvicorn app:app --port 8000
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlparse

import yt_dlp
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ---------------------------------------------------------------- tools
# Binaries installed with pip (deno) live next to the Python executable.
os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")
if not shutil.which("ffmpeg"):
    try:  # downloads a static ffmpeg + ffprobe once (Windows / macOS without ffmpeg)
        import static_ffmpeg
        static_ffmpeg.add_paths()
    except Exception:  # noqa: BLE001
        pass
JS_RUNTIMES = {name: {} for name in ("deno", "node", "bun") if shutil.which(name)} or None

# ---------------------------------------------------------------- settings
MAX_DURATION = int(os.getenv("MAX_DURATION", str(3 * 3600)))  # seconds
WORKERS = int(os.getenv("WORKERS", "2"))  # parallel conversions
FILE_TTL = int(os.getenv("FILE_TTL", "1800"))  # keep finished files (s)
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
DATA_DIR = Path(os.getenv("DATA_DIR", tempfile.gettempdir())) / "tubegrab"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Optional YouTube cookies (helps against "confirm you're not a bot" on hosted servers):
#   YTDLP_COOKIES       = the contents of a Netscape cookies.txt
#   YTDLP_COOKIES_FILE  = path to a cookies.txt (e.g. a Render secret file)
# yt-dlp rewrites the file, so it always works on a private, writable copy.
COOKIES_FILE: Optional[str] = None
_cookie_src = os.getenv("YTDLP_COOKIES_FILE")
_cookie_text = os.getenv("YTDLP_COOKIES")
if _cookie_text or (_cookie_src and Path(_cookie_src).exists()):
    _copy = DATA_DIR / "cookies.txt"
    _txt = _cookie_text.replace("\\n", "\n").replace("\\t", "\t") if _cookie_text else Path(_cookie_src).read_text()
    if not _txt.lstrip().startswith("# "):
        _txt = "# Netscape HTTP Cookie File\n" + _txt
    _copy.write_text(_txt)
    COOKIES_FILE = str(_copy)
WEB_DIR = Path(__file__).resolve().parent.parent / "docs"

ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtu.be", "youtube-nocookie.com", "www.youtube-nocookie.com",
}

MP3_BITRATES = [320, 256, 192, 160, 128, 96, 64]
AUDIO_FORMATS = {"mp3", "m4a", "opus", "wav", "flac"}


def is_allowed_url(url: str) -> bool:
    try:
        p = urlparse(url.strip())
    except ValueError:
        return False
    return p.scheme in ("http", "https") and (p.hostname or "").lower() in ALLOWED_HOSTS


def base_opts() -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 3,
        "concurrent_fragment_downloads": 4,
    }
    if JS_RUNTIMES:
        opts["js_runtimes"] = JS_RUNTIMES
    if COOKIES_FILE:
        opts["cookiefile"] = COOKIES_FILE
    return opts


def clean_error(e: Exception) -> str:
    msg = str(e).replace("ERROR: ", "").strip()
    low = msg.lower()
    if "sign in to confirm" in low or "not a bot" in low:
        return ("YouTube blokkeert deze server (bot-check). Draai de server thuis "
                "of stel YTDLP_COOKIES in. Zie README.")
    if "private video" in low:
        return "Deze video is privé."
    if "video unavailable" in low:
        return "Deze video is niet beschikbaar."
    if "age" in low and "confirm" in low:
        return "Deze video heeft een leeftijdscontrole (cookies nodig)."
    return msg[:400]


# ---------------------------------------------------------------- app
app = FastAPI(title="TubeGrab", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.middleware("http")
async def private_network(request: Request, call_next):
    # Lets an https site (GitHub Pages) talk to http://localhost in Chrome.
    response = await call_next(request)
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


@app.get("/api/health")
def health():
    return {"ok": True, "yt_dlp": yt_dlp.version.__version__,
            "ffmpeg": bool(shutil.which("ffmpeg")), "cookies": bool(COOKIES_FILE), "js_runtimes": list(JS_RUNTIMES or []),
            "max_duration": MAX_DURATION}


# ---------------------------------------------------------------- info
def _size(f: dict) -> Optional[float]:
    return f.get("filesize") or f.get("filesize_approx")


@app.get("/api/info")
def info(url: str):
    if not is_allowed_url(url):
        raise HTTPException(400, "Plak een geldige YouTube-link.")
    try:
        with yt_dlp.YoutubeDL(base_opts()) as ydl:
            data = ydl.extract_info(url, download=False)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(422, clean_error(e))
    if data.get("_type") == "playlist":
        raise HTTPException(400, "Playlists worden niet ondersteund; plak de link van één video.")
    if data.get("is_live"):
        raise HTTPException(400, "Livestreams kunnen niet worden gedownload.")

    duration = data.get("duration") or 0
    formats = data.get("formats") or []
    audio = [f for f in formats if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    best_audio = max(audio, key=lambda f: f.get("abr") or 0, default=None)
    audio_size = _size(best_audio) if best_audio else None

    heights: dict[int, dict] = {}
    for f in formats:
        h = f.get("height")
        if not h or f.get("vcodec") in (None, "none"):
            continue
        cur = heights.setdefault(h, {"height": h, "fps": 0, "size": None, "codecs": set()})
        cur["fps"] = max(cur["fps"], int(f.get("fps") or 0))
        cur["codecs"].add((f.get("vcodec") or "").split(".")[0])
        s = _size(f)
        if s and (cur["size"] is None or s > cur["size"]):
            cur["size"] = s
    video = []
    for h in sorted(heights, reverse=True):
        v = heights[h]
        size = v["size"] + (audio_size or 0) if v["size"] else None
        video.append({"height": h, "fps": v["fps"], "size": size,
                      "h264": any(c.startswith("avc") for c in v["codecs"])})

    return {
        "id": data.get("id"),
        "url": data.get("webpage_url") or url,
        "title": data.get("title"),
        "channel": data.get("channel") or data.get("uploader"),
        "duration": duration,
        "thumbnail": data.get("thumbnail"),
        "too_long": bool(duration and duration > MAX_DURATION),
        "audio": {
            "mp3": [{"kbps": k, "size": k * 125 * duration if duration else None} for k in MP3_BITRATES],
            "source_kbps": round(best_audio.get("abr") or 0) if best_audio else None,
            "source_size": audio_size,
        },
        "video": video,
    }


# ---------------------------------------------------------------- jobs
class JobRequest(BaseModel):
    url: str
    kind: Literal["audio", "video"]
    format: str = "mp3"  # audio: mp3/m4a/opus/wav/flac, video: mp4
    quality: int = 0  # audio: kbps (mp3), video: height (0 = best)
    compat: bool = False  # video: prefer H.264 + AAC


JOBS: dict[str, dict] = {}
LOCK = threading.Lock()
POOL = ThreadPoolExecutor(max_workers=WORKERS)


def build_opts(req: JobRequest, outdir: Path, hook, pp_hook) -> dict:
    opts = base_opts()
    opts.update({
        "outtmpl": str(outdir / "%(title).150B [%(id)s].%(ext)s"),
        "progress_hooks": [hook],
        "postprocessor_hooks": [pp_hook],
        "match_filter": yt_dlp.utils.match_filter_func(f"duration <=? {MAX_DURATION} & !is_live"),
    })
    if req.kind == "audio":
        fmt = req.format if req.format in AUDIO_FORMATS else "mp3"
        pref = {"m4a": "ba[ext=m4a]/ba/b", "opus": "ba[acodec=opus]/ba/b"}.get(fmt, "ba/b")
        extract = {"key": "FFmpegExtractAudio", "preferredcodec": fmt}
        if fmt == "mp3":
            kbps = req.quality if req.quality in MP3_BITRATES else 320
            extract["preferredquality"] = str(kbps)
        opts["format"] = pref
        pps = [extract, {"key": "FFmpegMetadata"}]
        if fmt in ("mp3", "m4a", "flac"):
            opts["writethumbnail"] = True
            pps += [{"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
                    {"key": "EmbedThumbnail"}]
        opts["postprocessors"] = pps
    else:
        h = max(0, int(req.quality or 0))
        flt = f"[height<={h}]" if h else ""
        opts["format"] = f"bv*{flt}+ba/b{flt}/bv*+ba/b"
        sort = [f"res:{h}"] if h else ["res"]
        sort += ["fps"]
        if req.compat:
            sort += ["vcodec:h264"]
        sort += ["acodec:aac"]  # AAC audio plays everywhere (Opus-in-MP4 does not on iOS)
        opts["format_sort"] = sort
        opts["merge_output_format"] = "mp4"
        opts["postprocessors"] = [
            {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"},
            {"key": "FFmpegMetadata"},
        ]
    return opts


def update(job_id: str, **kw):
    with LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(kw)


def run_job(job_id: str, req: JobRequest):
    outdir = DATA_DIR / job_id
    outdir.mkdir(parents=True, exist_ok=True)
    seen_streams: list[str] = []

    def hook(d):
        fid = (d.get("info_dict") or {}).get("format_id", "")
        if fid not in seen_streams:
            seen_streams.append(fid)
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            pct = (d.get("downloaded_bytes", 0) / total * 100) if total else 0
            update(job_id, status="downloading", progress=round(min(pct, 100), 1),
                   stream=len(seen_streams), speed=d.get("speed"), eta=d.get("eta"))

    def pp_hook(d):
        if d["status"] == "started":
            update(job_id, status="converting", progress=100)

    try:
        with yt_dlp.YoutubeDL(build_opts(req, outdir, hook, pp_hook)) as ydl:
            ydl.download([req.url])
        files = [p for p in outdir.iterdir() if p.is_file()
                 and p.suffix.lower() not in (".jpg", ".webp", ".png", ".part", ".ytdl")]
        if not files:
            raise RuntimeError("Video is te lang of kon niet worden verwerkt.")
        out = max(files, key=lambda p: p.stat().st_size)
        update(job_id, status="done", progress=100, file=str(out), filename=out.name,
               size=out.stat().st_size, finished=time.time())
    except Exception as e:  # noqa: BLE001
        update(job_id, status="error", error=clean_error(e), finished=time.time())


@app.post("/api/jobs")
def create_job(req: JobRequest):
    if not is_allowed_url(req.url):
        raise HTTPException(400, "Plak een geldige YouTube-link.")
    with LOCK:
        active = sum(1 for j in JOBS.values() if j["status"] in ("queued", "downloading", "converting"))
        if active >= WORKERS * 5:
            raise HTTPException(429, "Server is druk, probeer het zo opnieuw.")
        job_id = uuid.uuid4().hex
        JOBS[job_id] = {"id": job_id, "status": "queued", "progress": 0, "created": time.time()}
    POOL.submit(run_job, job_id, req)
    return {"id": job_id}


def _public(job: dict) -> dict:
    return {k: v for k, v in job.items() if k != "file"}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    with LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(404, "Onbekende taak.")
        return _public(job)


@app.get("/api/jobs/{job_id}/file")
def job_file(job_id: str):
    with LOCK:
        job = JOBS.get(job_id)
    if not job or job.get("status") != "done" or not Path(job.get("file", "")).exists():
        raise HTTPException(404, "Bestand niet (meer) beschikbaar.")
    return FileResponse(job["file"], filename=job["filename"], media_type="application/octet-stream")


def janitor():
    while True:
        time.sleep(60)
        now = time.time()
        with LOCK:
            old = [k for k, j in JOBS.items()
                   if (j.get("finished") and now - j["finished"] > FILE_TTL) or now - j["created"] > FILE_TTL * 4]
            for k in old:
                JOBS.pop(k, None)
        for k in old:
            shutil.rmtree(DATA_DIR / k, ignore_errors=True)


threading.Thread(target=janitor, daemon=True).start()

# Serve the website too, so http://localhost:8000 works on its own.
if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
