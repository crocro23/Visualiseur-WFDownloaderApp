import ctypes
import json
import mimetypes
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

HERE = Path(__file__).resolve().parent
FOLDERS = [
    Path(r"D:\Temp\chloejobmentor\reels"),
    Path(r"D:\Temp\create_daniel2\reels"),
    Path(r"D:\Temp\fixyour_income\reels"),
    Path(r"D:\Temp\mal.wfh\reels"),
    Path(r"D:\Temp\thejustinmecham\reels"),
]
NAME = re.compile(r"^([\w-]{11})(?:_(cover))?(?:_(\d+))?$", re.ASCII)
MEDIA = {".jpg", ".jpeg", ".png", ".webp", ".mp4"}
WHISPER = HERE.parent / "work" / "whisper" / "Release" / "whisper-cli.exe"
MODEL = HERE.parent / "work" / "ggml-base.bin"
TRANSCRIPTS = HERE / "Transcriptions"
TRANSCRIPT_FOLDERS = ("create_daniel2-reels", "thejustinmecham", "mal.wfh-reels")


def transcribe(video, directory):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not WHISPER.is_file() or not MODEL.is_file():
        raise RuntimeError("Le moteur de transcription local est indisponible.")
    audio = directory / "audio.wav"
    extracted = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-i", str(video), "-map", "0:a:0",
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(audio)],
        capture_output=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if extracted.returncode:
        if b"matches no streams" in extracted.stderr:
            return ""
        raise RuntimeError("Impossible de lire le son de cette vidéo.")
    output = directory / "transcript"
    result = subprocess.run(
        [str(WHISPER), "-m", str(MODEL), "-f", str(audio), "-l", "auto",
         "-ng", "-t", "4", "-otxt", "-of", str(output)],
        cwd=WHISPER.parent, capture_output=True, timeout=900,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError("La transcription a échoué. Vous pouvez réessayer.")
    return output.with_suffix(".txt").read_text(encoding="utf-8-sig").strip()


def recycle(path):
    class ShellOperation(ctypes.Structure):
        _fields_ = [
            ("window", ctypes.c_void_p), ("operation", ctypes.c_uint),
            ("source", ctypes.c_void_p), ("destination", ctypes.c_void_p),
            ("flags", ctypes.c_ushort), ("aborted", ctypes.c_int),
            ("mappings", ctypes.c_void_p), ("title", ctypes.c_wchar_p),
        ]

    source = ctypes.create_unicode_buffer(str(path) + "\0")
    delete = 3
    no_confirmation = 0x0010
    allow_undo = 0x0040
    warn_before_permanent_delete = 0x4000
    operation = ShellOperation(operation=delete, source=ctypes.addressof(source),
                               flags=no_confirmation | allow_undo | warn_before_permanent_delete)
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
    if result or operation.aborted or path.exists():
        raise OSError("Impossible de déplacer ce fichier dans la Corbeille.")


def catalog():
    posts, missing = [], []
    for source, folder in enumerate(FOLDERS):
        if not folder.is_dir():
            missing.append(str(folder))
            continue
        groups = {}
        for path in folder.iterdir():
            ext = path.suffix.lower()
            if ext not in MEDIA | {".json"} or not path.is_file():
                continue
            match = NAME.fullmatch(path.stem)
            post_id, cover, position = match.groups() if match else (path.stem, None, None)
            group = groups.setdefault(post_id, {"media": [], "covers": {}, "metadata": []})
            if ext == ".json":
                group["metadata"].append(path)
                continue
            url = f"/media/{source}/{quote(path.name)}"
            index = int(position or 0)
            if cover:
                group["covers"][index] = url
            else:
                group["media"].append((index, path.name, url, ext == ".mp4"))

        for post_id, group in groups.items():
            assets = []
            covers = group["covers"]
            for index, name, url, video in sorted(group["media"]):
                poster = (covers.get(index) or covers.get(0)) if video else url
                assets.append(dict(url=url, video=video, poster=poster, name=name))
            if not assets and group["metadata"]:
                assets = [dict(url=url, video=False, poster=url, name=unquote(url.rsplit("/", 1)[-1]))
                          for _, url in sorted(covers.items())]
            if not assets:
                continue
            meta = {}
            for path in sorted(group["metadata"], key=lambda p: (p.stem != post_id, p.name)):
                try:
                    meta = json.loads(path.read_text(encoding="utf-8-sig"))["otherPropertiesMap"]["_json"]
                    if isinstance(meta, dict):
                        break
                except (OSError, ValueError, TypeError, KeyError):
                    pass
                meta = {}
            posts.append(dict(id=post_id, source=source, assets=assets,
                              caption=meta.get("mediaCaption") or "",
                              date=meta.get("createdAtDate") or ""))
    posts.sort(key=lambda item: (item["date"], item["id"]), reverse=True)
    return dict(posts=posts, missing=missing)


class Gallery(BaseHTTPRequestHandler):
    catalog_data = None
    catalog_lock = threading.Lock()
    transcript_lock = threading.Lock()
    delete_token = secrets.token_urlsafe(32)

    def send_json(self, data, status=200, body=True):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if body:
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def do_POST(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if (self.path not in {"/corbeille-publication", "/transcription"} or self.headers.get("Host") != host
                or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get("X-Galerie-Token") != self.delete_token):
            return self.send_json({"error": "Relancez la galerie et réessayez."}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                raise ValueError
            selection = json.loads(self.rfile.read(length))
            source, post_id, name = selection["source"], selection["id"], selection["name"]
            if type(source) is not int or source not in range(len(FOLDERS)):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.send_json({"error": "Sélection invalide."}, 400)

        if self.path == "/transcription":
            return self.serve_transcript(source, post_id, name)

        with self.catalog_lock:
            data = Gallery.catalog_data
            post = next((p for p in data["posts"] if p["source"] == source and p["id"] == post_id
                         and any(asset["name"] == name for asset in p["assets"])), None) if data else None
            if post is None:
                return self.send_json({"error": "Cette publication est introuvable. Actualisez la galerie."}, 404)
            folder = FOLDERS[source].resolve()
            media = [(asset, folder / asset["name"]) for asset in post["assets"]]
            metadata = folder / (post_id + ".json")
            paths = [path for _, path in media] + [metadata]
            if any(path.parent != folder or path.resolve() != path or not path.is_file()
                   for path in paths if path.exists()):
                return self.send_json({"error": "Le fichier a changé. Actualisez la galerie."}, 409)
            error = None
            try:
                for path in paths:
                    if path.is_file():
                        recycle(path)
            except OSError:
                error = "Le déplacement est incomplet. Les fichiers restants sont toujours dans le dossier."
            post["assets"] = [asset for asset, path in media if path.exists()]
            if not post["assets"]:
                data["posts"].remove(post)
            return self.send_json({**data, "error": error})

    def serve_transcript(self, source, post_id, name):
        with self.catalog_lock:
            data = Gallery.catalog_data
            valid = data and any(
                post["source"] == source and post["id"] == post_id
                and any(asset["video"] and asset["name"] == name for asset in post["assets"])
                for post in data["posts"]
            )
        if not valid:
            return self.send_json({"error": "Cette vidéo est introuvable."}, 404)
        folder = FOLDERS[source].resolve()
        video = folder / name
        if video.parent != folder or video.resolve() != video or not video.is_file():
            return self.send_json({"error": "Cette vidéo est introuvable."}, 404)
        target = TRANSCRIPTS / TRANSCRIPT_FOLDERS[source] / video.with_suffix(".txt").name
        locked = False
        if not target.is_file():
            locked = self.transcript_lock.acquire(blocking=False)
            if not locked:
                return self.send_json({"busy": True}, 202)
        try:
            if locked and not target.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
                    directory = Path(scratch)
                    transcript = transcribe(video, directory)
                    staged = directory / "ready.txt"
                    staged.write_text(transcript + "\n" if transcript else "", encoding="utf-8")
                    with self.catalog_lock:
                        if not video.is_file():
                            return self.send_json({"error": "Cette vidéo est introuvable."}, 404)
                        if not target.exists():
                            staged.rename(target)
            return self.send_json({"text": target.read_text(encoding="utf-8-sig"), "name": target.name})
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return self.send_json({"error": "Impossible de terminer ou d’enregistrer la transcription."}, 500)
        except RuntimeError as error:
            return self.send_json({"error": str(error)}, 500)
        finally:
            if locked:
                self.transcript_lock.release()

    def do_HEAD(self):
        self.serve(False)

    def do_GET(self):
        self.serve(True)

    def serve(self, body):
        path = urlsplit(self.path).path
        if path == "/":
            return self.send_file(HERE / "Galerie.html", body)
        if path == "/catalogue":
            with self.catalog_lock:
                if Gallery.catalog_data is None:
                    Gallery.catalog_data = catalog()
                return self.send_json({**Gallery.catalog_data, "token": self.delete_token}, body=body)
        parts = path.split("/")
        if len(parts) == 4 and parts[1] == "media" and parts[2] in map(str, range(len(FOLDERS))):
            name = unquote(parts[3])
            if name and name == Path(name).name and ":" not in name:
                folder = FOLDERS[int(parts[2])].resolve()
                file = (folder / name).resolve()
                if file.parent == folder and file.suffix.lower() in MEDIA:
                    return self.send_file(file, body)
        self.send_error(404)

    def send_file(self, path, body):
        try:
            file = path.open("rb")
        except OSError:
            self.send_error(404)
            return
        with file:
            size = path.stat().st_size
            start, end = 0, size - 1
            range_header = self.headers.get("Range")
            if range_header:
                match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
                if match:
                    first, last = match.groups()
                    if first:
                        start = int(first)
                        end = min(end, int(last)) if last else end
                    elif last:
                        start = max(0, size - int(last))
                    else:
                        start = size
                if not match or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
            self.send_response(206 if range_header else 200)
            kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            self.send_header("Content-Type", kind + ("; charset=utf-8" if kind == "text/html" else ""))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if range_header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            if kind.startswith(("image/", "video/")):
                self.send_header("Cache-Control", "private, max-age=300")
            self.end_headers()
            if not body:
                return
            file.seek(start)
            remaining = end - start + 1
            try:
                while remaining:
                    chunk = file.read(min(remaining, 256 * 1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Gallery) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Galerie locale : {url}\nFermez cette fenêtre pour arrêter la galerie.", flush=True)
        if "--no-browser" not in sys.argv:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
