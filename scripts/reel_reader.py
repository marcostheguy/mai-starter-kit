#!/usr/bin/env python3
"""Read a PUBLIC video (reel, TikTok, YouTube) without watching it.
yt-dlp downloads it, Groq's hosted Whisper transcribes the voice, ffmpeg makes ONE sheet of a few frames.
Then ask your assistant: "read transcript.txt and sheet.jpg in <folder> and pull out the ideas".
Needs yt-dlp and ffmpeg on your PATH and a free Groq key (see docs/INSTALL.md; never put it in a file).
PRIVACY: the audio goes to Groq. Public videos only, never private recordings or anyone's personal audio.
Use: reel_reader.py <url> [--out DIR] [--frames 6] [--keep-video]
"""
import json
import pathlib
import shutil
import subprocess
import sys
import urllib.request
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kitlib import cli, config as C  # noqa: E402
from kitlib.secrets import get_secret, how_to_set  # noqa: E402

GROQ = "https://api.groq.com/openai/v1/audio/transcriptions"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def multipart(fields, file_field, path):
    b = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (b, k, v)).encode())
    parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"; filename="audio.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n' % (b, file_field)).encode()
                 + pathlib.Path(path).read_bytes() + b"\r\n")
    parts.append(("--%s--\r\n" % b).encode())
    return b"".join(parts), "multipart/form-data; boundary=" + b


def ts(s):
    s = int(s)
    return "%d:%02d" % (s // 60, s % 60)


def main(argv=None):
    p = cli.parser(__doc__.split("\n")[0])
    p.add_argument("url")
    p.add_argument("--out")
    p.add_argument("--frames", type=int)
    p.add_argument("--keep-video", action="store_true")
    args, cfg = cli.start(p, "reel_reader", argv)
    frames = args.frames or int(cfg["reel"]["frames"])
    missing = [t for t in ("yt-dlp", "ffmpeg") if not shutil.which(t)]
    key = get_secret(cfg["reel"]["groq_key_name"])
    out = pathlib.Path(args.out or (C.private_dir(cfg) / "reels"))
    print("plan: download %s -> %s ; transcribe with Groq ; %d-frame sheet" % (args.url, out, frames))
    if missing:
        print("missing tools:", ", ".join(missing))
    if not key:
        print("no Groq key:", how_to_set(cfg["reel"]["groq_key_name"]))
    if args.dry_run:
        print("[dry-run] nothing downloaded or sent")
        return 0
    if missing or not key:
        return 2
    vid = run(["yt-dlp", "--no-warnings", "--print", "id", "--", args.url]).stdout.split()[0]
    d = out / vid
    d.mkdir(parents=True, exist_ok=True)
    print("1/3 downloading", vid)
    run(["yt-dlp", "--no-warnings", "-q", "-f", "b[height<=720]/b", "--write-info-json", "-o", str(d / "video.%(ext)s"), "--", args.url])
    video = next(f for f in d.glob("video.*") if not f.name.endswith(".info.json"))
    print("2/3 transcribing: the audio of this public video is sent to Groq (a hosted service). Never use this for private recordings.")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(d / "audio.mp3")])
    body, ctype = multipart({"model": "whisper-large-v3-turbo", "response_format": "verbose_json"}, "file", d / "audio.mp3")
    req = urllib.request.Request(GROQ, data=body, headers={"Authorization": "Bearer " + key, "Content-Type": ctype,
                                                           "User-Agent": "mai-starter-kit"})
    try:
        tx = json.load(urllib.request.urlopen(req, timeout=120))
    except Exception as e:
        print("Groq call failed (key, limit, or audio over 25 MB):", e)
        return 3
    (d / "transcript.json").write_text(json.dumps(tx), encoding="utf-8")
    (d / "transcript.txt").write_text("\n".join("[%s] %s" % (ts(s["start"]), s["text"].strip()) for s in tx.get("segments", [])) + "\n", encoding="utf-8")
    info = json.loads(next(d.glob("*.info.json")).read_text(encoding="utf-8"))
    (d / "meta.txt").write_text("\n".join("%s: %s" % (k, info.get(k)) for k in ("webpage_url", "uploader", "upload_date", "duration", "title", "description")) + "\n", encoding="utf-8")
    dur = float(info.get("duration") or 0)
    if dur <= 0:
        pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], capture_output=True, text=True)
        dur = float(pr.stdout.strip() or 0)
    print("3/3 contact sheet (%d frames)" % frames)
    rows = (frames + 2) // 3
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vf", "fps=%d/%s,scale=360:-1,tile=3x%d" % (frames, max(dur, 1), rows), "-frames:v", "1", str(d / "sheet.jpg")])
    if not args.keep_video:
        video.unlink()
    print("done:", d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
