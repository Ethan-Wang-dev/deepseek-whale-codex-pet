#!/usr/bin/env python3
"""Build a 9-state reactive `.codex-pet` spritesheet bundle from transparent VP9 `.webm` clips.

Features:
- Decodes VP9 alpha channels via ffmpeg (`-c:v libvpx-vp9`) at true 1.0x speed (12 fps)
- Uses verified cut-free seamless / ping-pong loops with subtle ease-in/ease-out turnaround pacing
- Applies a unified stage crop box across all 9 states so character scale and foot baseline stay
  rock-steady with zero scale-popping during state transitions
- Supports both high-FPS Orca bundles (default, 200x200 tiles, GPU-safe <=8192px) and standard
  Codex V1 bundles (`--format codex-v1`, 1536x1872, 8x9 grid of 192x208 tiles)
- Validates the resulting `pet.json` + RIFF/VP8X WebP spritesheet against Orca / Codex rules

Requirements:
  - Python 3.9+, Pillow, NumPy
  - ffmpeg with libvpx-vp9 support

Usage:
  python3 scripts/build_bundle.py --input-dir ./webm_clips --output-dir ./dafeiyu.codex-pet
  python3 scripts/build_bundle.py --download-upstream --output-dir ./dafeiyu.codex-pet
  python3 scripts/build_bundle.py --download-upstream --format codex-v1 --output-dir ./dafeiyu-v1.codex-pet
"""

from __future__ import annotations

import argparse
import concurrent.futures
import glob
import json
import shutil
import struct
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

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
    "run_left_profile": "原地左转奔跑.webm",
}

# Unified 328x328 stage crop box on 640x360 upstream frames (centered at x=320, feet at y~330).
# Using a single shared stage across all 9 states eliminates character scale popping and baseline
# jumps when switching between idle, coding, waiting, review, jumping, and dragging.
STAGE_CROP_BOX = (156, 12, 484, 340)

# Curated, cut-free 1-indexed frame windows verified on 12fps decoded upstream clips:
# (state_name, clip_key, loop_mode, start_1idx, end_1idx, base_ms, turnaround_extra_ms, mirror_h)
# Note: upstream `drag` naturally leans left, so `running-right` mirrors it and `running-left` keeps original.
ORCA_ROW_SPECS = [
    ("idle", "idle", "seamless", 3, 33, 110, 0, False),           # 31f: calm breathing + gentle blink
    ("running-right", "drag", "pingpong", 36, 48, 82, 16, True),  # 24f: right-drag dangling kicks
    ("running-left", "drag", "pingpong", 36, 48, 82, 16, False),  # 24f: left-drag dangling kicks
    ("waving", "waving", "seamless", 44, 67, 85, 0, False),       # 24f: energetic two-hand wave
    ("jumping", "jumping", "pingpong", 54, 67, 82, 20, False),    # 26f: joyful bounce with red hearts
    ("failed", "failed", "pingpong", 31, 46, 95, 22, False),      # 30f: sighing with red X & cold sweat
    ("waiting", "waiting", "pingpong", 61, 78, 95, 20, False),    # 34f: thinking with ? & bubbles
    ("running", "running", "seamless", 31, 61, 85, 0, False),     # 31f: coding on laptop
    ("review", "review", "pingpong", 54, 65, 86, 22, False),      # 22f: glowing halo celebration
]

# Standard Codex V1 slot counts (8x9 grid of 192x208 = 1536x1872):
# (state_name, clip_key, explicit_1idx_frames, mirror_h)
# Note: `run_left_profile` is a true side-profile left-running cycle (`running-right` mirrors it).
CODEX_V1_SPECS = [
    ("idle", "idle", [3, 9, 17, 22, 27, 33], False),                                # 6f: open -> gentle blink -> open
    ("running-right", "run_left_profile", [28, 29, 30, 31, 32, 33, 34, 35], True),  # 8f: side-profile run right
    ("running-left", "run_left_profile", [28, 29, 30, 31, 32, 33, 34, 35], False),  # 8f: side-profile run left
    ("waving", "waving", [44, 49, 55, 61], False),                                  # 4f: upbeat two-hand wave
    ("jumping", "jumping", [55, 58, 61, 64, 60], False),                            # 5f: full-heart happy bounce
    ("failed", "failed", [31, 34, 37, 40, 43, 46, 41, 36], False),                  # 8f: red X + cold sweat sigh
    ("waiting", "waiting", [62, 66, 70, 74, 78, 70], False),                        # 6f: ? + floating thought bubbles
    ("running", "running", [32, 38, 44, 50, 56, 44], False),                        # 6f: typing on laptop
    ("review", "review", [54, 57, 60, 63, 65, 59], False),                          # 6f: glowing angel halo cheer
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
    existing = sorted(Path(p) for p in glob.glob(str(frame_dir / "f_*.png")))
    if existing:
        return existing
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


def build_frame_indices_and_durations(
    mode: str, start_1idx: int, end_1idx: int, base_ms: int, turnaround_extra_ms: int, total_available: int
) -> tuple[list[int], list[int]]:
    lo = max(1, min(start_1idx, total_available))
    hi = max(lo, min(end_1idx, total_available))
    if mode == "pingpong" and hi > lo:
        fwd = list(range(lo, hi + 1))
        rev = list(range(hi - 1, lo, -1))
        seq = fwd + rev
        durations = [base_ms] * len(seq)
        if turnaround_extra_ms > 0:
            # Ease turnaround apex frames so reverse motion feels elastic instead of robotic
            apex = len(fwd) - 1
            durations[0] += turnaround_extra_ms
            durations[apex] += turnaround_extra_ms
            if apex - 1 > 0:
                durations[apex - 1] += turnaround_extra_ms // 2
            if apex + 1 < len(seq):
                durations[apex + 1] += turnaround_extra_ms // 2
        return [i - 1 for i in seq], durations
    seq = list(range(lo, hi + 1))
    return [i - 1 for i in seq], [base_ms] * len(seq)


def render_clean_tile(
    frame_path: Path,
    tile_w: int,
    tile_h: int,
    mirror: bool,
    crop_box: tuple[int, int, int, int] = STAGE_CROP_BOX,
    bottom_pad_px: int = 4,
) -> Image.Image:
    im = Image.open(frame_path).convert("RGBA")
    crop = im.crop(crop_box)
    if mirror:
        crop = ImageOps.mirror(crop)

    arr = np.array(crop)
    # Remove faint VP9 alpha haze / semi-transparent edge dust so both dark and light themes stay crisp
    arr[arr[:, :, 3] < 20, 3] = 0
    arr[arr[:, :, 3] == 0, :3] = 0
    clean = Image.fromarray(arr, mode="RGBA")

    # Fit inside (tile_w, tile_h - bottom_pad_px) preserving aspect ratio and anchoring feet near bottom
    target_w = tile_w
    target_h = tile_h - bottom_pad_px
    scale = min(target_w / clean.width, target_h / clean.height)
    new_w = max(1, round(clean.width * scale))
    new_h = max(1, round(clean.height * scale))
    resized = clean.resize((new_w, new_h), Image.Resampling.LANCZOS)

    tile = Image.new("RGBA", (tile_w, tile_h), (0, 0, 0, 0))
    ox = (tile_w - new_w) // 2
    oy = tile_h - bottom_pad_px - new_h
    tile.paste(resized, (ox, oy))
    return tile


def validate_bundle(bundle_dir: Path, expected_size: tuple[int, int] | None = None) -> None:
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

    if expected_size is not None:
        assert (width, height) == expected_size, f"expected {expected_size}, got {(width, height)}"

    if "frame" in pet_json and "animations" in pet_json:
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
    else:
        print(f"Validated {bundle_dir}: {width}x{height} ({len(data)/1024:.1f} KB)")


def generate_repo_media(
    orca_rows: dict[str, tuple[list[Image.Image], list[int]]],
    media_dir: Path,
) -> None:
    media_dir.mkdir(parents=True, exist_ok=True)
    # 1. Animated WebP preview of idle
    idle_tiles, idle_durs = orca_rows["idle"]
    idle_tiles[0].save(
        media_dir / "preview.webp",
        save_all=True,
        append_images=idle_tiles[1:],
        duration=idle_durs,
        loop=0,
        lossless=False,
        quality=90,
        method=4,
    )

    # 2. 3x3 moods grid preview
    grid_items = [
        ("idle", "idle · 待机呼吸"),
        ("running", "running · 写代码"),
        ("waiting", "waiting · 思考冒泡"),
        ("review", "review · 光环庆祝"),
        ("jumping", "jumping · 悬停爱心"),
        ("waving", "waving · 元气招手"),
        ("running-right", "running-right · 右拖"),
        ("running-left", "running-left · 左拖"),
        ("failed", "failed · 报错叹气"),
    ]
    cw, ch = 220, 236
    pad = 16
    grid = Image.new("RGBA", (3 * cw + 4 * pad, 3 * ch + 4 * pad), (24, 24, 27, 255))
    draw = ImageDraw.Draw(grid)
    for idx, (state, label) in enumerate(grid_items):
        r, c = divmod(idx, 3)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + pad)
        draw.rounded_rectangle(
            (x0, y0, x0 + cw, y0 + ch), radius=14, fill=(32, 33, 38, 255), outline=(56, 58, 68, 255), width=1
        )
        tiles, _ = orca_rows[state]
        # Pick representative peak frame (hero pose with open eyes / bright props)
        rep = tiles[0] if state in ("idle", "running", "waving") else tiles[len(tiles) // 4]
        grid.alpha_composite(rep, (x0 + (cw - rep.width) // 2, y0 + 8))
        draw.text((x0 + 14, y0 + ch - 24), state, fill=(228, 228, 234, 255))
    grid.convert("RGB").save(media_dir / "moods.png", optimize=True)
    print(f"Updated media previews in {media_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 大肥鱼 .codex-pet bundle")
    parser.add_argument("--input-dir", type=Path, help="Folder containing <key>.webm source clips")
    parser.add_argument("--decoded-dir", type=Path, help="Optional folder of pre-decoded 12fps PNGs (<clip>/f_0001.png)")
    parser.add_argument(
        "--download-upstream",
        action="store_true",
        help="Download MIT source clips from PC2005-cloud/dsh-pet",
    )
    parser.add_argument(
        "--format",
        choices=["orca", "codex-v1"],
        default="orca",
        help="Output spritesheet contract: 'orca' (smooth high-FPS 200x200) or 'codex-v1' (standard 1536x1872)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("dafeiyu.codex-pet"),
        help="Destination .codex-pet folder",
    )
    parser.add_argument("--pet-id", type=str, default="dafeiyu", help="pet.json id field")
    parser.add_argument("--frame-size", type=int, default=200, help="Square frame size in px for orca format (default: 200)")
    parser.add_argument("--media-dir", type=Path, help="Optional directory to also regenerate preview.webp & moods.png")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        webm_dir = args.input_dir or (tmp_path / "webms")
        if args.download_upstream and not args.decoded_dir:
            print("Downloading MIT source clips from PC2005-cloud/dsh-pet...")
            download_upstream_clips(webm_dir)

        decoded_cache: dict[str, list[Path]] = {}

        def get_frames(clip_key: str) -> list[Path]:
            if clip_key not in decoded_cache:
                if args.decoded_dir:
                    fdir = args.decoded_dir / clip_key
                    files = sorted(Path(p) for p in glob.glob(str(fdir / "f_*.png")))
                    if not files:
                        raise FileNotFoundError(f"No decoded frames in {fdir}")
                    decoded_cache[clip_key] = files
                else:
                    clip_path = webm_dir / f"{clip_key}.webm"
                    if not clip_path.exists():
                        raise FileNotFoundError(f"Missing clip: {clip_path}")
                    decoded_cache[clip_key] = decode_clip_12fps(clip_path, tmp_path / f"frames_{clip_key}")
            return decoded_cache[clip_key]

        if args.output_dir.exists():
            shutil.rmtree(args.output_dir)
        args.output_dir.mkdir(parents=True, exist_ok=True)

        if args.format == "codex-v1":
            cols, rows, fw, fh = 8, 9, 192, 208
            sheet = Image.new("RGBA", (cols * fw, rows * fh), (0, 0, 0, 0))
            for row_idx, (state, clip_key, frame_1idxs, mirror) in enumerate(CODEX_V1_SPECS):
                files = get_frames(clip_key)
                print(f"Packing V1 row {row_idx} [{state}] <- {clip_key} frames={frame_1idxs} mirror={mirror}")
                for col_idx, f1 in enumerate(frame_1idxs):
                    tile = render_clean_tile(files[f1 - 1], fw, fh, mirror=mirror, bottom_pad_px=6)
                    sheet.paste(tile, (col_idx * fw, row_idx * fh))
            sheet.save(args.output_dir / "spritesheet.webp", format="WEBP", quality=92, method=5)
            pet_json = {
                "id": args.pet_id,
                "displayName": "大肥鱼",
                "description": "大肥鱼 9 态响应式桌宠包（标准 V1 图集），基于开源社区素材改编，统一站姿基线与平滑循环。",
                "spriteVersionNumber": 1,
                "spritesheetPath": "spritesheet.webp",
            }
            (args.output_dir / "pet.json").write_text(
                json.dumps(pet_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            validate_bundle(args.output_dir, expected_size=(1536, 1872))
        else:
            row_tiles: list[tuple[str, list[Image.Image], list[int]]] = []
            for state, clip_key, mode, s1, e1, base_ms, extra_ms, mirror in ORCA_ROW_SPECS:
                files = get_frames(clip_key)
                idxs, durs = build_frame_indices_and_durations(mode, s1, e1, base_ms, extra_ms, len(files))
                print(
                    f"Packing Orca [{state:13s}] <- {clip_key:7s} ({mode:8s} f{s1}..f{e1}, {len(idxs)}f, base={base_ms}ms, mirror={mirror})"
                )
                tiles = [render_clean_tile(files[i], args.frame_size, args.frame_size, mirror=mirror) for i in idxs]
                row_tiles.append((state, tiles, durs))

            cols = max(len(t) for _, t, _ in row_tiles)
            sheet = Image.new("RGBA", (cols * args.frame_size, len(row_tiles) * args.frame_size), (0, 0, 0, 0))
            animations: dict[str, dict] = {}
            orca_rows_map: dict[str, tuple[list[Image.Image], list[int]]] = {}
            for row_idx, (state, tiles, durs) in enumerate(row_tiles):
                for col_idx, tile in enumerate(tiles):
                    sheet.paste(tile, (col_idx * args.frame_size, row_idx * args.frame_size))
                animations[state] = {
                    "row": row_idx,
                    "frames": len(tiles),
                    "frameDurationsMs": durs,
                }
                orca_rows_map[state] = (tiles, durs)

            sheet.save(args.output_dir / "spritesheet.webp", format="WEBP", quality=90, method=4)
            pet_json = {
                "id": args.pet_id,
                "displayName": "大肥鱼",
                "description": (
                    "大肥鱼 9 态响应式桌宠包（适配 Orca / Codex），改编自 PC2005-cloud/dsh-pet（代码 MIT，形象 CC BY-NC-SA 4.0），"
                    "统一基线防跳帧、1.0× 原速无缝循环与平滑过渡。"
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
            if args.media_dir:
                generate_repo_media(orca_rows_map, args.media_dir)


if __name__ == "__main__":
    main()
