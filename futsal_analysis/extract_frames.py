#!/usr/bin/env python3
"""Download a futsal match video and turn it into frames for review.

Usage:
    pip install yt-dlp pillow        # ffmpeg must also be installed
    python extract_frames.py "https://www.youtube.com/watch?v=..." --fps 1
    python extract_frames.py match.mp4 --fps 2 --start 00:05:00 --end 00:10:00

Output (in --out, default ./match_frames):
    video.mp4            the downloaded video (skipped if you pass a local file)
    frames/              one JPEG per sampled frame, named by timestamp
    sheets/              contact sheets: a grid of frames with timestamps,
                         handy for reviewing many moments at once
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def download(url: str, out_dir: Path) -> Path:
    target = out_dir / "video.mp4"
    if target.exists():
        print(f"Using existing {target}")
        return target
    subprocess.run(
        [
            sys.executable, "-m", "yt_dlp",
            "-f", "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720]/b",
            "--merge-output-format", "mp4",
            "-o", str(target),
            url,
        ],
        check=True,
    )
    return target


def to_seconds(ts: str) -> float:
    parts = [float(p) for p in ts.split(":")]
    secs = 0.0
    for p in parts:
        secs = secs * 60 + p
    return secs


def fmt(secs: float) -> str:
    s = int(secs)
    return f"{s // 3600:02d}-{s % 3600 // 60:02d}-{s % 60:02d}"


def extract(video: Path, frames_dir: Path, fps: float, start: str | None,
            end: str | None, width: int) -> list[tuple[Path, float]]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("*.jpg"):
        old.unlink()
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    offset = 0.0
    if start:
        offset = to_seconds(start)
        cmd += ["-ss", start]
    cmd += ["-i", str(video)]
    if end:
        cmd += ["-t", str(to_seconds(end) - offset)]
    cmd += ["-vf", f"fps={fps},scale={width}:-2", "-q:v", "3",
            str(frames_dir / "tmp_%06d.jpg")]
    subprocess.run(cmd, check=True)

    frames = []
    for i, f in enumerate(sorted(frames_dir.glob("tmp_*.jpg"))):
        t = offset + i / fps
        named = frames_dir / f"t_{fmt(t)}_{i:06d}.jpg"
        f.rename(named)
        frames.append((named, t))
    return frames


def contact_sheets(frames, sheets_dir: Path, cols: int, rows: int) -> int:
    sheets_dir.mkdir(parents=True, exist_ok=True)
    for old in sheets_dir.glob("*.jpg"):
        old.unlink()
    per = cols * rows
    count = 0
    for n in range(0, len(frames), per):
        batch = frames[n:n + per]
        tw, th = Image.open(batch[0][0]).size
        sheet = Image.new("RGB", (cols * tw, rows * th), "black")
        draw = ImageDraw.Draw(sheet)
        for k, (path, t) in enumerate(batch):
            x, y = (k % cols) * tw, (k // cols) * th
            sheet.paste(Image.open(path), (x, y))
            label = fmt(t).replace("-", ":")
            draw.rectangle([x, y, x + 80, y + 18], fill="black")
            draw.text((x + 4, y + 3), label, fill="yellow")
        name = f"sheet_{count:03d}_{fmt(batch[0][1])}_to_{fmt(batch[-1][1])}.jpg"
        sheet.save(sheets_dir / name, quality=85)
        count += 1
    return count


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="YouTube URL or path to a local video file")
    ap.add_argument("--out", default="match_frames", help="output folder")
    ap.add_argument("--fps", type=float, default=1.0,
                    help="frames per second to keep (1 = one per second)")
    ap.add_argument("--start", help="start time, e.g. 00:05:00")
    ap.add_argument("--end", help="end time, e.g. 00:10:00")
    ap.add_argument("--width", type=int, default=640, help="frame width in px")
    ap.add_argument("--cols", type=int, default=4, help="contact sheet columns")
    ap.add_argument("--rows", type=int, default=3, help="contact sheet rows")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not installed: https://ffmpeg.org/download.html")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(args.source)
    video = src if src.exists() else download(args.source, out)

    frames = extract(video, out / "frames", args.fps, args.start, args.end,
                     args.width)
    if not frames:
        sys.exit("No frames extracted: check the start/end times.")
    n = contact_sheets(frames, out / "sheets", args.cols, args.rows)
    print(f"{len(frames)} frames in {out / 'frames'}")
    print(f"{n} contact sheets in {out / 'sheets'}")


if __name__ == "__main__":
    main()
