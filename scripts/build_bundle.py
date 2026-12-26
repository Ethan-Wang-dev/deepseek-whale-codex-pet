#!/usr/bin/env python3
"""Build a 9-state reactive `.codex-pet` spritesheet bundle from transparent VP9 `.webm` clips.

Features:
- Decodes VP9 alpha channels via ffmpeg (`-c:v libvpx-vp9`) at true 1.0x speed (12 fps)
- Automatically selects the most seamless contiguous loop segment per animation (or highest-onset
  segment for hover/drag reactions) to avoid fast-forward jitter and abrupt loop jumps
- Tight-crops and centers frames onto uniform square tiles within GPU-safe WebP dimensions (<=8192px)
- Validates the resulting `pet.json` + RIFF/VP8X WebP spritesheet against Orca's exact loader rules

Requirements:
  - Python 3.9+, Pillow, NumPy
  - ffmpeg with libvpx-vp9 support

Usage:
  python3 scripts/build_bundle.py --input-dir ./webm_clips --output-dir ./deepseek-whale-girl.codex-pet
  python3 scripts/build_bundle.py --download-upstream --output-dir ./deepseek-whale-girl.codex-pet
"""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import os
import shutil
import struct
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

UPSTREAM_WEBM_BASE = (
    "https://raw.githubusercontent.com/PC2005-cloud/dsh-pet/main/dsh-pet/assets/webm/"
)

UPSTREAM_CLIPS: dict[str, str] = {
    "idle": "待机呼吸休闲.webm",
    "running": "写代码.webm",
    "waiting": "工作状态-思考冒泡.webm",
    "review": "工作状态-雀跃庆祝.webm",
    "jumping": "点击回应-开心跃动.webm",
    "waving": "点击回应-元气挥手.webm",
    "failed": "工作状态-垂头叹气冒汗.webm",
    "drag": "被鼠标拖拽悬空反馈.webm",
}

# (state_name, clip_key, frame_count, ms_per_frame, selection_mode, mirror_horizontal)
# Note: upstream `drag` naturally leans left, so `running-right` mirrors it and `running-left` keeps original.
ROW_SPECS = [
    ("idle", "idle", 36, 110, "seamless", False),
    ("running-right", "drag", 30, 83, "active", True),
    ("running-left", "drag", 30, 83, "active", False),
    ("waving", "waving", 32, 85, "active", False),
    ("jumping", "jumping", 30, 83, "active", False),
    ("failed", "failed", 36, 95, "seamless", False),
    ("waiting", "waiting", 36, 95, "seamless", False),
    ("running", "running", 36, 85, "seamless", False),
    ("review", "review", 36, 85, "seamless", False),
]


def download_upstream_clips(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)

    def _fetch(item: tuple[str, str]) -> tuple[str, int]:
        key, fname = item
        dst = target_dir / f"{key}.webm"
        if not dst.exists():
            url = UPSTREAM_WEBM_BASE + urllib.parse.quote(fname)
            urllib.request.urlretrieve(url, dst)
        return key, dst.stat().st_size

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for key, size in pool.map(_fetch, UPSTREAM_CLIPS.items()):
            print(f"  fetched {key}.webm ({size // 1024} KB)")


def decode_clip_12fps(webm_path: Path, frame_dir: Path) -> list[Path]:
    frame_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-c:v",
            "libvpx-vp9",
            "-i",
            str(webm_path),
            "-vf",
            "fps=12",
            "-pix_fmt",
            "rgba",
            str(frame_dir / "f_%04d.png"),
        ],
        check=True,
    )
    return sorted(Path(p) for p in glob.glob(str(frame_dir / "f_*.png")))


def pick_best_window(files: list[Path], win_len: int, mode: str) -> list[int]:
    n = len(files)
    if n <= win_len:
        return list(range(n))
    thumbs = [
        np.array(Image.open(p).convert("RGBA").resize((48, 27), Image.BILINEAR), dtype=np.float32)
        for p in files
    ]
    diffs = [float(np.mean(np.abs(thumbs[i + 1] - thumbs[i]))) for i in range(n - 1)]

    best_s = 0
    if mode == "seamless":
        best_score = 1e9
        for s in range(0, n - win_len):
            e = s + win_len - 1
            if float(np.mean(diffs[s:e])) < 0.15:
                continue
            seam = float(np.mean(np.abs(thumbs[s] - thumbs[e])))
            if seam < best_score:
                best_score = seam
                best_s = s
    else:
        best_score = -1e9
        for s in range(0, n - win_len):
            e = s + win_len - 1
            onset = float(np.mean(diffs[s : s + 6]))
            seam = float(np.mean(np.abs(thumbs[s] - thumbs[e])))
            score = onset * 2.5 - seam * 0.4
            if score > best_score:
                best_score = score
                best_s = s
    return list(range(best_s, best_s + win_len))


def extract_row_frames(
    files: list[Path], win_len: int, frame_size: int, mode: str, mirror: bool
) -> list[Image.Image]:
    idxs = pick_best_window(files, win_len, mode=mode)
    raw_imgs: list[Image.Image] = []
    x0, y0, x1, y1 = 9999, 9999, 0, 0
    src_w, src_h = 0, 0
    for idx in idxs:
        im = Image.open(files[idx]).convert("RGBA")
        src_w, src_h = im.size
        arr = np.array(im)
        arr[arr[:, :, 3] < 18, 3] = 0
        ys, xs = np.where(arr[:, :, 3] > 24)
        if len(xs) > 0:
            x0 = min(x0, int(xs.min()))
            y0 = min(y0, int(ys.min()))
            x1 = max(x1, int(xs.max()) + 1)
            y1 = max(y1, int(ys.max()) + 1)
        raw_imgs.append(Image.fromarray(arr, mode="RGBA"))

    pad = 8
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(src_w, x1 + pad), min(src_h, y1 + pad)
    side = max(x1 - x0, y1 - y0)

    tiles: list[Image.Image] = []
    for im in raw_imgs:
        crop = im.crop((x0, y0, x1, y1))
        if mirror:
            crop = ImageOps.mirror(crop)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        ox = (side - crop.width) // 2
        oy = side - crop.height - max(0, (side - crop.height) // 4)
        sq.paste(crop, (ox, oy))
        tiles.append(sq.resize((frame_size, frame_size), Image.LANCZOS))
    return tiles


def validate_bundle(bundle_dir: Path) -> None:
    pet_json = json.loads((bundle_dir / "pet.json").read_text(encoding="utf-8"))
    sheet_path = bundle_dir / pet_json["spritesheetPath"]
    data = sheet_path.read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP", "spritesheet is not a valid WebP"
    assert len(data) < 67_108_864, "spritesheet exceeds 64 MiB limit"

    pos, width, height = 12, None, None
    while pos + 8 <= len(data):
        tag = data[pos : pos + 4].decode("ascii")
        sz = struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        i = pos + 8
        if tag == "VP8X" and sz >= 10:
            width = (data[i + 4] | (data[i + 5] << 8) | (data[i + 6] << 16)) + 1
            height = (data[i + 7] | (data[i + 8] << 8) | (data[i + 9] << 16)) + 1
            break
        pos = i + sz + (sz % 2)

    fw, fh = pet_json["frame"]["width"], pet_json["frame"]["height"]
    assert width and height and width % fw == 0 and height % fh == 0, (
        f"spritesheet {width}x{height} is not divisible by {fw}x{fh}"
    )
    cols, rows = width // fw, height // fh
    for name, anim in pet_json["animations"].items():
        assert 0 <= anim["row"] < rows, f"{name} row out of range"
        assert 1 <= anim["frames"] <= cols, f"{name} frames exceed columns"
        if "frameDurationsMs" in anim:
            assert len(anim["frameDurationsMs"]) == anim["frames"], f"{name} duration mismatch"
    assert pet_json["defaultAnimation"] in pet_json["animations"]
    print(f"Validated {bundle_dir}: {width}x{height} ({cols} cols x {rows} rows, {len(data)/1024:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build DeepSeek Whale Girl .codex-pet bundle")
    parser.add_argument("--input-dir", type=Path, help="Folder containing <key>.webm source clips")
    parser.add_argument(
        "--download-upstream",
        action="store_true",
        help="Download MIT source clips from PC2005-cloud/dsh-pet",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("deepseek-whale-girl.codex-pet"),
        help="Destination .codex-pet folder",
    )
    parser.add_argument("--frame-size", type=int, default=200, help="Square frame size in px (default: 200)")
    parser.add_argument("--cols", type=int, default=36, help="Spritesheet column count (default: 36)")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        webm_dir = args.input_dir or (tmp_path / "webms")
        if args.download_upstream:
            print("Downloading MIT source clips from PC2005-cloud/dsh-pet...")
            download_upstream_clips(webm_dir)

        decoded_cache: dict[str, list[Path]] = {}
        sheet = Image.new("RGBA", (args.cols * args.frame_size, len(ROW_SPECS) * args.frame_size), (0, 0, 0, 0))
        animations: dict[str, dict] = {}

        for row_idx, (state, clip_key, wlen, ms, mode, mirror) in enumerate(ROW_SPECS):
            if clip_key not in decoded_cache:
                clip_path = webm_dir / f"{clip_key}.webm"
                if not clip_path.exists():
                    raise FileNotFoundError(f"Missing clip: {clip_path}")
                decoded_cache[clip_key] = decode_clip_12fps(clip_path, tmp_path / f"frames_{clip_key}")
            print(f"Packing row {row_idx} [{state}] <- {clip_key} ({wlen} frames @ {ms}ms, mirror={mirror})")
            tiles = extract_row_frames(decoded_cache[clip_key], wlen, args.frame_size, mode=mode, mirror=mirror)
            for col_idx, tile in enumerate(tiles):
                sheet.paste(tile, (col_idx * args.frame_size, row_idx * args.frame_size))
            animations[state] = {
                "row": row_idx,
                "frames": len(tiles),
                "frameDurationsMs": [ms] * len(tiles),
            }

        if args.output_dir.exists():
            shutil.rmtree(args.output_dir)
        args.output_dir.mkdir(parents=True, exist_ok=True)

        sheet.save(args.output_dir / "spritesheet.webp", format="WEBP", quality=90, method=4)
        pet_json = {
            "id": "deepseek-whale-girl",
            "displayName": "DeepSeek Whale Girl · 大肥鱼娘",
            "description": (
                "DeepSeek Whale Girl (大肥鱼娘) 9-state reactive desktop pet for Orca & Codex, "
                "adapted from PC2005-cloud/dsh-pet (MIT) with true 1.0x seamless loop framing."
            ),
            "spritesheetPath": "spritesheet.webp",
            "frame": {"width": args.frame_size, "height": args.frame_size},
            "fps": 12,
            "defaultAnimation": "idle",
            "animations": animations,
        }
        (args.output_dir / "pet.json").write_text(
            json.dumps(pet_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        validate_bundle(args.output_dir)


if __name__ == "__main__":
    main()
