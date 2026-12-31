#!/usr/bin/env python3
"""
MeowBall Tuxedo Cursor Pack Generator (Studio Artwork Edition)
--------------------------------------------------------------
Extracts the high-resolution sprites from ./assets/meowball_reference.jpg
using exterior flood-fill background matting (preserving 100% of pure-white
Tuxedo fur), animates each of the 5 cursor states with smooth Live2D-style
continuous deformation & articulated parts, packs them into authentic 64x64
Windows .ani (RIFF/ACON + 32-bit BGRA DIB) and .cur files, exports visual
previews (PNG sheet, animated GIF, interactive HTML demo), and validates
every output cursor via Win32 API.

Outputs in ./MeowBall_Tuxedo_Cursor/:
  - MeowBall_Normal.ani  (6 frames, 12 FPS, hotspot 5,5)
  - MeowBall_Link.ani    (4 frames, 10 FPS, hotspot 5,5)
  - MeowBall_Working.ani (8 frames, 12 FPS, hotspot 32,32)
  - MeowBall_Help.ani    (4 frames, 10 FPS, hotspot 5,5)
  - MeowBall_Text.cur    (static,            hotspot auto-centered on I-beam)
"""

from __future__ import annotations

import base64
import ctypes
import io
import json
import math
import struct
from collections import deque
from ctypes import wintypes
from pathlib import Path
from typing import Callable, Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SIZE = 64
OUT_DIR = Path("MeowBall_Tuxedo_Cursor")
PREVIEW_DIR = Path("preview")
REF_IMAGE_PATH = Path("assets/meowball_reference.jpg")

LIGHT_BG = (243, 245, 250)  # Background color of top light panel in reference


# ---------------------------------------------------------------------------
# Section A: Windows Binary .cur & .ani Packers (Pure Python struct)
# ---------------------------------------------------------------------------


def encode_cur_dib(img: Image.Image, hotspot_x: int, hotspot_y: int) -> bytes:
    """Encode an RGBA Pillow image into an uncompressed 32-bit BGRA Windows .cur."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    pixels = rgba.load()
    xor_rows = bytearray()
    and_stride = ((w + 31) // 32) * 4
    and_rows = bytearray()

    for y in range(h - 1, -1, -1):
        and_row = bytearray(and_stride)
        for x in range(w):
            r, g, b, a = pixels[x, y]
            if a == 0:
                xor_rows.extend((0, 0, 0, 0))
                and_row[x // 8] |= 1 << (7 - (x % 8))
            else:
                xor_rows.extend((b, g, r, a))
        and_rows.extend(and_row)

    dib_header = struct.pack(
        "<IiiHHIIiiII",
        40,
        w,
        h * 2,
        1,
        32,
        0,
        len(xor_rows) + len(and_rows),
        0,
        0,
        0,
        0,
    )
    dib_data = dib_header + bytes(xor_rows) + bytes(and_rows)
    w_byte = 0 if w == 256 else w
    h_byte = 0 if h == 256 else h

    icondir = struct.pack("<HHH", 0, 2, 1)
    icondir_entry = struct.pack(
        "<BBBBHHII",
        w_byte,
        h_byte,
        0,
        0,
        hotspot_x,
        hotspot_y,
        len(dib_data),
        22,
    )
    return icondir + icondir_entry + dib_data


def _riff_chunk(tag: bytes, payload: bytes) -> bytes:
    pad = b"\x00" if (len(payload) % 2 == 1) else b""
    return tag + struct.pack("<I", len(payload)) + payload + pad


def _riff_list(list_type: bytes, subchunks: Sequence[bytes]) -> bytes:
    return _riff_chunk(b"LIST", list_type + b"".join(subchunks))


def encode_ani(
    frames: Sequence[Image.Image],
    hotspot: tuple[int, int],
    jif_rate: int,
    title: str,
    author: str = "MeowBall Tuxedo Cursor",
) -> bytes:
    """Pack a sequence of RGBA images into a Windows RIFF/ACON .ani file."""
    hx, hy = hotspot
    cur_blobs = [encode_cur_dib(f, hx, hy) for f in frames]
    n_frames = len(cur_blobs)

    info_chunk = _riff_list(
        b"INFO",
        [
            _riff_chunk(b"INAM", title.encode("ascii", errors="ignore") + b"\x00"),
            _riff_chunk(b"IART", author.encode("ascii", errors="ignore") + b"\x00"),
        ],
    )
    anih_payload = struct.pack("<9I", 36, n_frames, n_frames, 0, 0, 0, 0, jif_rate, 0x00000001)
    icon_chunks = [_riff_chunk(b"icon", blob) for blob in cur_blobs]

    body = b"ACON" + info_chunk + _riff_chunk(b"anih", anih_payload) + _riff_list(b"fram", icon_chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


# ---------------------------------------------------------------------------
# Section B: Exterior Flood-Fill Extraction & Edge Defringing
# ---------------------------------------------------------------------------


def _bg_dist(r: int, g: int, b: int) -> int:
    return max(abs(r - LIGHT_BG[0]), abs(g - LIGHT_BG[1]), abs(b - LIGHT_BG[2]))


def extract_rgba_from_light(
    ref_rgb: Image.Image,
    box: tuple[int, int, int, int],
    threshold: int = 28,
    extra_bg_seeds: Sequence[tuple[int, int]] = (),
) -> Image.Image:
    """
    Remove ONLY exterior light background via BFS flood-fill from crop borders
    (plus any optional enclosed exterior pocket seeds), keeping 100% of pure-white
    fur inside dark outlines completely opaque, with soft edge defringing!
    """
    crop = ref_rgb.crop(box).convert("RGBA")
    w, h = crop.size
    px = crop.load()

    is_bg = [[False] * w for _ in range(h)]
    q: deque[tuple[int, int]] = deque()

    def try_seed(sx: int, sy: int) -> None:
        if 0 <= sx < w and 0 <= sy < h and not is_bg[sy][sx]:
            r, g, b, _ = px[sx, sy]
            if _bg_dist(r, g, b) < threshold:
                is_bg[sy][sx] = True
                q.append((sx, sy))

    for x in range(w):
        try_seed(x, 0)
        try_seed(x, h - 1)
    for y in range(h):
        try_seed(0, y)
        try_seed(w - 1, y)
    for sx, sy in extra_bg_seeds:
        try_seed(sx, sy)

    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not is_bg[ny][nx]:
                r, g, b, _ = px[nx, ny]
                if _bg_dist(r, g, b) < threshold:
                    is_bg[ny][nx] = True
                    q.append((nx, ny))

    # Clear background pixels
    for y in range(h):
        for x in range(w):
            if is_bg[y][x]:
                px[x, y] = (0, 0, 0, 0)

    # Softly defringe 1px anti-aliased boundary pixels blending into LIGHT_BG
    # (un-premultiply RGB away from LIGHT_BG so there's zero pale halo on dark mode)
    edge_updates: list[tuple[int, int, tuple[int, int, int, int]]] = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if is_bg[y][x]:
                continue
            if is_bg[y - 1][x] or is_bg[y + 1][x] or is_bg[y][x - 1] or is_bg[y][x + 1]:
                r, g, b, _ = px[x, y]
                d = _bg_dist(r, g, b)
                if d < 95:
                    # Estimate coverage alpha from distance to LIGHT_BG
                    a = max(0, min(255, int(((d - 16) / 79.0) * 255)))
                    if a < 18:
                        edge_updates.append((x, y, (0, 0, 0, 0)))
                    else:
                        af = a / 255.0
                        nr = max(0, min(255, int((r - LIGHT_BG[0] * (1.0 - af)) / af)))
                        ng = max(0, min(255, int((g - LIGHT_BG[1] * (1.0 - af)) / af)))
                        nb = max(0, min(255, int((b - LIGHT_BG[2] * (1.0 - af)) / af)))
                        edge_updates.append((x, y, (nr, ng, nb, a)))

    for x, y, rgba in edge_updates:
        px[x, y] = rgba

    return crop


def extract_component(rgba: Image.Image, seed_box: tuple[int, int, int, int]) -> Image.Image:
    """Keep only opaque pixels connected to any opaque pixel inside seed_box."""
    w, h = rgba.size
    px = rgba.load()
    keep = [[False] * w for _ in range(h)]
    q: deque[tuple[int, int]] = deque()
    x0, y0, x1, y1 = seed_box
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            if px[x, y][3] > 20 and not keep[y][x]:
                keep[y][x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not keep[ny][nx] and px[nx, ny][3] > 20:
                keep[ny][nx] = True
                q.append((nx, ny))

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for y in range(h):
        for x in range(w):
            if keep[y][x]:
                opx[x, y] = px[x, y]
    return out


def trim_rgba(img: Image.Image, pad: int = 2) -> Image.Image:
    bbox = img.getbbox()
    if not bbox:
        return img
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(img.width, bbox[2] + pad)
    y1 = min(img.height, bbox[3] + pad)
    return img.crop((x0, y0, x1, y1))


def warp_rgba(
    img: Image.Image,
    inv_map: Callable[[float, float], tuple[float, float]],
) -> Image.Image:
    """
    Smooth bilinear inverse-warp on an RGBA image for seamless Live2D-style
    limb & tail animation without cutting/tearing outlines!
    """
    w, h = img.size
    src = img.load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dst = out.load()

    for y in range(h):
        for x in range(w):
            sx, sy = inv_map(float(x), float(y))
            if sx < 0.0 or sy < 0.0 or sx >= w - 1.001 or sy >= h - 1.001:
                continue
            ix = int(sx)
            iy = int(sy)
            fx = sx - ix
            fy = sy - iy

            p00 = src[ix, iy]
            p10 = src[ix + 1, iy]
            p01 = src[ix, iy + 1]
            p11 = src[ix + 1, iy + 1]

            if p00[3] == 0 and p10[3] == 0 and p01[3] == 0 and p11[3] == 0:
                continue

            w00 = (1.0 - fx) * (1.0 - fy)
            w10 = fx * (1.0 - fy)
            w01 = (1.0 - fx) * fy
            w11 = fx * fy

            a = w00 * p00[3] + w10 * p10[3] + w01 * p01[3] + w11 * p11[3]
            if a < 1.0:
                continue

            # Premultiplied alpha bilinear interpolation prevents dark fringes
            r = (w00 * p00[0] * p00[3] + w10 * p10[0] * p10[3] + w01 * p01[0] * p01[3] + w11 * p11[0] * p11[3]) / a
            g = (w00 * p00[1] * p00[3] + w10 * p10[1] * p10[3] + w01 * p01[1] * p01[3] + w11 * p11[1] * p11[3]) / a
            b = (w00 * p00[2] * p00[3] + w10 * p10[2] * p10[3] + w01 * p01[2] * p01[3] + w11 * p11[2] * p11[3]) / a
            dst[x, y] = (
                max(0, min(255, int(round(r)))),
                max(0, min(255, int(round(g)))),
                max(0, min(255, int(round(b)))),
                max(0, min(255, int(round(a)))),
            )
    return out


def finalize_64(hi_img: Image.Image, add_rim: bool = True, rim_opacity: float = 0.78) -> Image.Image:
    """Downsample high-res canvas to 64x64 with LANCZOS and crisp white sticker rim."""
    img = hi_img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    if not add_rim:
        return img

    alpha = img.getchannel("A")
    dilated = alpha.filter(ImageFilter.MaxFilter(3))
    rim_alpha = dilated.point(lambda a: int(a * rim_opacity))
    rim = Image.new("RGBA", (SIZE, SIZE), (255, 255, 255, 255))
    rim.putalpha(rim_alpha)
    rim.alpha_composite(img)
    return rim


def draw_sparkle(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    color: tuple[int, int, int, int],
    angle_deg: float = 0.0,
) -> None:
    pts = []
    inner = r * 0.28
    a0 = math.radians(angle_deg)
    for i in range(8):
        rad = r if i % 2 == 0 else inner
        ang = a0 + i * math.pi / 4
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, fill=color)


def paste_centered(
    dst: Image.Image,
    src: Image.Image,
    cx: float,
    cy: float,
    angle_deg: float = 0.0,
    scale_xy: tuple[float, float] = (1.0, 1.0),
) -> None:
    layer = src
    sx, sy = scale_xy
    if abs(sx - 1.0) > 0.005 or abs(sy - 1.0) > 0.005:
        nw = max(1, int(round(layer.width * sx)))
        nh = max(1, int(round(layer.height * sy)))
        layer = layer.resize((nw, nh), Image.Resampling.LANCZOS)
    if abs(angle_deg) > 0.05:
        layer = layer.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    dst.alpha_composite(layer, (int(round(cx - layer.width / 2)), int(round(cy - layer.height / 2))))


# ---------------------------------------------------------------------------
# Section C: Build the 5 Animated Cursors from User's High-Res Artwork
# ---------------------------------------------------------------------------


def build_all_cursors(ref_rgb: Image.Image) -> tuple[list[tuple[str, list[Image.Image], tuple[int, int], int]], tuple[int, int]]:
    # 1. Extract standalone components from Light Panel
    link_raw = extract_rgba_from_light(ref_rgb, (307, 95, 520, 313))
    yarn_ball = trim_rgba(extract_component(link_raw, (15, 15, 58, 58)), pad=1)
    link_cat = trim_rgba(extract_component(link_raw, (90, 90, 160, 160)), pad=2)

    help_raw = extract_rgba_from_light(ref_rgb, (825, 95, 1041, 311))
    help_cat = trim_rgba(extract_component(help_raw, (90, 90, 155, 165)), pad=2)
    help_q = trim_rgba(extract_component(help_raw, (165, 25, 195, 75)), pad=2)

    work_raw = extract_rgba_from_light(ref_rgb, (597, 125, 792, 274))
    work_ball = trim_rgba(extract_component(work_raw, (60, 60, 90, 90)), pad=1)
    work_cat = trim_rgba(extract_component(work_raw, (125, 50, 170, 100)), pad=2)

    # Normal: separate the tiny contact between left ear & yarn ball so ball rotates independently!
    norm_raw = extract_rgba_from_light(ref_rgb, (43, 89, 266, 309))
    norm_cat_only = norm_raw.copy()
    nc_px = norm_cat_only.load()
    # Mask out the circular yarn ball at top-left (center ~(43, 44), radius ~29) & tiny sparkle
    for y in range(norm_cat_only.height):
        for x in range(norm_cat_only.width):
            if (x - 43.0) ** 2 + (y - 44.0) ** 2 <= 30.2**2 or (x < 30 and y < 30):
                nc_px[x, y] = (0, 0, 0, 0)
    # Keep only the cat body (drop tiny stray dust dots at far right)
    norm_cat = extract_component(norm_cat_only, (100, 100, 155, 155))

    # Text: full crisp I-beam + sleeping cat + mini yarn ball
    text_raw = extract_rgba_from_light(ref_rgb, (1107, 104, 1299, 311))
    text_sprite = trim_rgba(text_raw, pad=2)

    # =======================================================================
    # 1) MeowBall_Normal.ani — 6 frames, 12 FPS, hotspot (5, 5)
    #    Smooth 4-legged walking gait + wagging tail + bouncing body + spinning ball!
    # =======================================================================
    normal_frames: list[Image.Image] = []
    n_norm = 6
    for k in range(n_norm):
        phase = k / n_norm
        ang = phase * 2.0 * math.pi
        s1 = math.sin(ang)
        c1 = math.cos(ang)
        bounce = -abs(s1) * 3.2

        # Continuous Live2D warp on the 4-legged Tuxedo cat!
        # Coordinates in norm_cat (223x220):
        #   - Front-left leg:  x ~ 58..92,  y > 142
        #   - Front-right leg: x ~ 92..126, y > 148
        #   - Back-left leg:   x ~ 126..162, y > 148
        #   - Back-right leg:  x ~ 162..204, y > 138
        #   - Tail:            x > 164, y < 142
        def norm_inv_map(x: float, y: float, _s1: float = s1, _c1: float = c1, _b: float = bounce) -> tuple[float, float]:
            # Subtle joyful body bounce
            sy = y - _b
            sx = x

            # Tail wagging smoothly around tail root (170, 134)
            if x > 162.0 and y < 146.0:
                tx = max(0.0, (x - 162.0) / 48.0)
                ty = max(0.0, (146.0 - y) / 90.0)
                wt = min(1.0, (tx * 0.7 + ty * 0.6)) ** 1.4
                wag = _s1 * 9.5 * wt
                sx -= wag
                sy -= abs(_s1) * 2.5 * wt

            # 4-Legged alternating diagonal trot stride!
            if y > 138.0:
                # Smooth vertical blend from hip line (138) down to paws (202)
                leg_t = min(1.0, (y - 138.0) / 56.0) ** 1.25
                # Gaussian spatial weights for each of the 4 legs (diagonal pairs move together!)
                w_fl = math.exp(-((x - 74.0) / 22.0) ** 2)   # Front-left paw
                w_fr = math.exp(-((x - 110.0) / 20.0) ** 2)  # Front-right paw
                w_bl = math.exp(-((x - 144.0) / 20.0) ** 2)  # Back-left paw
                w_br = math.exp(-((x - 182.0) / 24.0) ** 2)  # Back-right paw

                # Diagonal pair A (FL + BR): phase 0; Diagonal pair B (FR + BL): phase pi
                dx_a = _c1 * 8.5
                dy_a = max(0.0, _s1) * 7.5
                dx_b = -_c1 * 8.5
                dy_b = max(0.0, -_s1) * 7.5

                dx = (w_fl + w_br) * dx_a + (w_fr + w_bl) * dx_b
                dy = (w_fl + w_br) * dy_a + (w_fr + w_bl) * dy_b
                sx -= dx * leg_t
                sy += dy * leg_t  # positive sy in inverse map lifts paw UP!

            return sx, sy

        warped_cat = warp_rgba(norm_cat, norm_inv_map)

        canvas = Image.new("RGBA", (228, 228), (0, 0, 0, 0))
        canvas.alpha_composite(warped_cat, (4, 6))

        # Subtle speed dashes behind hind paws on alternating frames
        d = ImageDraw.Draw(canvas)
        if k % 2 == 0:
            d.rounded_rectangle((196, 198, 218, 203), radius=2, fill=(255, 222, 130, 220))
            d.rounded_rectangle((204, 208, 222, 212), radius=2, fill=(255, 255, 255, 200))

        # Rotating yarn ball at top-left kissing hotspot (5, 5) on 64x64 -> center ~(42, 42)
        ball_bob = math.sin(ang * 2.0 + 0.5) * 2.2
        paste_centered(canvas, yarn_ball, cx=43.0, cy=43.0 + ball_bob, angle_deg=-phase * 360.0)
        # Tiny crisp sparkle glint right near hotspot (5, 5)
        sp_r = 8.5 if k % 2 == 0 else 6.0
        draw_sparkle(d, 17.0, 17.0, sp_r, (255, 245, 200, 235), angle_deg=k * 15)

        normal_frames.append(finalize_64(canvas, add_rim=True, rim_opacity=0.78))

    # =======================================================================
    # 2) MeowBall_Link.ani — 4 frames, 10 FPS, hotspot (5, 5)
    #    Cat playfully lunges & bats the yarn ball with its raised white paw!
    # =======================================================================
    link_frames: list[Image.Image] = []
    link_poses = [
        # (cat_dx, cat_dy, cat_rot, ball_dx, ball_dy, ball_sq, ball_rot, spark)
        (0.0, 0.0, 0.0, 0.0, 0.0, (1.00, 1.00), 0.0, 0),
        (-6.0, -5.0, 5.5, -2.5, -2.5, (1.10, 0.90), -25.0, 1),
        (-2.5, -2.0, 2.5, -4.0, -4.5, (0.93, 1.08), -50.0, 2),
        (1.5, 1.5, -1.5, -0.8, -0.8, (1.00, 1.00), -15.0, 0),
    ]
    for k, (cdx, cdy, crot, bdx, bdy, bsq, brot, spark) in enumerate(link_poses):
        canvas = Image.new("RGBA", (228, 228), (0, 0, 0, 0))
        paste_centered(canvas, link_cat, cx=132.0 + cdx, cy=130.0 + cdy, angle_deg=crot)
        paste_centered(canvas, yarn_ball, cx=42.0 + bdx, cy=42.0 + bdy, angle_deg=brot, scale_xy=bsq)

        d = ImageDraw.Draw(canvas)
        if spark == 1:
            draw_sparkle(d, 74.0, 28.0, 10.0, (255, 214, 78, 255))
            draw_sparkle(d, 22.0, 74.0, 7.5, (255, 134, 178, 255))
        elif spark == 2:
            draw_sparkle(d, 78.0, 20.0, 8.0, (255, 236, 150, 240))
            draw_sparkle(d, 16.0, 18.0, 7.0, (255, 255, 255, 230))

        link_frames.append(finalize_64(canvas, add_rim=True, rim_opacity=0.78))

    # =======================================================================
    # 3) MeowBall_Working.ani — 8 frames, 12 FPS, hotspot (32, 32)
    #    Spinning yarn ball in center + rotating dashed circular arrow +
    #    orbiting extracted mini Tuxedo cat!
    # =======================================================================
    working_frames: list[Image.Image] = []
    n_work = 8
    orbit_r = 68.0
    ring_r = 60.0
    for k in range(n_work):
        angle_deg = k * 45.0  # clockwise orbit step
        rad = math.radians(angle_deg)
        canvas = Image.new("RGBA", (228, 228), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas)
        cx, cy = 114.0, 114.0

        # Clean dashed circular arrow matching user's exact style!
        ring_col = (176, 184, 202, 235)
        bbox = (cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r)
        # Draw 6 crisp dashes trailing behind the orbiting cat
        for step in range(1, 7):
            a_start = angle_deg + 42 + (step - 1) * 42
            d.arc(bbox, start=a_start, end=a_start + 24, fill=ring_col, width=7)

        # Cute triangular arrowhead right behind the cat on the ring
        ah_ang = math.radians(angle_deg - 42)
        ax = cx + math.cos(ah_ang) * ring_r
        ay = cy + math.sin(ah_ang) * ring_r
        # Tangent clockwise vector
        tx, ty = -math.sin(ah_ang), math.cos(ah_ang)
        nx, ny = math.cos(ah_ang), math.sin(ah_ang)
        arrow_pts = [
            (ax + tx * 11, ay + ty * 11),
            (ax - tx * 7 + nx * 9, ay - ty * 7 + ny * 9),
            (ax - tx * 7 - nx * 9, ay - ty * 7 - ny * 9),
        ]
        d.polygon(arrow_pts, fill=ring_col)

        # Spinning yarn ball dead-center at (114, 114) -> hotspot (32, 32)
        paste_centered(canvas, work_ball, cx=cx, cy=cy, angle_deg=-angle_deg, scale_xy=(1.04, 1.04))

        # Orbiting extracted mini Tuxedo cat!
        # In the reference, work_cat sits at angle=0° (right of ball) facing clockwise (downward).
        # Rotating by -angle_deg (PIL CCW) aligns it tangentially at every clockwise step!
        bounce_r = orbit_r + (3.0 if k % 2 == 0 else -2.0)
        cat_x = cx + math.cos(rad) * bounce_r
        cat_y = cy + math.sin(rad) * bounce_r
        paste_centered(canvas, work_cat, cx=cat_x, cy=cat_y, angle_deg=-angle_deg, scale_xy=(0.98, 0.98))

        working_frames.append(finalize_64(canvas, add_rim=True, rim_opacity=0.72))

    # =======================================================================
    # 4) MeowBall_Help.ani — 4 frames, 10 FPS, hotspot (5, 5)
    #    Sitting Tuxedo cat tilts head curiously + golden '?' bobs & twinkles!
    # =======================================================================
    help_frames: list[Image.Image] = []
    help_poses = [
        # (cat_rot, cat_dy, q_dy, q_scale, q_rot, sp_mode)
        (0.0, 0.0, 0.0, 1.00, -4.0, 0),
        (3.5, -2.0, -7.0, 1.12, 4.0, 1),
        (1.5, -1.0, -2.5, 1.04, 7.0, 2),
        (-2.0, 1.0, 2.5, 0.95, -2.0, 3),
    ]
    for k, (crot, cdy, qdy, qsc, qrot, sp_mode) in enumerate(help_poses):
        canvas = Image.new("RGBA", (228, 228), (0, 0, 0, 0))
        paste_centered(canvas, help_cat, cx=124.0, cy=134.0 + cdy, angle_deg=crot)
        paste_centered(canvas, yarn_ball, cx=42.0, cy=42.0, angle_deg=-k * 18.0)
        paste_centered(canvas, help_q, cx=182.0, cy=56.0 + qdy, angle_deg=qrot, scale_xy=(qsc, qsc))

        d = ImageDraw.Draw(canvas)
        if sp_mode in (1, 3):
            draw_sparkle(d, 206.0, 82.0, 11.0, (255, 214, 78, 255))
            draw_sparkle(d, 154.0, 26.0, 8.5, (255, 232, 130, 255))
        else:
            draw_sparkle(d, 206.0, 30.0, 8.0, (255, 240, 170, 235))
            draw_sparkle(d, 156.0, 80.0, 7.0, (255, 146, 186, 235))

        help_frames.append(finalize_64(canvas, add_rim=True, rim_opacity=0.78))

    # =======================================================================
    # 5) MeowBall_Text.cur — Static 64x64, hotspot auto-centered on I-beam!
    # =======================================================================
    text_canvas = Image.new("RGBA", (228, 228), (0, 0, 0, 0))
    # Fit text_sprite cleanly centered with comfortable margin
    tw, th = text_sprite.size
    scale_t = min(206.0 / tw, 206.0 / th)
    ntw, nth = int(round(tw * scale_t)), int(round(th * scale_t))
    text_scaled = text_sprite.resize((ntw, nth), Image.Resampling.LANCZOS)
    tx0 = (228 - ntw) // 2
    ty0 = (228 - nth) // 2
    text_canvas.alpha_composite(text_scaled, (tx0, ty0))
    text_64 = finalize_64(text_canvas, add_rim=True, rim_opacity=0.88)

    # Auto-detect exact center of the vertical I-beam shaft in upper half (y=12..30)
    tpx = text_64.load()
    xs_stem = [x for y in range(14, 28) for x in range(4, 30) if tpx[x, y][3] > 200 and tpx[x, y][0] < 80]
    text_hx = int(round(sum(xs_stem) / len(xs_stem))) if xs_stem else 15
    text_hy = 30

    specs = [
        ("MeowBall_Normal", normal_frames, (5, 5), 5),     # 12 FPS
        ("MeowBall_Link", link_frames, (5, 5), 6),         # 10 FPS
        ("MeowBall_Working", working_frames, (32, 32), 5), # 12 FPS
        ("MeowBall_Help", help_frames, (5, 5), 6),         # 10 FPS
        ("MeowBall_Text", [text_64], (text_hx, text_hy), 0),
    ]
    return specs, (text_hx, text_hy)


# ---------------------------------------------------------------------------
# Section D: Visual Preview Exporters (Sheet PNG + Animated GIF + HTML Demo)
# ---------------------------------------------------------------------------


def make_checker(w: int, h: int, cell: int, c1: tuple[int, int, int, int], c2: tuple[int, int, int, int]) -> Image.Image:
    img = Image.new("RGBA", (w, h), c1)
    d = ImageDraw.Draw(img)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2 == 1:
                d.rectangle((x, y, x + cell - 1, y + cell - 1), fill=c2)
    return img


def get_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("seguisb.ttf", "segoeui.ttf", "arial.ttf", "consola.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def save_preview_sheet(
    specs: Sequence[tuple[str, list[Image.Image], tuple[int, int], int]],
    out_path: Path,
) -> None:
    zoom = 2
    tile = SIZE * zoom
    gap = 12
    label_w = 210
    header_h = 60
    max_frames = max(len(frames) for _, frames, _, _ in specs)
    cols = max_frames + 2
    total_w = label_w + cols * (tile + gap) + gap * 2
    total_h = header_h + len(specs) * (tile + 30 + gap) + gap * 2

    sheet = Image.new("RGBA", (total_w, total_h), (24, 27, 36, 255))
    draw = ImageDraw.Draw(sheet)
    font_title = get_font(22)
    font_lbl = get_font(15)
    font_sm = get_font(12)

    draw.text((22, 16), "MeowBall Tuxedo Cursor Pack (Studio Artwork) — 64x64px Preview (2x Scale)", fill=(255, 224, 130, 255), font=font_title)

    light_bg = make_checker(tile, tile, 16, (246, 248, 252, 255), (222, 228, 238, 255))
    dark_bg = make_checker(tile, tile, 16, (34, 38, 50, 255), (46, 51, 66, 255))

    y_cur = header_h
    for name, frames, (hx, hy), jif_rate in specs:
        fps = 0 if len(frames) == 1 else round(60.0 / jif_rate, 1)
        meta = "Static .cur" if len(frames) == 1 else f"{len(frames)} frames · {fps} FPS"
        draw.text((22, y_cur + 28), name, fill=(255, 255, 255, 255), font=font_lbl)
        draw.text((22, y_cur + 52), meta, fill=(176, 190, 215, 255), font=font_sm)
        draw.text((22, y_cur + 72), f"Hotspot: ({hx}, {hy})", fill=(242, 146, 166, 255), font=font_sm)

        for idx, frame in enumerate(frames):
            x = label_w + idx * (tile + gap)
            cell = light_bg.copy()
            cell.alpha_composite(frame.resize((tile, tile), Image.Resampling.NEAREST))
            sheet.alpha_composite(cell, (x, y_cur))
            draw.rectangle((x, y_cur, x + tile, y_cur + tile), outline=(80, 88, 110, 255), width=1)
            draw.text((x + tile // 2 - 12, y_cur + tile + 5), f"F{idx + 1}", fill=(195, 205, 224, 255), font=font_sm)

        x_dark = label_w + max_frames * (tile + gap)
        cell_dark = dark_bg.copy()
        cell_dark.alpha_composite(frames[0].resize((tile, tile), Image.Resampling.NEAREST))
        sheet.alpha_composite(cell_dark, (x_dark, y_cur))
        draw.rectangle((x_dark, y_cur, x_dark + tile, y_cur + tile), outline=(100, 110, 138, 255), width=1)
        draw.text((x_dark + 36, y_cur + tile + 5), "Dark BG", fill=(195, 205, 224, 255), font=font_sm)

        x_hs = label_w + (max_frames + 1) * (tile + gap)
        cell_hs = dark_bg.copy()
        cell_hs.alpha_composite(frames[0].resize((tile, tile), Image.Resampling.NEAREST))
        hd = ImageDraw.Draw(cell_hs)
        px, py = hx * zoom + zoom // 2, hy * zoom + zoom // 2
        hd.line((px - 18, py, px + 18, py), fill=(0, 255, 210, 255), width=2)
        hd.line((px, py - 18, px, py + 18), fill=(0, 255, 210, 255), width=2)
        hd.ellipse((px - 4, py - 4, px + 4, py + 4), outline=(255, 70, 90, 255), width=2)
        sheet.alpha_composite(cell_hs, (x_hs, y_cur))
        draw.rectangle((x_hs, y_cur, x_hs + tile, y_cur + tile), outline=(0, 210, 180, 255), width=1)
        draw.text((x_hs + 26, y_cur + tile + 5), f"HS ({hx},{hy})", fill=(0, 230, 195, 255), font=font_sm)

        y_cur += tile + 30 + gap

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def save_preview_gif(
    specs: Sequence[tuple[str, list[Image.Image], tuple[int, int], int]],
    out_path: Path,
) -> None:
    zoom = 2
    tile = SIZE * zoom
    gap = 20
    pad = 24
    panel_w = len(specs) * tile + (len(specs) - 1) * gap + pad * 2
    panel_h = tile + 66
    total_h = panel_h * 2 + 44

    font_lbl = get_font(14)
    font_hdr = get_font(16)
    n_ticks = 24
    gif_frames: list[Image.Image] = []

    for tick in range(n_ticks):
        canvas = Image.new("RGBA", (panel_w, total_h), (20, 22, 30, 255))
        d = ImageDraw.Draw(canvas)
        d.text((pad, 12), "MeowBall Tuxedo Cursor (64x64) — Live Preview (Light & Dark)", fill=(255, 214, 102, 255), font=font_hdr)

        ly0 = 40
        d.rounded_rectangle((10, ly0, panel_w - 10, ly0 + panel_h - 8), radius=12, fill=(242, 245, 250, 255))
        dy0 = ly0 + panel_h
        d.rounded_rectangle((10, dy0, panel_w - 10, dy0 + panel_h - 8), radius=12, fill=(32, 36, 48, 255))

        for i, (name, frames, _, _) in enumerate(specs):
            frame = frames[tick % len(frames)].resize((tile, tile), Image.Resampling.NEAREST)
            x = pad + i * (tile + gap)
            canvas.alpha_composite(frame, (x, ly0 + 10))
            canvas.alpha_composite(frame, (x, dy0 + 10))
            short = name.replace("MeowBall_", "")
            d.text((x + 32, ly0 + tile + 18), short, fill=(45, 52, 68, 255), font=font_lbl)
            d.text((x + 32, dy0 + tile + 18), short, fill=(224, 232, 245, 255), font=font_lbl)

        gif_frames.append(canvas.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    gif_frames[0].save(out_path, save_all=True, append_images=gif_frames[1:], duration=85, loop=0, optimize=False)


def save_interactive_demo(
    specs: Sequence[tuple[str, list[Image.Image], tuple[int, int], int]],
    out_path: Path,
) -> None:
    payload = []
    for name, frames, (hx, hy), jif_rate in specs:
        b64_frames = []
        for f in frames:
            buf = io.BytesIO()
            f.save(buf, format="PNG")
            b64_frames.append("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"))
        ms = 0 if len(frames) == 1 else int(round((jif_rate / 60.0) * 1000))
        payload.append({"name": name, "frames": b64_frames, "hx": hx, "hy": hy, "ms": ms})

    data_json = json.dumps(payload)
    html = f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<title>MeowBall Tuxedo Cursor — Live Demo</title>
<style>
  :root {{ --bg: #141720; --card: #1e2330; --text: #f3f6fc; --muted: #9aa7c0; --accent: #ffd166; }}
  body.light {{ --bg: #eef2f8; --card: #ffffff; --text: #1c2230; --muted: #5a667d; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg); color: var(--text); padding: 28px; transition: background .2s, color .2s; }}
  h1 {{ margin: 0 0 6px; font-size: 24px; color: var(--accent); }}
  body.light h1 {{ color: #d64550; }}
  .sub {{ color: var(--muted); margin-bottom: 18px; font-size: 14px; }}
  .bar {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 22px; align-items: center; }}
  button {{ background: var(--card); color: var(--text); border: 1px solid #3a4358; padding: 8px 14px; border-radius: 10px; cursor: pointer; font-weight: 600; }}
  button.active {{ border-color: #ffd166; box-shadow: 0 0 0 2px rgba(255,209,102,.25); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; }}
  .card {{ background: var(--card); border-radius: 16px; padding: 18px; text-align: center; border: 1px solid rgba(128,140,170,.2); }}
  .stage {{ display: flex; align-items: center; justify-content: center; height: 210px; border-radius: 12px; margin-bottom: 12px;
            background-image: linear-gradient(45deg, rgba(128,128,128,.12) 25%, transparent 25%), linear-gradient(-45deg, rgba(128,128,128,.12) 25%, transparent 25%),
                              linear-gradient(45deg, transparent 75%, rgba(128,128,128,.12) 75%), linear-gradient(-45deg, transparent 75%, rgba(128,128,128,.12) 75%);
            background-size: 20px 20px; background-position: 0 0, 0 10px, 10px -10px, -10px 0; }}
  .stage img {{ image-rendering: pixelated; }}
  .name {{ font-weight: 700; font-size: 15px; }}
  .meta {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
</style>
</head>
<body>
  <h1>MeowBall Tuxedo Cursor (Studio Artwork) — Live Demo</h1>
  <div class="sub">Chuyển tốc độ hoặc kích thước bên dưới để xem hoạt ảnh của từng trạng thái con trỏ.</div>
  <div class="bar">
    <button id="btnTheme">Đổi nền Sáng / Tối</button>
    <button data-scale="1">1× (64px thật)</button>
    <button data-scale="2">2× (128px)</button>
    <button data-scale="3" class="active">3× (192px)</button>
    <button data-speed="1" class="active">Tốc độ 1×</button>
    <button data-speed="0.4">Slow-mo 0.4×</button>
  </div>
  <div class="grid" id="grid"></div>
<script>
const SPECS = {data_json};
let scale = 3, speed = 1;
const grid = document.getElementById('grid');
const imgs = SPECS.map(s => {{
  const card = document.createElement('div');
  card.className = 'card';
  const stage = document.createElement('div');
  stage.className = 'stage';
  const img = document.createElement('img');
  img.src = s.frames[0];
  img.width = 64 * scale; img.height = 64 * scale;
  stage.appendChild(img);
  card.appendChild(stage);
  const fps = s.ms ? (1000 / s.ms).toFixed(1) + ' FPS' : 'Static .cur';
  card.innerHTML += `<div class="name">${{s.name}}</div><div class="meta">${{s.frames.length}} frame · ${{fps}} · Hotspot (${{s.hx}}, ${{s.hy}})</div>`;
  grid.appendChild(card);
  return {{ spec: s, img: card.querySelector('img'), idx: 0, acc: 0 }};
}});

let last = performance.now();
function loop(now) {{
  const dt = now - last; last = now;
  for (const item of imgs) {{
    if (item.spec.frames.length <= 1) continue;
    item.acc += dt * speed;
    if (item.acc >= item.spec.ms) {{
      item.acc %= item.spec.ms;
      item.idx = (item.idx + 1) % item.spec.frames.length;
      item.img.src = item.spec.frames[item.idx];
    }}
  }}
  requestAnimationFrame(loop);
}}
requestAnimationFrame(loop);

document.getElementById('btnTheme').onclick = () => document.body.classList.toggle('light');
document.querySelectorAll('[data-scale]').forEach(b => b.onclick = () => {{
  scale = +b.dataset.scale;
  document.querySelectorAll('[data-scale]').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  imgs.forEach(i => {{ i.img.width = 64 * scale; i.img.height = 64 * scale; }});
}});
document.querySelectorAll('[data-speed]').forEach(b => b.onclick = () => {{
  speed = +b.dataset.speed;
  document.querySelectorAll('[data-speed]').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
}});
</script>
</body>
</html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")


# ---------------------------------------------------------------------------
# Section E: Win32 Native Loader Validation
# ---------------------------------------------------------------------------


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


def verify_win32_cursors(expected: Sequence[tuple[Path, tuple[int, int]]]) -> bool:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    IMAGE_CURSOR = 2
    LR_LOADFROMFILE = 0x0010

    user32.LoadCursorFromFileW.argtypes = [wintypes.LPCWSTR]
    user32.LoadCursorFromFileW.restype = wintypes.HANDLE
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ICONINFO)]
    user32.GetIconInfo.restype = wintypes.BOOL
    user32.DestroyCursor.argtypes = [wintypes.HANDLE]
    user32.DestroyCursor.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL

    all_ok = True
    print(f"\n=== Win32 Cursor Validation (LoadCursorFromFileW + LoadImageW {SIZE}x{SIZE}) ===")
    for path, (exp_hx, exp_hy) in expected:
        resolved = str(path.resolve())
        h_sys = user32.LoadCursorFromFileW(resolved)
        if not h_sys:
            print(f"[FAIL] {path.name}: LoadCursorFromFileW returned NULL (err={ctypes.GetLastError()})")
            all_ok = False
            continue
        user32.DestroyCursor(h_sys)

        hcur = user32.LoadImageW(None, resolved, IMAGE_CURSOR, SIZE, SIZE, LR_LOADFROMFILE)
        if not hcur:
            print(f"[FAIL] {path.name}: LoadImageW({SIZE}x{SIZE}) returned NULL (err={ctypes.GetLastError()})")
            all_ok = False
            continue

        info = _ICONINFO()
        ok_info = user32.GetIconInfo(hcur, ctypes.byref(info))
        if info.hbmMask:
            gdi32.DeleteObject(info.hbmMask)
        if info.hbmColor:
            gdi32.DeleteObject(info.hbmColor)
        user32.DestroyCursor(hcur)

        if not ok_info:
            print(f"[FAIL] {path.name}: GetIconInfo failed")
            all_ok = False
            continue

        hs_match = (info.xHotspot == exp_hx and info.yHotspot == exp_hy and info.fIcon == 0)
        status = "PASS" if hs_match else "FAIL"
        if not hs_match:
            all_ok = False
        print(
            f"[{status}] {path.name:22s} | {path.stat().st_size:7,d} bytes "
            f"| Hotspot=({info.xHotspot},{info.yHotspot}) expected=({exp_hx},{exp_hy}) "
            f"| fIcon={info.fIcon}"
        )
    return all_ok


def main() -> int:
    if not REF_IMAGE_PATH.exists():
        print(f"ERROR: Reference artwork not found at {REF_IMAGE_PATH}")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Extracting & animating sprites from {REF_IMAGE_PATH}...")
    ref_rgb = Image.open(REF_IMAGE_PATH).convert("RGB")
    specs, _ = build_all_cursors(ref_rgb)

    expected_checks: list[tuple[Path, tuple[int, int]]] = []
    for name, frames, hs, jif_rate in specs:
        if len(frames) == 1:
            out_path = OUT_DIR / f"{name}.cur"
            data = encode_cur_dib(frames[0], hs[0], hs[1])
        else:
            out_path = OUT_DIR / f"{name}.ani"
            data = encode_ani(
                frames=frames,
                hotspot=hs,
                jif_rate=jif_rate,
                title=f"MeowBall Tuxedo - {name.replace('MeowBall_', '')}",
            )
        out_path.write_bytes(data)
        expected_checks.append((out_path, hs))
        print(f"  Wrote {out_path} ({len(data):,d} bytes)")

    sheet_path = PREVIEW_DIR / "meowball_preview_sheet.png"
    gif_path = PREVIEW_DIR / "meowball_preview.gif"
    demo_path = PREVIEW_DIR / "demo.html"
    save_preview_sheet(specs, sheet_path)
    save_preview_gif(specs, gif_path)
    save_interactive_demo(specs, demo_path)
    print(f"  Wrote {sheet_path}")
    print(f"  Wrote {gif_path}")
    print(f"  Wrote {demo_path}")

    ok = verify_win32_cursors(expected_checks)
    if not ok:
        print("\nERROR: One or more cursors failed Win32 validation!")
        return 1

    print(f"\nSUCCESS: All 5 MeowBall Tuxedo ({SIZE}x{SIZE}) cursors generated and verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
