#!/usr/bin/env python3
"""Build a 9-state multi-act `.codex-pet` spritesheet bundle from transparent VP9 `.webm` clips.

Features (v1.2.0):
- Decodes VP9 alpha channels via ffmpeg (`-c:v libvpx-vp9`) at 12 fps
- Packs 13 curated animations into 9 reactive states with multi-act storytelling:
  * idle: calm breathing/blink -> whale bubbles -> petting orange kitten -> cozy big stretch
  * running: laptop coding -> munching glowing blue Token orbs
  * review: glowing angel halo celebration -> blooming golden fireworks
  * jumping (hover): gentle lead-in red-heart bounce -> shy blush smile
  * waiting: smooth neutral lead-in -> `?` & pastel thought bubbles
  * running-right / running-left: true side-profile alternating-leg run on the same foot baseline
  * failed: red X + cold sweat sigh -> dizzy orbiting stars
  * waving: smooth neutral lead-in -> energetic two-hand wave
- Uses 180x180 tiles (45 cols = 8100x1620, strictly <=8192px GPU limit) matching Orca's default
  180px display size 1:1 (2.0x integer scale on 2x Retina) to eliminate `imageRendering: pixelated`
  nearest-neighbor shimmering
- Uses unified 328x328 stage framing + 1-frame 50% alpha-blend crossfade bridges at clip boundaries
- Supports both high-FPS Orca bundles (default) and standard Codex V1 (`--format codex-v1`, 1536x1872)

Requirements:
  - Python 3.9+, Pillow, NumPy
  - ffmpeg with libvpx-vp9 support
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
    "bubbles": "鲸鱼吐泡泡特效.webm",
    "pet_cat": "撸猫.webm",
    "stretch": "超大伸懒腰.webm",
    "running": "写代码.webm",
    "eat_token": "吃Token.webm",
    "waiting": "工作状态-思考冒泡.webm",
    "review": "工作状态-雀跃庆祝.webm",
    "fireworks": "放烟花.webm",
    "jumping": "点击回应-开心跃动.webm",
    "shy": "点击回应-害羞惊讶.webm",
    "waving": "点击回应-元气挥手.webm",
    "failed": "工作状态-垂头叹气冒汗.webm",
    "dizzy": "碰撞回应-眩晕扶额.webm",
    "run_left_profile": "原地左转奔跑.webm",
}

# Unified 328x328 stage crop box on 640x360 upstream frames (centered at x=320, feet at y~330).
# Keeps character scale and foot baseline identical across all 9 states (including drag/run!).
STAGE_CROP_BOX = (156, 12, 484, 340)


def _sample(start: int, end: int, count: int) -> list[int]:
    if count <= 1:
        return [start]
    return [round(start + (end - start) * i / (count - 1)) for i in range(count)]


# Each Orca v1.2.0 row is a sequence of clean, ghost-free clip segments anchored on the shared
# neutral standing pose so multi-act transitions and state switches stay sharp and smooth:
#   ("clip", clip_key, frame_1idx_list, durations_ms_list, mirror_h)
# Max column budget: 45 frames @ 180x180 = 8100px width (<=8192 GPU-safe).
ORCA_V12_ROWS: list[tuple[str, list[tuple]]] = [
    # Row 0: idle (45 frames, ~7.4s 4-beat daily life theater, zero ghost frames)
    (
        "idle",
        [
            # Act 1: calm breathing + gentle blink (~2.1s)
            ("clip", "idle", [3, 9, 15, 20, 24, 28, 33], [260, 240, 210, 170, 170, 220, 250], False),
            # Act 2: blowing translucent whale bubbles (~1.6s, neutral -> puff -> float -> neutral)
            ("clip", "bubbles", [10, 18, 24, 30, 36, 42, 48, 54, 60, 68, 78, 92], [115] * 12, False),
            # Calm rest beat (~0.55s)
            ("clip", "idle", [3, 10], [280, 260], False),
            # Act 3: cuddling & petting the fluffy orange kitten (~1.7s, neutral -> cuddle -> neutral)
            ("clip", "pet_cat", [6, 13, 20, 28, 36, 46, 56, 66, 74, 80, 88, 96], [130] * 12, False),
            # Act 4: cozy big arms-wide yawn stretch (~1.5s, neutral -> stretch -> neutral)
            ("clip", "stretch", [10, 18, 26, 34, 44, 52, 60, 68, 76, 84, 92, 98], [120] * 12, False),
        ],
    ),
    # Row 1: running-right (18 frames, seamless seam=2.64 true side-profile run right, same foot baseline)
    (
        "running-right",
        [
            ("clip", "run_left_profile", list(range(26, 44)), [82] * 18, True),
        ],
    ),
    # Row 2: running-left (18 frames, seamless seam=2.64 true side-profile run left, same foot baseline)
    (
        "running-left",
        [
            ("clip", "run_left_profile", list(range(26, 44)), [82] * 18, False),
        ],
    ),
    # Row 3: waving (28 frames, smooth lift lead-in -> energetic two-hand greeting -> settle)
    (
        "waving",
        [
            ("clip", "waving", [18, 24, 30, 36], [90, 85, 85, 85], False),
            ("clip", "waving", list(range(44, 68)), [85] * 24, False),
        ],
    ),
    # Row 4: jumping (38 frames, gentle neutral lead-in -> red-heart joy -> shy blush smile -> settle)
    (
        "jumping",
        [
            # Smooth lead-in & joyful red-heart bounce (strictly after f44 cut)
            ("clip", "jumping", [45, 47, 49, 51, 53], [78, 78, 82, 82, 84], False),
            ("clip", "jumping", list(range(54, 68)) + [65, 68, 71, 74, 77], [84] * 19, False),
            # Cute shy blush reaction before gently settling back to standing
            ("clip", "shy", [6, 12, 18, 26, 36, 48, 60, 70, 78, 86, 94, 102, 110, 118], [105] * 14, False),
        ],
    ),
    # Row 5: failed (36 frames, smooth lead-in -> red X & cold sweat sigh -> dizzy orbiting stars -> settle)
    (
        "failed",
        [
            ("clip", "failed", [18, 24, 28], [95, 95, 95], False),
            ("clip", "failed", list(range(31, 47)) + [48, 51, 54], [95] * 19, False),
            ("clip", "dizzy", [6, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 54, 62, 72], [100] * 14, False),
        ],
    ),
    # Row 6: waiting (38 frames, smooth neutral -> head tilt -> `?` & pastel bubbles -> gentle fade out)
    (
        "waiting",
        [
            ("clip", "waiting", [12, 18, 24, 34, 46, 54], [95] * 6, False),
            (
                "clip",
                "waiting",
                list(range(61, 79)) + [76, 72, 68, 64, 78, 84, 90, 96, 101, 106, 110, 114],
                [95] * 30,
                False,
            ),
            ("clip", "waiting", [116, 118], [95, 95], False),
        ],
    ),
    # Row 7: running (45 frames, ~4.7s: smooth laptop coding -> graceful stow -> munching glowing blue Tokens!)
    (
        "running",
        [
            ("clip", "running", [4, 10, 16, 22], [85] * 4, False),
            ("clip", "running", _sample(26, 76, 18), [95] * 18, False),
            ("clip", "running", [90, 104, 112, 118], [90] * 4, False),
            ("clip", "eat_token", [4, 10, 16, 22, 28, 34, 40, 46, 52, 58, 64, 70, 76, 82, 88, 94, 100, 106, 114], [105] * 19, False),
        ],
    ),
    # Row 8: review (45 frames, ~4.6s: neutral -> glowing angel halo -> sparkler twirl -> blooming fireworks -> settle!)
    (
        "review",
        [
            ("clip", "review", [51, 52, 53], [85] * 3, False),
            ("clip", "review", list(range(54, 66)) + [64, 62, 66, 68, 70, 74], [90] * 18, False),
            (
                "clip",
                "fireworks",
                [4, 12, 20, 28, 38, 48, 56, 62, 66, 70, 74, 78, 82, 86, 90, 94, 98, 102, 106, 110, 114, 118, 120, 121],
                [100] * 24,
                False,
            ),
        ],
    ),
]

# Standard Codex V1 slot counts (8x9 grid of 192x208 = 1536x1872):
CODEX_V1_SPECS = [
    ("idle", "idle", [3, 9, 17, 22, 27, 33], False),
    ("running-right", "run_left_profile", [28, 29, 30, 31, 32, 33, 34, 35], True),
    ("running-left", "run_left_profile", [28, 29, 30, 31, 32, 33, 34, 35], False),
    ("waving", "waving", [44, 49, 55, 61], False),
    ("jumping", "jumping", [50, 52, 54, 55, 52], False),
    ("failed", "failed", [31, 34, 37, 40, 43, 46, 41, 36], False),
    ("waiting", "waiting", [62, 66, 70, 74, 78, 70], False),
    ("running", "running", [32, 38, 44, 50, 56, 44], False),
    ("review", "review", [54, 57, 60, 63, 65, 59], False),
]


def download_upstream_clips(target_dir: Path, required_keys: set[str]) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    items = [(k, UPSTREAM_CLIPS[k]) for k in sorted(required_keys)]

    def _fetch(item: tuple[str, str]) -> tuple[str, int]:
        key, fname = item
        dst = target_dir / f"{key}.webm"
        if not dst.exists():
            url = UPSTREAM_WEBM_BASE + urllib.parse.quote(fname)
            urllib.request.urlretrieve(url, dst)
        return key, dst.stat().st_size

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for key, size in pool.map(_fetch, items):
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
    # Remove faint VP9 alpha haze so edges stay crisp on dark and light backgrounds
    arr[arr[:, :, 3] < 20, 3] = 0
    arr[arr[:, :, 3] == 0, :3] = 0
    clean = Image.fromarray(arr, mode="RGBA")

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


def blend_premultiplied(a: Image.Image, b: Image.Image, alpha: float = 0.5) -> Image.Image:
    """Premultiplied-alpha crossfade between two RGBA tiles to prevent dark fringes."""
    aa = np.asarray(a, dtype=np.float32) / 255.0
    bb = np.asarray(b, dtype=np.float32) / 255.0
    a_rgb = aa[:, :, :3] * aa[:, :, 3:4]
    b_rgb = bb[:, :, :3] * bb[:, :, 3:4]
    out_a = aa[:, :, 3:4] * (1.0 - alpha) + bb[:, :, 3:4] * alpha
    out_rgb_pm = a_rgb * (1.0 - alpha) + b_rgb * alpha
    out_rgb = np.where(out_a > 1e-4, out_rgb_pm / np.maximum(out_a, 1e-4), 0.0)
    out = np.concatenate([np.clip(out_rgb, 0.0, 1.0), np.clip(out_a, 0.0, 1.0)], axis=2)
    out_u8 = np.round(out * 255.0).astype(np.uint8)
    out_u8[out_u8[:, :, 3] < 20, 3] = 0
    out_u8[out_u8[:, :, 3] == 0, :3] = 0
    return Image.fromarray(out_u8, mode="RGBA")


def build_orca_row(
    segments: list[tuple],
    get_frames,
    frame_size: int,
) -> tuple[list[Image.Image], list[int]]:
    # First resolve all concrete clip segments, remembering bridge placeholders
    resolved: list[tuple[str, object]] = []
    for seg in segments:
        kind = seg[0]
        if kind == "clip":
            _, clip_key, f1s, durs, mirror = seg
            files = get_frames(clip_key)
            n = len(files)
            tiles = [
                render_clean_tile(files[max(0, min(f1 - 1, n - 1))], frame_size, frame_size, mirror=mirror)
                for f1 in f1s
            ]
            resolved.append(("clip", (tiles, list(durs))))
        elif kind in ("bridge", "wrap_bridge"):
            resolved.append((kind, seg[1]))

    out_tiles: list[Image.Image] = []
    out_durs: list[int] = []
    for idx, (kind, payload) in enumerate(resolved):
        if kind == "clip":
            tiles, durs = payload
            out_tiles.extend(tiles)
            out_durs.extend(durs)
        elif kind == "bridge":
            prev_tile = out_tiles[-1]
            # Look ahead to first tile of next clip segment
            next_tiles, _ = resolved[idx + 1][1]
            out_tiles.append(blend_premultiplied(prev_tile, next_tiles[0], 0.5))
            out_durs.append(int(payload))
        elif kind == "wrap_bridge":
            prev_tile = out_tiles[-1]
            first_tile = out_tiles[0]
            out_tiles.append(blend_premultiplied(prev_tile, first_tile, 0.5))
            out_durs.append(int(payload))
    return out_tiles, out_durs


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

    assert width and height and width <= 8192 and height <= 8192, (
        f"spritesheet {width}x{height} exceeds 8192px GPU texture safety bound"
    )
    if expected_size is not None:
        assert (width, height) == expected_size, f"expected {expected_size}, got {(width, height)}"

    if "frame" in pet_json and "animations" in pet_json:
        fw, fh = pet_json["frame"]["width"], pet_json["frame"]["height"]
        assert width % fw == 0 and height % fh == 0, (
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
    standalone_dir: Path | None = None,
) -> None:
    media_dir.mkdir(parents=True, exist_ok=True)
    # 1. Animated WebP preview of multi-act idle!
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
    if standalone_dir is not None:
        standalone_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(media_dir / "preview.webp", standalone_dir / "idle.webp")

    # 2. 4x3 showcase grid (showing ALL 9 states + 3 bonus acts!)
    showcase = [
        ("idle · 呼吸眨眼", orca_rows["idle"][0][0]),
        ("idle · 吐泡泡", orca_rows["idle"][0][13]),
        ("idle · 撸橘猫", orca_rows["idle"][0][28]),
        ("idle · 伸懒腰", orca_rows["idle"][0][39]),
        ("running · 敲代码", orca_rows["running"][0][10]),
        ("running · 炫 Token", orca_rows["running"][0][35]),
        ("waiting · 思考泡泡", orca_rows["waiting"][0][15]),
        ("review · 光环庆祝", orca_rows["review"][0][10]),
        ("review · 放烟花", orca_rows["review"][0][32]),
        ("jumping · 红心跃动", orca_rows["jumping"][0][12]),
        ("jumping · 害羞脸红", orca_rows["jumping"][0][30]),
        ("run · 侧身左右跑", orca_rows["running-right"][0][4]),
    ]
    cw, ch = 200, 214
    pad = 14
    grid = Image.new("RGBA", (4 * cw + 5 * pad, 3 * ch + 4 * pad), (24, 24, 27, 255))
    draw = ImageDraw.Draw(grid)
    for idx, (label, tile) in enumerate(showcase):
        r, c = divmod(idx, 4)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + pad)
        draw.rounded_rectangle(
            (x0, y0, x0 + cw, y0 + ch), radius=14, fill=(32, 33, 38, 255), outline=(56, 58, 68, 255), width=1
        )
        grid.alpha_composite(tile, (x0 + (cw - tile.width) // 2, y0 + 6))
        # Draw concise ASCII state tag so default bitmap font renders cleanly
        tag = label.split("·")[0].strip()
        sub = ["blink", "bubbles", "pet-cat", "stretch", "coding", "eat-token", "thinking", "halo", "fireworks", "hearts", "shy", "side-run"][idx]
        draw.text((x0 + 12, y0 + ch - 22), f"{tag}: {sub}", fill=(228, 228, 234, 255))
    grid.convert("RGB").save(media_dir / "moods.png", optimize=True)
    print(f"Updated media previews in {media_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 大肥鱼 .codex-pet bundle (v1.2.0)")
    parser.add_argument("--input-dir", type=Path, help="Folder containing <key>.webm source clips")
    parser.add_argument("--decoded-dir", type=Path, help="Optional folder of pre-decoded 12fps PNGs (<clip>/f_0001.png)")
    parser.add_argument(
        "--download-upstream",
        action="store_true",
        help="Download upstream transparent clips from PC2005-cloud/dsh-pet",
    )
    parser.add_argument(
        "--format",
        choices=["orca", "codex-v1"],
        default="orca",
        help="Output spritesheet contract: 'orca' (default 180x180 multi-act) or 'codex-v1' (standard 1536x1872)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("dafeiyu.codex-pet"),
        help="Destination .codex-pet folder",
    )
    parser.add_argument("--pet-id", type=str, default="dafeiyu", help="pet.json id field")
    parser.add_argument("--frame-size", type=int, default=180, help="Square frame size in px for orca format (default: 180)")
    parser.add_argument("--media-dir", type=Path, help="Optional directory to regenerate preview.webp & moods.png")
    parser.add_argument("--standalone-dir", type=Path, help="Optional directory to also refresh standalone/idle.webp")
    args = parser.parse_args()

    if args.format == "codex-v1":
        required_keys = {clip_key for _, clip_key, _, _ in CODEX_V1_SPECS}
    else:
        required_keys = {seg[1] for _, segs in ORCA_V12_ROWS for seg in segs if seg[0] == "clip"}

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        webm_dir = args.input_dir or (tmp_path / "webms")
        if args.download_upstream and not args.decoded_dir:
            print(f"Downloading {len(required_keys)} upstream clips from PC2005-cloud/dsh-pet...")
            download_upstream_clips(webm_dir, required_keys)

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
                "description": "大肥鱼 Q 版 9 态桌宠（V1 标准图集），含侧身左右奔跑、敲代码、思考冒泡、光环庆祝、满屏红心跃动与报错叹气等动作。",
                "spriteVersionNumber": 1,
                "spritesheetPath": "spritesheet.webp",
            }
            (args.output_dir / "pet.json").write_text(
                json.dumps(pet_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            validate_bundle(args.output_dir, expected_size=(1536, 1872))
        else:
            row_tiles: list[tuple[str, list[Image.Image], list[int]]] = []
            for state, segs in ORCA_V12_ROWS:
                tiles, durs = build_orca_row(segs, get_frames, args.frame_size)
                total_s = sum(durs) / 1000.0
                print(f"Packing Orca v1.2 [{state:13s}] -> {len(tiles):2d} frames ({total_s:.2f}s)")
                row_tiles.append((state, tiles, durs))

            cols = max(len(t) for _, t, _ in row_tiles)
            assert cols * args.frame_size <= 8192, f"sheet width {cols * args.frame_size} > 8192"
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
                    "大肥鱼 9 态多幕小剧场桌宠包 v1.2（适配 Orca / Codex）：含吐泡泡、撸猫、伸懒腰、敲代码炫 Token、"
                    "光环+烟花庆祝、红心+害羞悬停与齐平基线侧身奔跑；180×180 原生整数倍防锯齿与中性起手平滑过渡。"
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
                generate_repo_media(orca_rows_map, args.media_dir, args.standalone_dir)


if __name__ == "__main__":
    main()
