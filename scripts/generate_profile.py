#!/usr/bin/env python3
"""
Generate a GitSkins 'Wow profile'-inspired dual-theme (Aurora dark + light)
GitHub profile README and animated SVG suite for Yohith-Programmer101.

Zero external watermarks, zero paid APIs.
Reads user customization from profile_config.json and optional custom photo
from assets/portrait.{png,jpg,jpeg,webp} (falls back to GitHub avatar).
"""

from __future__ import annotations

import datetime as dt
import html
import io
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageEnhance, ImageOps

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile_config.json"
ASSETS_DIR = ROOT / "assets"
OUT_DIR = ASSETS_DIR / "generated"
README_PATH = ROOT / "README.md"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif"
FONT_MONO = "'SFMono-Regular', ui-monospace, 'Cascadia Code', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "name": "dark",
        "bg0": "#050914",
        "bg1": "#0a1326",
        "card_bg": "#080f1f",
        "panel_bg": "#0c162c",
        "panel_bg_alt": "#0e1a33",
        "border": "#1b2e52",
        "border_soft": "#142442",
        "grid": "#13213c",
        "text": "#f1f6ff",
        "text_sub": "#9cb2d3",
        "text_muted": "#617da6",
        "accent": "#4f8dff",
        "accent_cyan": "#38bdf8",
        "accent_violet": "#a78bfa",
        "accent_teal": "#2dd4bf",
        "glow_a": "#2563eb",
        "glow_b": "#7c3aed",
        "glow_c": "#0ea5e9",
        "ascii_fill": "#8ed8ff",
        "dot_empty": "#162644",
        "dot_l1": "#1d4f91",
        "dot_l2": "#2b7de9",
        "dot_l3": "#38bdf8",
        "dot_l4": "#b8f1ff",
        "wordmark_depth_1": "#0d2352",
        "wordmark_depth_2": "#133478",
        "wordmark_depth_3": "#1e4fa8",
        "wordmark_face_a": "#ffffff",
        "wordmark_face_b": "#b8dcff",
        "wordmark_face_c": "#7cb8ff",
        "pill_bg": "#0d1f3f",
        "pill_border": "#244278",
        "rule": "#1b3158",
        "shadow_opacity": "0.35",
        "grid_opacity": "0.55",
    },
    "light": {
        "name": "light",
        "bg0": "#f6f9ff",
        "bg1": "#ebf2ff",
        "card_bg": "#ffffff",
        "panel_bg": "#f4f8ff",
        "panel_bg_alt": "#edf3ff",
        "border": "#cbd9f0",
        "border_soft": "#dce6f6",
        "grid": "#dde7f7",
        "text": "#0b162c",
        "text_sub": "#3d5274",
        "text_muted": "#647c9e",
        "accent": "#1d6feb",
        "accent_cyan": "#0284c7",
        "accent_violet": "#6d4aff",
        "accent_teal": "#0d9488",
        "glow_a": "#93c5fd",
        "glow_b": "#c4b5fd",
        "glow_c": "#7dd3fc",
        "ascii_fill": "#134e9b",
        "dot_empty": "#e3ebf8",
        "dot_l1": "#93c5fd",
        "dot_l2": "#3b82f6",
        "dot_l3": "#1d4ed8",
        "dot_l4": "#0f2d70",
        "wordmark_depth_1": "#bfd5f8",
        "wordmark_depth_2": "#9ec0f5",
        "wordmark_depth_3": "#6da2f0",
        "wordmark_face_a": "#0b1c3d",
        "wordmark_face_b": "#154087",
        "wordmark_face_c": "#1d6feb",
        "pill_bg": "#eaf2ff",
        "pill_border": "#bcd3f7",
        "rule": "#cfddf4",
        "shadow_opacity": "0.18",
        "grid_opacity": "0.75",
    },
}

LANG_META: dict[str, tuple[str, str]] = {
    "HTML": ("HT", "#f97316"),
    "CSS": ("CS", "#38bdf8"),
    "JavaScript": ("JS", "#eab308"),
    "TypeScript": ("TS", "#3b82f6"),
    "Python": ("PY", "#2dd4bf"),
    "PHP": ("PH", "#8b5cf6"),
    "C++": ("C+", "#ec4899"),
    "C": ("C", "#94a3b8"),
    "TeX": ("TX", "#10b981"),
    "Java": ("JV", "#ef4444"),
    "Shell": ("SH", "#22c55e"),
    "Vue": ("VU", "#10b981"),
    "Rust": ("RS", "#fb923c"),
    "Go": ("GO", "#06b6d4"),
    "Kotlin": ("KT", "#a855f7"),
    "Dart": ("DT", "#0ea5e9"),
    "Jupyter Notebook": ("NB", "#f59e0b"),
}

ASCII_RAMP = " .:-=+*#%@"


def esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def wrap_text(text: str, max_chars: int, max_lines: int = 2) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
            if len(lines) >= max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        # Append remaining words cleanly if truncated
        consumed = len(" ".join(lines + [cur]).split())
        if consumed < len(words):
            tail = cur
            if len(tail) > max_chars - 1:
                tail = tail[: max_chars - 1].rstrip()
            lines.append(tail + "…")
        else:
            lines.append(cur)
    return lines[:max_lines]


def fmt_num(n: int) -> str:
    return f"{int(n):,}"


def fmt_month_year(iso_date: str | None) -> str:
    if not iso_date:
        return "—"
    try:
        d = dt.datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
        return d.strftime("%b %Y")
    except ValueError:
        return iso_date[:7]


def short_host(url: str) -> str:
    if not url:
        return ""
    u = re.sub(r"^https?://", "", url.strip()).rstrip("/")
    u = re.sub(r"^www\.", "", u)
    return u


def gh_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "yohith-wow-profile-generator",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def load_cache_or_fetch(config: dict[str, Any], cache_dir: Path | None) -> dict[str, Any]:
    username = config["username"]

    if cache_dir and (cache_dir / "gh_profile.json").exists():
        profile = json.loads((cache_dir / "gh_profile.json").read_text(encoding="utf-8"))
        repos = json.loads((cache_dir / "gh_repos.json").read_text(encoding="utf-8"))
        contribs_html = (
            (cache_dir / "gh_contribs.html").read_text(encoding="utf-8")
            if (cache_dir / "gh_contribs.html").exists()
            else ""
        )
        lang_totals: dict[str, int] = {}
        lang_per_repo: dict[str, dict[str, int]] = {}
        if (cache_dir / "gh_languages.json").exists():
            ld = json.loads((cache_dir / "gh_languages.json").read_text(encoding="utf-8"))
            lang_totals = ld.get("totals", {})
            lang_per_repo = ld.get("per_repo", {})
        avatar_bytes = (
            (cache_dir / "avatar.png").read_bytes()
            if (cache_dir / "avatar.png").exists()
            else None
        )
        return {
            "profile": profile,
            "repos": repos,
            "lang_totals": lang_totals,
            "lang_per_repo": lang_per_repo,
            "contribs": parse_contributions(contribs_html),
            "avatar_bytes": avatar_bytes,
        }

    sess = requests.Session()
    sess.headers.update(gh_headers())

    prof_resp = sess.get(f"https://api.github.com/users/{username}", timeout=20)
    prof_resp.raise_for_status()
    profile = prof_resp.json()

    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        rr = sess.get(
            f"https://api.github.com/users/{username}/repos",
            params={"per_page": 100, "sort": "updated", "page": page},
            timeout=20,
        )
        rr.raise_for_status()
        batch = rr.json()
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    lang_totals = {}
    lang_per_repo = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        lr = sess.get(repo["languages_url"], timeout=15)
        if lr.ok:
            data = lr.json()
            lang_per_repo[repo["name"]] = data
            for lang, b in data.items():
                lang_totals[lang] = lang_totals.get(lang, 0) + b

    contribs_html = ""
    try:
        cr = requests.get(
            f"https://github.com/users/{username}/contributions",
            headers={"User-Agent": "yohith-wow-profile-generator"},
            timeout=20,
        )
        if cr.ok:
            contribs_html = cr.text
    except requests.RequestException:
        pass

    avatar_bytes = None
    avatar_url = profile.get("avatar_url")
    if avatar_url and not find_local_portrait():
        try:
            ar = requests.get(avatar_url, timeout=20)
            if ar.ok:
                avatar_bytes = ar.content
        except requests.RequestException:
            pass

    return {
        "profile": profile,
        "repos": repos,
        "lang_totals": lang_totals,
        "lang_per_repo": lang_per_repo,
        "contribs": parse_contributions(contribs_html),
        "avatar_bytes": avatar_bytes,
    }


def parse_contributions(html_text: str) -> dict[str, Any]:
    total = 0
    m = re.search(r"(\d[\d,]*)\s+contributions?\s+in\s+the\s+last\s+year", html_text, re.I | re.S)
    if m:
        total = int(m.group(1).replace(",", ""))

    days_map: dict[str, int] = {}
    for tag in re.findall(r"<td\b[^>]*ContributionCalendar-day[^>]*>", html_text):
        dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        lm = re.search(r'data-level="(\d+)"', tag)
        if dm and lm:
            days_map[dm.group(1)] = int(lm.group(1))

    if not days_map:
        pairs = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d+)"', html_text)
        if not pairs:
            pairs = [(d, l) for l, d in re.findall(r'data-level="(\d+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html_text)]
        for d, l in pairs:
            days_map[d] = int(l)

    ordered = sorted(days_map.items())
    active_days = sum(1 for _, lvl in ordered if lvl > 0)

    # Current streak (walk backward; allow today if 0 so evening doesn't prematurely break streak)
    current_streak = 0
    if ordered:
        idx = len(ordered) - 1
        if ordered[idx][1] == 0:
            idx -= 1
        while idx >= 0 and ordered[idx][1] > 0:
            current_streak += 1
            idx -= 1

    longest_streak = 0
    run = 0
    for _, lvl in ordered:
        if lvl > 0:
            run += 1
            longest_streak = max(longest_streak, run)
        else:
            run = 0

    return {
        "total": total,
        "days": ordered,
        "active_days": active_days,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
    }


def find_local_portrait() -> Path | None:
    for ext in ("png", "jpg", "jpeg", "webp"):
        candidate = ASSETS_DIR / f"portrait.{ext}"
        if candidate.exists():
            return candidate
    return None


def _lerp_rgb(c0: tuple[int, int, int], c1: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(int(round(c0[i] + (c1[i] - c0[i]) * t)) for i in range(3))  # type: ignore[return-value]


def _halftone_color(v: float, style: str, mode: str) -> str:
    if mode == "dark":
        # Lift very dark hair/eyes slightly so silhouette stays clear on deep navy
        v_vis = 0.16 + 0.84 * pow(v, 0.86)
    else:
        # Deepen darks and gently cap highlights so face pops crisply on light paper
        v_vis = 0.06 + 0.72 * pow(v, 1.08)

    if style == "mono":
        rgb = _lerp_rgb((22, 26, 36), (246, 249, 255), v_vis)
    elif style == "warm":
        if v_vis < 0.45:
            rgb = _lerp_rgb((22, 18, 22), (116, 94, 82), v_vis / 0.45)
        else:
            rgb = _lerp_rgb((116, 94, 82), (244, 218, 200), (v_vis - 0.45) / 0.55)
    else:  # aurora (default — matches hero card palette cleanly)
        if mode == "dark":
            if v_vis < 0.44:
                rgb = _lerp_rgb((24, 38, 78), (78, 146, 228), v_vis / 0.44)
            else:
                rgb = _lerp_rgb((78, 146, 228), (236, 248, 255), (v_vis - 0.44) / 0.56)
        else:
            if v_vis < 0.45:
                rgb = _lerp_rgb((14, 34, 78), (52, 108, 198), v_vis / 0.45)
            else:
                rgb = _lerp_rgb((52, 108, 198), (192, 216, 246), (v_vis - 0.45) / 0.55)
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def image_to_halftone_cells(
    avatar_bytes: bytes | None,
    grid_size: int = 64,
    mode: str = "dark",
    style: str = "aurora",
    bias_y: float = 0.22,
    contrast: float = 1.35,
) -> list[tuple[int, int, str, str]]:
    """
    Generate GitSkins 'Wow profile'-style square 64x64 per-pixel colored
    '+' / '#' halftone ASCII portrait cells: (col, row, char, hex_color).
    Omits pure-black background cells when using an isolated head cutout.
    """
    local_photo = find_local_portrait()
    img: Image.Image | None = None
    if local_photo:
        img = Image.open(local_photo)
        img = ImageOps.exif_transpose(img)
    elif avatar_bytes:
        img = Image.open(io.BytesIO(avatar_bytes))

    if img is None:
        return []

    # True-alpha RGBA portrait path (e.g. illustrated head + shoulders + outfit on transparent background)
    if HAS_CV2 and img.mode in ("RGBA", "LA", "P"):
        im_rgba = img.convert("RGBA")
        rgba = np.array(im_rgba)
        alpha = rgba[:, :, 3].astype(np.float32) / 255.0
        has_transparency = float(np.mean(alpha < 0.25)) > 0.08
        if has_transparency and np.any(alpha > 0.25):
            rgb = rgba[:, :, :3]
            ys, xs = np.where(alpha > 0.25)
            y0, y1 = int(ys.min()), int(ys.max())
            x0, x1 = int(xs.min()), int(xs.max())

            # Center horizontally on face/neck axis and equalize left/right shoulder width
            h_img, w_img = alpha.shape
            neck_row = alpha[int(h_img * 0.72), :] > 0.25
            eye_row = alpha[int(h_img * 0.44), :] > 0.25
            if np.any(neck_row) and np.any(eye_row):
                n_xs = np.where(neck_row)[0]
                e_xs = np.where(eye_row)[0]
                neck_cx = 0.5 * (float(n_xs.min()) + float(n_xs.max()))
                eye_cx = 0.5 * (float(e_xs.min()) + float(e_xs.max()))
                body_cx = int(round(0.55 * neck_cx + 0.45 * eye_cx))
                left_ext = body_cx - x0
                right_ext = x1 - body_cx
                sym_half = min(left_ext, right_ext)
                x0 = max(0, body_cx - sym_half)
                x1 = min(w_img - 1, body_cx + sym_half)

            bw, bh = x1 - x0 + 1, y1 - y0 + 1
            # Fill the circle edge-to-edge: hair sits neatly near the top arc and
            # shoulders/jersey extend to meet and curve cleanly along the bottom arc.
            side = int(bh * 1.08)
            sq_rgb = np.zeros((side, side, 3), dtype=np.uint8)
            sq_a = np.zeros((side, side), dtype=np.float32)

            # Horizontal center copy
            dst_x0 = (side - bw) // 2
            src_x0, src_x1 = x0, x1 + 1
            if dst_x0 < 0:
                trim = -dst_x0
                src_x0 += trim
                src_x1 -= trim
                dst_x0 = 0
            copy_w = min(src_x1 - src_x0, side - dst_x0)

            # Place top of hair ~6.5% below circle top so jersey hugs the bottom arc cleanly
            dst_y0 = int(side * 0.065)
            copy_h = min(bh, side - dst_y0)
            sq_rgb[dst_y0:dst_y0 + copy_h, dst_x0:dst_x0 + copy_w] = rgb[y0:y0 + copy_h, src_x0:src_x0 + copy_w]
            sq_a[dst_y0:dst_y0 + copy_h, dst_x0:dst_x0 + copy_w] = alpha[y0:y0 + copy_h, src_x0:src_x0 + copy_w]

            # Fill any remaining strip right at the bottom edge by gently extending the bottom jersey row
            # so no flat horizontal gap appears inside the lower arc of the circular clip
            last_row = dst_y0 + copy_h
            if last_row < side:
                sq_rgb[last_row:side, dst_x0:dst_x0 + copy_w] = sq_rgb[last_row - 1:last_row, dst_x0:dst_x0 + copy_w]
                sq_a[last_row:side, dst_x0:dst_x0 + copy_w] = sq_a[last_row - 1:last_row, dst_x0:dst_x0 + copy_w]

            # Premultiply RGB by alpha so edges stay razor-clean with zero dark halos
            pre_rgb = sq_rgb.astype(np.float32) * sq_a[:, :, None]
            s_pre = cv2.resize(pre_rgb, (grid_size, grid_size), interpolation=cv2.INTER_AREA)
            s_a = cv2.resize(sq_a, (grid_size, grid_size), interpolation=cv2.INTER_AREA)

            # Detect dark interior features vs outer hair silhouette (for dark-mode contrast without camouflage!)
            fg_bin = (sq_a > 0.35).astype(np.float32)
            eroded = cv2.erode(fg_bin, np.ones((15, 15), np.uint8))
            rim_mask = cv2.resize(np.clip(fg_bin - eroded, 0, 1), (grid_size, grid_size), interpolation=cv2.INTER_AREA)

            # Preserve tiny eye-sclera highlights & dark brow/eye/mustache strokes via local contrast boost
            gray_sq = cv2.cvtColor(sq_rgb, cv2.COLOR_RGB2GRAY)
            # Small sharpening kernel before downsampling keeps eyes, brows, lips & jersey stripes crisp!
            blur_g = cv2.GaussianBlur(gray_sq, (0, 0), 3.0)
            detail = cv2.addWeighted(gray_sq, 1.55, blur_g, -0.55, 0)
            s_detail = cv2.resize(detail.astype(np.float32) * sq_a, (grid_size, grid_size), interpolation=cv2.INTER_AREA)

            cells: list[tuple[int, int, str, str]] = []
            for r in range(grid_size):
                for c in range(grid_size):
                    a = float(s_a[r, c])
                    if a < 0.35:
                        continue
                    rc = float(min(255.0, max(0.0, s_pre[r, c, 0] / max(a, 1e-4))))
                    gc = float(min(255.0, max(0.0, s_pre[r, c, 1] / max(a, 1e-4))))
                    bc = float(min(255.0, max(0.0, s_pre[r, c, 2] / max(a, 1e-4))))
                    lum = (0.299 * rc + 0.587 * gc + 0.114 * bc) / 255.0
                    d_lum = float(min(255.0, max(0.0, s_detail[r, c] / max(a, 1e-4)))) / 255.0
                    ch = "+" if d_lum >= 0.44 else "#"
                    if style == "original":
                        # Gentle vibrancy lift so warm skin & yellow jersey stripe pop clearly
                        mean_c = (rc + gc + bc) / 3.0
                        rc = mean_c + (rc - mean_c) * 1.22
                        gc = mean_c + (gc - mean_c) * 1.22
                        bc = mean_c + (bc - mean_c) * 1.22
                        if mode == "dark":
                            is_rim = float(rim_mask[r, c]) > 0.25
                            if lum < 0.26:
                                # Keep eyebrows, eyes, mustache, goatee & black stripes CRISP DARK
                                # so they carve unmistakable facial features out of the bright '+' face!
                                # Lift only the outer hair silhouette slightly so hair shape stays visible.
                                if is_rim:
                                    rc = max(rc, 52.0)
                                    gc = max(gc, 60.0)
                                    bc = max(bc, 76.0)
                                else:
                                    rc = max(rc * 0.45, 8.0)
                                    gc = max(gc * 0.45, 10.0)
                                    bc = max(bc * 0.48, 16.0)
                            elif lum < 0.78:
                                # Brighten warm skin tones & yellow accent cleanly against dark navy
                                rc = min(255.0, rc * 1.16)
                                gc = min(255.0, gc * 1.14)
                                bc = min(255.0, bc * 1.12)
                        else:
                            # Light mode: deepen dark hair/features slightly & tone down pure white jersey
                            if lum < 0.28:
                                rc *= 0.65
                                gc *= 0.65
                                bc *= 0.70
                            elif lum > 0.85:
                                rc *= 0.82
                                gc *= 0.84
                                bc *= 0.88
                        ri = int(min(255, max(0, round(rc))))
                        gi = int(min(255, max(0, round(gc))))
                        bi = int(min(255, max(0, round(bc))))
                        hex_col = f"#{ri:02x}{gi:02x}{bi:02x}"
                    else:
                        hex_col = _halftone_color(lum, style, mode)
                    cells.append((c, r, ch, hex_col))
            return cells

    if HAS_CV2:
        arr = np.array(img.convert("L"))
        h_a, w_a = arr.shape
        margin = max(8, min(h_a, w_a) // 12)
        corners = np.concatenate([
            arr[:margin, :margin].ravel(),
            arr[:margin, -margin:].ravel(),
            arr[-margin:, :margin].ravel(),
            arr[-margin:, -margin:].ravel(),
        ])
        is_isolated = float(np.mean(corners < 22)) > 0.85

        if is_isolated and np.any(arr > 12):
            ys, xs = np.where(arr > 12)
            y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
            bw, bh = x1 - x0, y1 - y0
            side = int(max(bw, bh) * 1.12)
            cx_b, cy_b = (x0 + x1) // 2, (y0 + y1) // 2
            canvas = np.zeros((side, side), dtype=np.uint8)
            sx0, sy0 = max(0, cx_b - side // 2), max(0, cy_b - side // 2)
            sx1, sy1 = min(w_a, sx0 + side), min(h_a, sy0 + side)
            dx0, dy0 = (side - (sx1 - sx0)) // 2, (side - (sy1 - sy0)) // 2
            canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = arr[sy0:sy1, sx0:sx1]

            raw_mask = (canvas > 8).astype(np.uint8) * 255
            k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
            closed = cv2.morphologyEx(raw_mask, cv2.MORPH_CLOSE, k_close)
            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            solid_mask = np.zeros_like(raw_mask)
            if contours:
                cv2.drawContours(solid_mask, [max(contours, key=cv2.contourArea)], -1, 255, thickness=cv2.FILLED)
            fg_solid = (solid_mask > 127).astype(np.float32)

            clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
            eq = clahe.apply(canvas)
            enhanced = cv2.addWeighted(canvas, 0.65, eq, 0.35, 0)
            blur = cv2.GaussianBlur(enhanced, (0, 0), 1.6)
            enhanced = np.clip(cv2.addWeighted(enhanced, 1.32, blur, -0.32, 0), 0, 255).astype(np.uint8)

            small = cv2.resize(enhanced, (grid_size, grid_size), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            fg_s = cv2.resize(fg_solid, (grid_size, grid_size), interpolation=cv2.INTER_AREA)

            vals = small[fg_s > 0.35]
            lo, hi = np.percentile(vals, [2, 98.5]) if vals.size else (0.0, 1.0)
            norm = np.clip((small - lo) / max(1e-4, hi - lo), 0.0, 1.0)

            cells: list[tuple[int, int, str, str]] = []
            for r in range(grid_size):
                for c in range(grid_size):
                    if fg_s[r, c] < 0.35:
                        continue
                    v = float(norm[r, c])
                    ch = "+" if v >= 0.48 else "#"
                    cells.append((c, r, ch, _halftone_color(v, style, mode)))
            return cells

    # Fallback for non-isolated avatars/photos (preserve direct RGB sampling like GitSkins)
    img_rgb = img.convert("RGB")
    w, h = img_rgb.size
    side = min(w, h)
    left = (w - side) // 2
    max_top = max(0, h - side)
    top = int(max_top * max(0.0, min(1.0, bias_y)))
    img_rgb = img_rgb.crop((left, top, left + side, top + side))
    img_rgb = ImageEnhance.Contrast(img_rgb).enhance(min(1.25, contrast))
    img_rgb = img_rgb.resize((grid_size, grid_size), Image.Resampling.LANCZOS)
    px = list(img_rgb.get_flattened_data() if hasattr(img_rgb, "get_flattened_data") else img_rgb.getdata())
    cells = []
    for r in range(grid_size):
        for c in range(grid_size):
            rc, gc, bc = px[r * grid_size + c]
            lum = (0.299 * rc + 0.587 * gc + 0.114 * bc) / 255.0
            ch = "+" if lum >= 0.50 else "#"
            cells.append((c, r, ch, f"#{rc:02x}{gc:02x}{bc:02x}"))
    return cells


def image_to_ascii_lines(
    avatar_bytes: bytes | None,
    cols: int = 78,
    rows: int = 44,
    bias_y: float = 0.22,
    contrast: float = 1.35,
    invert_for_light: bool = False,
) -> list[str]:
    local_photo = find_local_portrait()
    img: Image.Image | None = None
    if local_photo:
        img = Image.open(local_photo)
        img = ImageOps.exif_transpose(img)
    elif avatar_bytes:
        img = Image.open(io.BytesIO(avatar_bytes))

    if img is None:
        lines = []
        for r in range(rows):
            row = []
            for c in range(cols):
                dx = (c - cols / 2) / (cols / 2)
                dy = (r - rows / 2) / (rows / 2)
                dist = math.sqrt(dx * dx + dy * dy)
                if dist < 0.35:
                    row.append("@")
                elif dist < 0.55:
                    row.append("#")
                elif dist < 0.78:
                    row.append("+" if (r + c) % 2 == 0 else ":")
                else:
                    row.append(" ")
            lines.append("".join(row))
        return lines

    # High-legibility cutout portrait pipeline (OpenCV + CLAHE + solid contour mask)
    if HAS_CV2:
        arr = np.array(img.convert("L"))
        # Detect isolated portrait on dark studio background (corners are dark)
        h_a, w_a = arr.shape
        margin = max(8, min(h_a, w_a) // 12)
        corners = np.concatenate([
            arr[:margin, :margin].ravel(),
            arr[:margin, -margin:].ravel(),
            arr[-margin:, :margin].ravel(),
            arr[-margin:, -margin:].ravel(),
        ])
        is_isolated = float(np.mean(corners < 22)) > 0.85

        if is_isolated and np.any(arr > 12):
            ys, xs = np.where(arr > 12)
            y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
            bw, bh = x1 - x0, y1 - y0
            side = int(max(bw, bh) * 1.18)
            cx_b, cy_b = (x0 + x1) // 2, (y0 + y1) // 2
            canvas = np.zeros((side, side), dtype=np.uint8)
            sx0 = max(0, cx_b - side // 2)
            sy0 = max(0, cy_b - side // 2)
            sx1 = min(w_a, sx0 + side)
            sy1 = min(h_a, sy0 + side)
            dx0 = (side - (sx1 - sx0)) // 2
            dy0 = (side - (sy1 - sy0)) // 2
            canvas[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)] = arr[sy0:sy1, sx0:sx1]

            raw_mask = (canvas > 8).astype(np.uint8) * 255
            k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
            closed = cv2.morphologyEx(raw_mask, cv2.MORPH_CLOSE, k_close)
            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            solid_mask = np.zeros_like(raw_mask)
            if contours:
                cv2.drawContours(solid_mask, [max(contours, key=cv2.contourArea)], -1, 255, thickness=cv2.FILLED)
            fg_solid = (solid_mask > 127).astype(np.float32)

            clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
            eq = clahe.apply(canvas)
            enhanced = cv2.addWeighted(canvas, 0.52, eq, 0.48, 0)
            blur = cv2.GaussianBlur(enhanced, (0, 0), 1.8)
            enhanced = np.clip(cv2.addWeighted(enhanced, 1.45, blur, -0.45, 0), 0, 255).astype(np.uint8)
            enhanced = (enhanced.astype(np.float32) * fg_solid).astype(np.uint8)

            vals = enhanced[fg_solid > 0.5]
            lo, hi = np.percentile(vals, [2, 98.5]) if vals.size else (0.0, 255.0)
            norm = np.clip((enhanced.astype(np.float32) - lo) / max(1.0, hi - lo), 0.0, 1.0)
            norm_u8 = (norm * 255).astype(np.uint8)

            eroded = cv2.erode(fg_solid, np.ones((7, 7), np.uint8))
            rim = np.clip(fg_solid - eroded, 0, 1) * 0.22

            s_avg = cv2.resize(norm_u8, (cols, rows), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            fg_s = cv2.resize(fg_solid, (cols, rows), interpolation=cv2.INTER_AREA)
            rm_s = cv2.resize(rim, (cols, rows), interpolation=cv2.INTER_AREA)

            ramp = ASCII_RAMP
            lines = []
            for r in range(rows):
                row_chars = []
                for c in range(cols):
                    if fg_s[r, c] < 0.35:
                        row_chars.append(" ")
                        continue
                    v = float(s_avg[r, c])
                    if invert_for_light:
                        # Airy skin highlights + crisp dark hair/eyes/mustache ink
                        d = pow(max(0.0, 1.0 - v), 1.18)
                    else:
                        d = min(1.0, pow(v, 0.88) + float(rm_s[r, c]))
                    idx = max(0, min(len(ramp) - 1, int(round(d * (len(ramp) - 1)))))
                    row_chars.append(ramp[idx])
                lines.append("".join(row_chars))
            return lines

    # Standard circular fallback for arbitrary non-isolated avatars/photos
    img = img.convert("RGB")
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    max_top = max(0, h - side)
    top = int(max_top * max(0.0, min(1.0, bias_y)))
    img = img.crop((left, top, left + side, top + side))

    gray = ImageOps.grayscale(img)
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    gray = gray.resize((cols, rows), Image.Resampling.LANCZOS)

    px = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
    ramp = ASCII_RAMP
    lines: list[str] = []
    for r in range(rows):
        row_chars = []
        ny = (r + 0.5) / rows - 0.5
        for c in range(cols):
            nx = (c + 0.5) / cols - 0.5
            dist = math.sqrt(nx * nx + ny * ny)
            if dist > 0.495:
                row_chars.append(" ")
                continue
            val = px[r * cols + c] / 255.0
            edge_fade = max(0.0, min(1.0, (0.495 - dist) / 0.08))
            if invert_for_light:
                density = (1.0 - val) * edge_fade
            else:
                density = val * edge_fade
            idx = int(round(density * (len(ramp) - 1)))
            idx = max(0, min(len(ramp) - 1, idx))
            row_chars.append(ramp[idx])
        lines.append("".join(row_chars))
    return lines


def svg_shell_defs(t: dict[str, str], prefix: str) -> str:
    return f"""
  <defs>
    <linearGradient id="{prefix}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="100%" stop-color="{t['bg1']}"/>
    </linearGradient>
    <radialGradient id="{prefix}-glow-a" cx="14%" cy="18%" r="55%">
      <stop offset="0%" stop-color="{t['glow_a']}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{t['glow_a']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-glow-b" cx="86%" cy="80%" r="52%">
      <stop offset="0%" stop-color="{t['glow_b']}" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="{t['glow_b']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-glow-c" cx="76%" cy="38%" r="36%">
      <stop offset="0%" stop-color="{t['glow_c']}" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="{t['glow_c']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{prefix}-accent-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="{t['accent_cyan']}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{t['accent_violet']}" stop-opacity="0.9"/>
    </linearGradient>
    <pattern id="{prefix}-grid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M 32 0 L 0 0 0 32" fill="none" stroke="{t['grid']}" stroke-width="0.7" opacity="{t['grid_opacity']}"/>
    </pattern>
    <filter id="{prefix}-soft-glow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      @keyframes pulseSoft {{
        0%, 100% {{ opacity: 0.72; }}
        50% {{ opacity: 1; }}
      }}
      @keyframes spinSlow {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes spinRev {{
        from {{ transform: rotate(360deg); }}
        to {{ transform: rotate(0deg); }}
      }}
      @keyframes dashFlow {{
        from {{ stroke-dashoffset: 48; }}
        to {{ stroke-dashoffset: 0; }}
      }}
      @keyframes scanSweep {{
        0% {{ transform: translateY(0px); opacity: 0; }}
        15% {{ opacity: 0.22; }}
        85% {{ opacity: 0.22; }}
        100% {{ transform: translateY(316px); opacity: 0; }}
      }}
      .scan {{ animation: scanSweep 6.0s ease-in-out infinite; }}
      .pulse {{ animation: pulseSoft 3.6s ease-in-out infinite; }}
      .dash-flow {{ animation: dashFlow 6s linear infinite; }}
      .orbit-cw {{ transform-box: fill-box; transform-origin: center; animation: spinSlow 28s linear infinite; }}
      .orbit-ccw {{ transform-box: fill-box; transform-origin: center; animation: spinRev 38s linear infinite; }}
    </style>
  </defs>"""


def svg_card_frame(w: int, h: int, t: dict[str, str], prefix: str, extra_defs: str = "") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
  {svg_shell_defs(t, prefix)}
  {extra_defs}
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="18" fill="url(#{prefix}-bg)" stroke="{t['border']}" stroke-width="1.5"/>
  <rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="17" fill="url(#{prefix}-grid)"/>
  <rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="17" fill="url(#{prefix}-glow-a)"/>
  <rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="17" fill="url(#{prefix}-glow-b)"/>
  <rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="17" fill="url(#{prefix}-glow-c)"/>
  <rect x="28" y="1" width="{w - 56}" height="2" rx="1" fill="url(#{prefix}-accent-line)" opacity="0.65"/>"""


def render_hero(
    t: dict[str, str],
    config: dict[str, Any],
    stats: dict[str, int],
    halftone_cells: list[tuple[int, int, str, str]],
) -> str:
    w, h = 1000, 520
    p = f"hero-{t['name']}"
    grid_n = 64
    cell_step = 4.9
    portrait_sz = grid_n * cell_step  # ~313.6px
    ox = 628
    oy = 68
    cx = ox + portrait_sz / 2
    cy = oy + portrait_sz / 2
    extra_defs = f"""
  <defs>
    <clipPath id="{p}-portrait-clip">
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="160"/>
    </clipPath>
    <linearGradient id="{p}-wordmark" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['wordmark_face_a']}"/>
      <stop offset="52%" stop-color="{t['wordmark_face_b']}"/>
      <stop offset="100%" stop-color="{t['wordmark_face_c']}"/>
    </linearGradient>
    <linearGradient id="{p}-edge" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['accent_cyan']}"/>
      <stop offset="100%" stop-color="{t['accent_violet']}"/>
    </linearGradient>
    <radialGradient id="{p}-halo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.06"/>
      <stop offset="68%" stop-color="{t['accent_cyan']}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{t['accent_violet']}" stop-opacity="0"/>
    </radialGradient>
  </defs>"""

    parts = [svg_card_frame(w, h, t, p, extra_defs)]

    # Eyebrow pill
    eyebrow = esc(f"LIVING IDENTITY · {config['username'].upper()}")
    eyebrow_w = max(290, len(f"LIVING IDENTITY · {config['username'].upper()}") * 8.1 + 48)
    parts.append(f"""
  <g transform="translate(52, 46)">
    <rect x="0" y="0" width="{eyebrow_w:.0f}" height="28" rx="14" fill="{t['pill_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
    <circle cx="15" cy="14" r="4" fill="{t['accent_teal']}" class="pulse"/>
    <text x="27" y="18.5" class="mono" font-size="11" font-weight="600" letter-spacing="1.4" fill="{t['accent_cyan']}">{eyebrow}</text>
  </g>""")

    # 3D layered wordmark
    word = config.get("wordmark_lines", [config.get("display_name", "YOHITH").upper()])[0].upper()
    font_size = 94 if len(word) <= 7 else 74
    wx, wy = 52, 188
    depth_colors = [
        (10, 10, t["wordmark_depth_1"], 0.72),
        (7, 7, t["wordmark_depth_2"], 0.80),
        (4, 4, t["wordmark_depth_3"], 0.88),
        (2, 2, t["wordmark_depth_3"], 0.95),
    ]
    for dx, dy, col, op in depth_colors:
        parts.append(
            f'  <text x="{wx + dx}" y="{wy + dy}" class="sans" font-size="{font_size}" font-weight="900" letter-spacing="2" fill="{col}" opacity="{op}">{esc(word)}</text>'
        )
    parts.append(
        f'  <text x="{wx}" y="{wy}" class="sans" font-size="{font_size}" font-weight="900" letter-spacing="2" fill="url(#{p}-wordmark)">{esc(word)}</text>'
    )
    parts.append(
        f'  <text x="54" y="220" class="mono" font-size="14" font-weight="600" letter-spacing="3.5" fill="{t["accent_cyan"]}">@{esc(config["username"].upper())}</text>'
    )

    # Role + location + tagline
    parts.append(
        f'  <text x="54" y="264" class="sans" font-size="22" font-weight="700" fill="{t["text"]}">{esc(config["role"])} <tspan fill="{t["accent"]}" font-weight="400">·</tspan> <tspan fill="{t["text_sub"]}" font-weight="500">{esc(config["location"])}</tspan></text>'
    )
    tag_lines = wrap_text(config["tagline"], max_chars=48, max_lines=2)
    for i, line in enumerate(tag_lines):
        parts.append(
            f'  <text x="54" y="{298 + i * 24}" class="sans" font-size="15.5" fill="{t["text_sub"]}">{esc(line)}</text>'
        )

    # Focus chips
    chip_x = 54
    chip_y = 336 if len(tag_lines) == 1 else 354
    for item in config["focus_items"][:3]:
        label = item["name"]
        cw = max(92, len(label) * 7.6 + 28)
        parts.append(f"""
  <g transform="translate({chip_x}, {chip_y})">
    <rect x="0" y="0" width="{cw:.1f}" height="30" rx="15" fill="{t['panel_bg']}" stroke="{t['pill_border']}" stroke-width="1"/>
    <circle cx="13" cy="15" r="3" fill="{t['accent_cyan']}"/>
    <text x="23" y="19.5" class="mono" font-size="11.5" font-weight="600" fill="{t['text']}">{esc(label)}</text>
  </g>""")
        chip_x += cw + 10

    # Right side GitSkins-style segmented orbit rings + per-pixel 64x64 '+/#' halftone portrait + scanline
    # Deep quiet vignette circle behind portrait so facial features pop sharply without halo washout
    bg_matte = t["bg0"]
    matte_op = "0.78" if t["name"] == "dark" else "0.55"
    parts.append(f"""
  <ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="198" ry="188" fill="url(#{p}-halo)"/>
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="164" fill="{bg_matte}" opacity="{matte_op}"/>
  <g class="orbit-cw">
    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="168" fill="none" stroke="url(#{p}-edge)" stroke-width="1.2" stroke-dasharray="90 28 2 28" opacity="0.48"/>
  </g>
  <g class="orbit-ccw">
    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="178" fill="none" stroke="url(#{p}-edge)" stroke-width="0.9" opacity="0.18"/>
  </g>
  <g clip-path="url(#{p}-portrait-clip)">
    <g class="portrait" transform="translate({ox}, {oy})" font-family="monospace" font-size="6.0" font-weight="700" text-anchor="middle">""")
    for c, r, ch, hex_col in halftone_cells:
        gx = c * cell_step + cell_step / 2
        gy = r * cell_step + cell_step / 2 + 1.8
        parts.append(f'      <text x="{gx:.1f}" y="{gy:.1f}" fill="{hex_col}">{ch}</text>')
    parts.append(
        f'      <line class="scan" x1="16" y1="0" x2="{portrait_sz - 16:.1f}" y2="0" stroke="{t["accent_cyan"]}" stroke-width="1.0"/>'
    )
    parts.append("    </g>\n  </g>")

    # Bottom KPI bar
    parts.append(f'  <line x1="52" y1="418" x2="{w - 52}" y2="418" stroke="{t["rule"]}" stroke-width="1"/>')
    kpis = [
        ("REPOSITORIES", fmt_num(stats["repos"]), f"{stats['gists']} public gists"),
        ("STARS", fmt_num(stats["stars"]), "across public work"),
        ("CONTRIBUTIONS", fmt_num(stats["contributions"]), "last 12 months"),
        ("FOLLOWERS", fmt_num(stats["followers"]), f"since {stats['since_year']}"),
    ]
    col_w = (w - 104) / 4
    for i, (label, val, sub) in enumerate(kpis):
        kx = 52 + i * col_w
        parts.append(f"""
  <g transform="translate({kx:.1f}, 442)">
    <text x="0" y="0" class="mono" font-size="10.5" font-weight="600" letter-spacing="1.6" fill="{t['text_muted']}">{esc(label)}</text>
    <text x="0" y="34" class="sans" font-size="30" font-weight="800" fill="{t['text']}">{esc(val)}</text>
    <text x="0" y="52" class="sans" font-size="11.5" fill="{t['text_muted']}">{esc(sub)}</text>
  </g>""")
        if i < 3:
            dx = kx + col_w - 28
            parts.append(
                f'  <circle cx="{dx:.1f}" cy="466" r="3" fill="{t["accent"]}" opacity="0.65"/>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def render_highlights(t: dict[str, str], config: dict[str, Any]) -> str:
    w, h = 1000, 260
    p = f"hl-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">CURRENT FOCUS</text>
  <text x="44" y="72" class="sans" font-size="25" font-weight="800" fill="{t['text']}">Ideas taking shape</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">3 ACTIVE LANES</text>""")

    items = config["focus_items"][:3]
    gap = 22
    cw = (w - 88 - gap * 2) / 3
    accents = [t["accent_cyan"], t["accent"], t["accent_violet"]]

    for i, item in enumerate(items):
        x = 44 + i * (cw + gap)
        y = 96
        ac = accents[i % len(accents)]
        num = f"0{i + 1}"
        parts.append(f"""
  <g transform="translate({x:.1f}, {y})">
    <rect x="0" y="0" width="{cw:.1f}" height="134" rx="14" fill="{t['panel_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <line x1="18" y1="38" x2="{cw - 18:.1f}" y2="38" stroke="{t['rule']}" stroke-width="1"/>
    <text x="18" y="26" class="mono" font-size="13" font-weight="700" fill="{ac}">{num}</text>
    <text x="{cw - 18:.1f}" y="25" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}">{esc(item.get('status', 'Active'))}</text>
    <text x="18" y="70" class="sans" font-size="18.5" font-weight="700" fill="{t['text']}">{esc(item['name'])}</text>""")
        note_lines = wrap_text(item.get("note", ""), max_chars=32, max_lines=2)
        for li, nl in enumerate(note_lines):
            parts.append(
                f'    <text x="18" y="{94 + li * 17}" class="sans" font-size="12.5" fill="{t["text_sub"]}">{esc(nl)}</text>'
            )
        parts.append(
            f'    <rect x="18" y="122" width="46" height="3" rx="1.5" fill="{ac}" opacity="0.85"/>'
        )
        parts.append("  </g>")

    parts.append("</svg>")
    return "\n".join(parts)


def render_stack(t: dict[str, str], languages: list[tuple[str, int, float]]) -> str:
    cols = 4
    rows = max(1, math.ceil(len(languages) / cols))
    w = 1000
    tile_h = 84
    gap_y = 16
    h = 114 + rows * tile_h + (rows - 1) * gap_y + 28
    p = f"stack-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">TECHNOLOGY SPECTRUM</text>
  <text x="44" y="72" class="sans" font-size="25" font-weight="800" fill="{t['text']}">The tools behind the work</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">LIVE BYTES · {len(languages)} LANGUAGES</text>""")

    gap_x = 16
    tile_w = (w - 88 - gap_x * (cols - 1)) / cols
    for idx, (lang, _bytes, pct) in enumerate(languages):
        r, c = divmod(idx, cols)
        x = 44 + c * (tile_w + gap_x)
        y = 98 + r * (tile_h + gap_y)
        mono, color = LANG_META.get(lang, (lang[:2].upper(), t["accent"]))
        bar_w = tile_w - 32
        fill_w = max(8.0, bar_w * min(1.0, max(0.03, pct / 100.0)))
        pct_text = f"{pct:.1f}%" if pct >= 0.1 else "<0.1%"
        parts.append(f"""
  <g transform="translate({x:.1f}, {y:.1f})">
    <rect x="0" y="0" width="{tile_w:.1f}" height="{tile_h}" rx="12" fill="{t['panel_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <rect x="16" y="16" width="34" height="34" rx="8" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-opacity="0.55" stroke-width="1"/>
    <text x="33" y="38" text-anchor="middle" class="mono" font-size="12.5" font-weight="700" fill="{color}">{esc(mono)}</text>
    <text x="62" y="31" class="sans" font-size="14.5" font-weight="700" fill="{t['text']}">{esc(lang)}</text>
    <text x="62" y="48" class="mono" font-size="10.5" fill="{t['text_muted']}">{esc(pct_text)} of code</text>
    <rect x="16" y="65" width="{bar_w:.1f}" height="4" rx="2" fill="{t['rule']}"/>
    <rect x="16" y="65" width="{fill_w:.1f}" height="4" rx="2" fill="{color}"/>
  </g>""")

    parts.append("</svg>")
    return "\n".join(parts)


def render_constellation(t: dict[str, str], config: dict[str, Any], featured: list[dict[str, Any]]) -> str:
    w, h = 1000, 410
    p = f"const-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">PROJECT CONSTELLATION</text>
  <text x="44" y="72" class="sans" font-size="25" font-weight="800" fill="{t['text']}">A universe of work</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">{len(featured)} FEATURED BUILDS</text>""")

    # Subtle ambient background stars
    stars = [
        (110, 125, 1.5), (260, 108, 1.2), (430, 130, 1.6), (620, 114, 1.3),
        (820, 122, 1.8), (920, 168, 1.2), (88, 300, 1.4), (310, 352, 1.6),
        (540, 368, 1.2), (760, 354, 1.7), (915, 310, 1.3), (185, 224, 1.1),
    ]
    for sx, sy, sr in stars:
        parts.append(f'  <circle cx="{sx}" cy="{sy}" r="{sr}" fill="{t["accent_cyan"]}" opacity="0.35"/>')

    hub_x, hub_y = 500, 238
    node_positions = [
        (92, 156, "left"),
        (908, 156, "right"),
        (114, 326, "left"),
        (886, 326, "right"),
    ]
    colors = [t["accent_cyan"], t["accent_violet"], t["accent_teal"], t["accent"]]

    # Curved dashed arcs from center hub to repo nodes + cross links
    for i, (nx, ny, _side) in enumerate(node_positions[: len(featured)]):
        mx = (hub_x + nx) / 2
        my = (hub_y + ny) / 2 + (-36 if i < 2 else 36)
        parts.append(
            f'  <path d="M {hub_x} {hub_y} Q {mx:.1f} {my:.1f} {nx} {ny}" fill="none" stroke="{colors[i]}" stroke-width="1.4" stroke-dasharray="5 7" opacity="0.65" class="dash-flow"/>'
        )

    if len(featured) >= 4:
        parts.append(
            f'  <path d="M 92 156 Q 500 84 908 156" fill="none" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="3 9" opacity="0.55"/>'
        )
        parts.append(
            f'  <path d="M 114 326 Q 500 392 886 326" fill="none" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="3 9" opacity="0.55"/>'
        )

    # Central hub node
    parts.append(f"""
  <circle cx="{hub_x}" cy="{hub_y}" r="52" fill="none" stroke="{t['accent']}" stroke-width="1" stroke-dasharray="3 6" opacity="0.5" class="orbit-cw"/>
  <circle cx="{hub_x}" cy="{hub_y}" r="36" fill="{t['panel_bg']}" stroke="{t['accent_cyan']}" stroke-width="1.8" filter="url(#{p}-soft-glow)"/>
  <text x="{hub_x}" y="{hub_y - 2}" text-anchor="middle" class="sans" font-size="13" font-weight="800" fill="{t['text']}">{esc(config['display_name'].upper())}</text>
  <text x="{hub_x}" y="{hub_y + 13}" text-anchor="middle" class="mono" font-size="8.5" letter-spacing="1.2" fill="{t['accent_cyan']}">CORE</text>""")

    # Repo nodes + label cards
    for i, repo in enumerate(featured[:4]):
        nx, ny, side = node_positions[i]
        col = colors[i % len(colors)]
        mono = "".join(part[0] for part in re.split(r"[-_]", repo["name"]) if part)[:2].upper() or "RP"
        stars_n = repo.get("stargazers_count", 0)
        badge = f"★ {stars_n}" if stars_n > 0 else fmt_month_year(repo.get("pushed_at"))
        label_w = 220
        lx = nx - label_w - 30 if side == "right" else nx + 30
        # Keep label inside canvas
        if lx < 36:
            lx = nx + 28
        if lx + label_w > w - 36:
            lx = nx - label_w - 28
        ly = ny - 34

        parts.append(f"""
  <g>
    <circle cx="{nx}" cy="{ny}" r="22" fill="{t['panel_bg']}" stroke="{col}" stroke-width="1.6"/>
    <circle cx="{nx}" cy="{ny}" r="27" fill="none" stroke="{col}" stroke-width="0.8" opacity="0.35"/>
    <text x="{nx}" y="{ny + 4.5}" text-anchor="middle" class="mono" font-size="12" font-weight="700" fill="{col}">{esc(mono)}</text>
    <rect x="{lx}" y="{ly}" width="{label_w}" height="68" rx="12" fill="{t['panel_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="{lx + 14}" y="{ly + 25}" class="sans" font-size="13.5" font-weight="700" fill="{t['text']}">{esc(repo['display_name'])}</text>
    <text x="{lx + 14}" y="{ly + 45}" class="mono" font-size="10.5" fill="{col}">{esc(repo['label'])}</text>
    <text x="{lx + label_w - 14}" y="{ly + 45}" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}">{esc(badge)}</text>
    <rect x="{lx + 14}" y="{ly + 56}" width="32" height="2.5" rx="1.25" fill="{col}" opacity="0.85"/>
  </g>""")

    parts.append("</svg>")
    return "\n".join(parts)


def render_timeline(t: dict[str, str], featured: list[dict[str, Any]]) -> str:
    w, h = 1000, 330
    p = f"tl-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">PROJECT LAUNCH SEQUENCE</text>
  <text x="44" y="72" class="sans" font-size="25" font-weight="800" fill="{t['text']}">Where the work went next</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">CHRONOLOGICAL · LAST PUSH</text>""")

    ordered = sorted(featured[:4], key=lambda r: r.get("pushed_at") or "")
    axis_y = 196
    parts.append(
        f'  <line x1="72" y1="{axis_y}" x2="{w - 72}" y2="{axis_y}" stroke="{t["accent"]}" stroke-width="1.6" stroke-dasharray="6 7" opacity="0.7" class="dash-flow"/>'
    )

    colors = [t["accent_teal"], t["accent"], t["accent_cyan"], t["accent_violet"]]
    xs = [150, 385, 620, 855] if len(ordered) == 4 else [
        72 + (w - 144) * (i + 0.5) / max(1, len(ordered)) for i in range(len(ordered))
    ]
    for i, repo in enumerate(ordered):
        x = xs[i]
        above = i % 2 == 0
        col = colors[i % len(colors)]
        card_w = 212
        card_h = 84
        cx = max(28, min(w - 28 - card_w, x - card_w / 2))
        cy = axis_y - 26 - card_h if above else axis_y + 26
        stem_y2 = cy + card_h if above else cy
        date_str = f"0{i + 1} / {fmt_month_year(repo.get('pushed_at'))}"
        desc_lines = wrap_text(repo["description"], max_chars=29, max_lines=2)

        parts.append(f"""
  <g>
    <line x1="{x:.1f}" y1="{axis_y}" x2="{x:.1f}" y2="{stem_y2:.1f}" stroke="{col}" stroke-width="1.3" opacity="0.8"/>
    <circle cx="{x:.1f}" cy="{axis_y}" r="8" fill="{t['bg0']}" stroke="{col}" stroke-width="2.2"/>
    <circle cx="{x:.1f}" cy="{axis_y}" r="3" fill="{col}"/>
    <rect x="{cx:.1f}" y="{cy:.1f}" width="{card_w}" height="{card_h}" rx="12" fill="{t['panel_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
    <text x="{cx + 14:.1f}" y="{cy + 20:.1f}" class="mono" font-size="10" font-weight="600" fill="{col}">{esc(date_str)}</text>
    <text x="{cx + 14:.1f}" y="{cy + 40:.1f}" class="sans" font-size="13.5" font-weight="700" fill="{t['text']}">{esc(repo['display_name'])}</text>""")
        for li, dl in enumerate(desc_lines):
            parts.append(
                f'    <text x="{cx + 14:.1f}" y="{cy + 58 + li * 14:.1f}" class="sans" font-size="10.8" fill="{t["text_sub"]}">{esc(dl)}</text>'
            )
        parts.append("  </g>")

    parts.append("</svg>")
    return "\n".join(parts)


def render_stats(t: dict[str, str], stats: dict[str, int]) -> str:
    w, h = 1000, 232
    p = f"stat-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">PROFILE SIGNAL</text>
  <text x="44" y="70" class="sans" font-size="24" font-weight="800" fill="{t['text']}">Momentum, made visible</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">UPDATED {esc(stats['updated_date'])}</text>""")

    items = [
        ("REPOSITORIES", fmt_num(stats["repos"]), t["accent_cyan"]),
        ("STARS", fmt_num(stats["stars"]), t["accent"]),
        ("CONTRIBUTIONS", fmt_num(stats["contributions"]), t["accent_violet"]),
        ("FOLLOWERS", fmt_num(stats["followers"]), t["accent_teal"]),
    ]
    xs = [148, 382, 618, 852]
    node_y = 176
    parts.append(
        f'  <line x1="{xs[0]}" y1="{node_y}" x2="{xs[-1]}" y2="{node_y}" stroke="{t["border"]}" stroke-width="1.4" stroke-dasharray="5 7"/>'
    )
    for (label, val, col), x in zip(items, xs):
        parts.append(f"""
  <g>
    <text x="{x}" y="114" text-anchor="middle" class="mono" font-size="10.5" font-weight="600" letter-spacing="1.5" fill="{t['text_muted']}">{label}</text>
    <text x="{x}" y="152" text-anchor="middle" class="sans" font-size="38" font-weight="800" fill="{t['text']}">{esc(val)}</text>
    <circle cx="{x}" cy="{node_y}" r="11" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="1.6" class="pulse"/>
    <circle cx="{x}" cy="{node_y}" r="4" fill="{col}" filter="url(#{p}-soft-glow)"/>
  </g>""")

    parts.append(
        f'  <text x="500" y="212" text-anchor="middle" class="mono" font-size="10.5" letter-spacing="1.1" fill="{t["text_muted"]}">PUBLIC GISTS · {stats["gists"]}   •   BUILDING SINCE · {stats["since_year"]}   •   {stats["active_days"]} ACTIVE DAYS</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def render_heatmap(t: dict[str, str], contribs: dict[str, Any]) -> str:
    w, h = 1000, 278
    p = f"hm-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    total = contribs["total"]
    active = contribs["active_days"]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">CONTRIBUTION ENERGY</text>
  <text x="44" y="72" class="sans" font-size="25" font-weight="800" fill="{t['text']}">Every day leaves a trace</text>
  <text x="{w - 44}" y="42" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.4" fill="{t['text_muted']}">LAST 52 WEEKS</text>""")

    # Build 52x7 grid aligned to Sunday rows from sorted (date, level)
    days = contribs["days"][-364:]
    if len(days) < 364:
        pad = [(f"pad-{i}", 0) for i in range(364 - len(days))]
        days = pad + days

    grid_x = 58
    grid_y = 98
    cell_x = (w - 116) / 51.0
    cell_y = 18.0
    dot_colors = [t["dot_empty"], t["dot_l1"], t["dot_l2"], t["dot_l3"], t["dot_l4"]]
    radii = [2.1, 4.0, 5.1, 6.2, 7.2]

    for idx, (_date, lvl) in enumerate(days):
        week, dow = divmod(idx, 7)
        cx = grid_x + week * cell_x
        cy = grid_y + dow * cell_y
        lv = max(0, min(4, int(lvl)))
        if lv == 0:
            parts.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radii[0]}" fill="{dot_colors[0]}"/>')
        else:
            glow_attr = f' filter="url(#{p}-soft-glow)"' if lv >= 2 else ""
            parts.append(
                f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radii[lv]}" fill="{dot_colors[lv]}"{glow_attr} class="pulse"/>'
            )

    # Bottom intensity bar + summary
    parts.append(
        f'  <text x="58" y="246" class="mono" font-size="11" fill="{t["text_sub"]}">{fmt_num(total)} contributions · {active} active days · brighter stars mark busier days</text>'
    )
    lx = w - 210
    parts.append(f'  <text x="{lx - 10}" y="246" text-anchor="end" class="mono" font-size="10" fill="{t["text_muted"]}">Less</text>')
    for i in range(5):
        parts.append(f'  <circle cx="{lx + i * 18}" cy="242" r="{radii[i] * 0.85:.1f}" fill="{dot_colors[i]}"/>')
    parts.append(f'  <text x="{lx + 5 * 18}" y="246" class="mono" font-size="10" fill="{t["text_muted"]}">More</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def render_social(t: dict[str, str], config: dict[str, Any]) -> str:
    w, h = 1000, 250
    p = f"soc-{t['name']}"
    parts = [svg_card_frame(w, h, t, p)]
    parts.append(f"""
  <text x="44" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['accent_cyan']}">OPEN CHANNEL</text>
  <text x="44" y="74" class="sans" font-size="26" font-weight="800" fill="{t['text']}">Build the next chapter</text>""")

    rows: list[tuple[str, str, str, str]] = [
        ("GH", "GITHUB", f"@{config['username']}", t["accent_cyan"]),
    ]
    socials = config.get("socials", {})
    if socials.get("website"):
        rows.append(("WB", "WEBSITE", short_host(socials["website"]), t["accent"]))
    if socials.get("linkedin"):
        rows.append(("IN", "LINKEDIN", short_host(socials["linkedin"]), t["accent_violet"]))
    if socials.get("x"):
        rows.append(("X", "X / TWITTER", short_host(socials["x"]), t["accent_cyan"]))
    if socials.get("email"):
        rows.append(("EM", "EMAIL", socials["email"], t["accent_teal"]))
    if len(rows) < 3:
        rows.append(("LO", "LOCATION", config["location"], t["accent_violet"]))
    if len(rows) < 3:
        rows.append(("FO", "FOCUS", " · ".join(i["name"] for i in config["focus_items"][:3]), t["accent_teal"]))

    rows = rows[:3]
    for i, (ico, lbl, val, col) in enumerate(rows):
        ry = 100 + i * 44
        parts.append(f"""
  <g transform="translate(44, {ry})">
    <circle cx="17" cy="17" r="16" fill="{col}" fill-opacity="0.14" stroke="{col}" stroke-opacity="0.55" stroke-width="1.2"/>
    <text x="17" y="21" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{col}">{esc(ico)}</text>
    <text x="48" y="13" class="mono" font-size="9.5" font-weight="600" letter-spacing="1.4" fill="{t['text_muted']}">{esc(lbl)}</text>
    <text x="48" y="29" class="sans" font-size="14" font-weight="700" fill="{t['text']}">{esc(val)}</text>
  </g>""")

    # Concentric orbital radar graphic on the right
    ocx, ocy = 810, 128
    for r, op, dash in [(32, 0.7, ""), (58, 0.45, "4 6"), (84, 0.35, "2 8"), (108, 0.22, "")]:
        da = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'  <circle cx="{ocx}" cy="{ocy}" r="{r}" fill="none" stroke="{t["accent"]}" stroke-width="1.2" opacity="{op}"{da}/>'
        )
    parts.append(f"""
  <g class="orbit-cw">
    <circle cx="{ocx + 58}" cy="{ocy}" r="5" fill="{t['accent_cyan']}" filter="url(#{p}-soft-glow)"/>
    <circle cx="{ocx - 58}" cy="{ocy}" r="3.5" fill="{t['accent_teal']}"/>
  </g>
  <g class="orbit-ccw">
    <circle cx="{ocx}" cy="{ocy - 84}" r="4.5" fill="{t['accent_violet']}" filter="url(#{p}-soft-glow)"/>
  </g>
  <circle cx="{ocx}" cy="{ocy}" r="11" fill="{t['accent_cyan']}" filter="url(#{p}-soft-glow)" class="pulse"/>
  <circle cx="{ocx}" cy="{ocy}" r="4.5" fill="{t['bg0']}"/>""")

    parts.append("</svg>")
    return "\n".join(parts)


def picture_block(name: str, alt: str) -> str:
    return (
        f"<picture>\n"
        f'  <source media="(prefers-color-scheme: light)" srcset="./assets/generated/light/{name}.svg" />\n'
        f'  <source media="(prefers-color-scheme: dark)" srcset="./assets/generated/dark/{name}.svg" />\n'
        f'  <img src="./assets/generated/dark/{name}.svg" width="100%" alt="{esc(alt)}" />\n'
        f"</picture>"
    )


def build_links_html(config: dict[str, Any]) -> str:
    links = [f'<a href="https://github.com/{esc(config["username"])}">GitHub</a>']
    socials = config.get("socials", {})
    labels = [
        ("website", "Website"),
        ("linkedin", "LinkedIn"),
        ("x", "X"),
        ("youtube", "YouTube"),
        ("instagram", "Instagram"),
    ]
    for key, label in labels:
        url = (socials.get(key) or "").strip()
        if url:
            links.append(f'<a href="{esc(url)}">{label}</a>')
    email = (socials.get("email") or "").strip()
    if email:
        href = email if email.startswith("mailto:") else f"mailto:{email}"
        links.append(f'<a href="{esc(href)}">Email</a>')
    return " &nbsp;·&nbsp; ".join(links)


def render_readme(
    config: dict[str, Any],
    stats: dict[str, int],
    languages: list[tuple[str, int, float]],
    featured: list[dict[str, Any]],
    contribs: dict[str, Any],
) -> str:
    divider = '<p align="center"><sub>✦ ───────────────────────────── ✦</sub></p>'
    focus_pills = " · ".join(f"<code>{esc(i['name'])}</code>" for i in config["focus_items"][:3])
    lang_summary = " · ".join(name for name, _, _ in languages[:8])
    links_html = build_links_html(config)

    # 4-column featured repo table
    repo_cells = []
    for repo in featured[:4]:
        live = repo.get("homepage") or ""
        live_tag = f' · <a href="{esc(live)}">Live</a>' if live else ""
        stars = repo.get("stargazers_count", 0)
        meta = f"{esc(repo['label'])} · ★ {stars}" if stars > 0 else f"{esc(repo['label'])} · {fmt_month_year(repo.get('pushed_at'))}"
        repo_cells.append(
            f'<td width="25%" valign="top">\n'
            f'  <p><a href="{esc(repo["html_url"])}"><strong>{esc(repo["display_name"])}</strong></a></p>\n'
            f'  <p>{esc(repo["description"])}</p>\n'
            f'  <p><sub>{meta}{live_tag}</sub></p>\n'
            f'</td>'
        )
    repo_table = '<table width="100%">\n<tr>\n' + "\n".join(repo_cells) + "\n</tr>\n</table>"

    streak_text = (
        f"{contribs['current_streak']} day current streak · "
        f"{contribs['longest_streak']} day longest streak · "
        f"{contribs['active_days']} active days"
    )

    return f"""<div align="center">

<p><sub>{esc(config['eyebrow_tag'])}</sub></p>

{picture_block("hero", f"{config['display_name']} animated Living Identity hero and ASCII portrait")}

<p><strong>{esc(config['role'])}</strong> · {esc(config['location'])}</p>
<p>{esc(config['tagline'])}</p>
<p>{links_html}</p>

</div>

{divider}

<h2>Identity, with signal</h2>

<table width="100%">
<tr>
<td width="62%" valign="top">

<p>{esc(config['about_bio'])}</p>

<p><strong>Focus:</strong> {focus_pills}</p>

<p><sub>{esc(config['about_subnote'])}</sub></p>

</td>
<td width="38%" valign="top">

<p><code>LIVE SIGNAL</code></p>

<p>
<strong>{fmt_num(stats['repos'])}</strong> repos<br/>
<strong>{fmt_num(stats['stars'])}</strong> stars<br/>
<strong>{fmt_num(stats['contributions'])}</strong> contributions<br/>
<strong>{fmt_num(stats['followers'])}</strong> followers
</p>

</td>
</tr>
</table>

{divider}

<h2>What moves the work</h2>

{picture_block("highlights", f"{config['display_name']} current focus areas")}

<p align="center"><sub>{esc(config.get('highlights_caption', ''))}</sub></p>

{divider}

<h2>The tools behind the signal</h2>

{picture_block("stack", f"{config['display_name']} technology spectrum")}

<p align="center"><sub>{esc(lang_summary)} · {esc(config.get('stack_caption_note', 'chosen for the work'))}</sub></p>

{divider}

<h2>Built, shipped, shared</h2>

{picture_block("projects", f"{config['display_name']} project constellation")}

<br/>

{picture_block("timeline", f"{config['display_name']} project launch timeline")}

<br/>

{repo_table}

{divider}

<h2>Momentum, made visible</h2>

{picture_block("stats", f"{config['display_name']} profile signal stats")}

{divider}

<h2>The trail behind the work</h2>

{picture_block("heatmap", f"{config['display_name']} contribution energy heatmap")}

<p align="center"><sub>{esc(streak_text)}</sub></p>

{divider}

<div align="center">

<p><sub>KEEP THE SIGNAL MOVING</sub></p>

<h2>{esc(config['contact_heading'])}</h2>

<p>{esc(config['contact_copy'])}</p>

{picture_block("social", f"Connect with {config['display_name']}")}

<p>{links_html}</p>

<p><sub>{esc(config['display_name'])} · Auto-updated daily via GitHub Actions · Aurora SVG Profile</sub></p>

</div>
"""


def select_featured(config: dict[str, Any], repos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_name = {r["name"]: r for r in repos if not r.get("fork")}
    overrides = config.get("repo_overrides", {})
    chosen: list[dict[str, Any]] = []

    for name in config.get("featured_repos", []):
        if name in by_name:
            r = by_name[name]
            ov = overrides.get(name, {})
            chosen.append(
                {
                    "name": r["name"],
                    "display_name": ov.get("display_name", r["name"]),
                    "description": ov.get("description") or r.get("description") or "Public repository.",
                    "label": ov.get("label") or r.get("language") or "Code",
                    "html_url": r["html_url"],
                    "homepage": (r.get("homepage") or "").strip(),
                    "stargazers_count": r.get("stargazers_count", 0),
                    "pushed_at": r.get("pushed_at") or r.get("updated_at"),
                    "created_at": r.get("created_at"),
                }
            )

    if len(chosen) < 4:
        used = {c["name"] for c in chosen}
        fallback = sorted(
            [r for r in repos if not r.get("fork") and r["name"] not in used],
            key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at") or ""),
            reverse=True,
        )
        for r in fallback[: 4 - len(chosen)]:
            chosen.append(
                {
                    "name": r["name"],
                    "display_name": r["name"],
                    "description": r.get("description") or "Public repository.",
                    "label": r.get("language") or "Code",
                    "html_url": r["html_url"],
                    "homepage": (r.get("homepage") or "").strip(),
                    "stargazers_count": r.get("stargazers_count", 0),
                    "pushed_at": r.get("pushed_at") or r.get("updated_at"),
                    "created_at": r.get("created_at"),
                }
            )
    return chosen


def compute_languages(config: dict[str, Any], lang_totals: dict[str, int]) -> list[tuple[str, int, float]]:
    ignored = set(config.get("ignore_languages", []))
    filtered = [(k, v) for k, v in lang_totals.items() if k not in ignored and v > 0]
    filtered.sort(key=lambda item: -item[1])
    total_bytes = sum(v for _, v in filtered) or 1
    max_n = int(config.get("max_languages", 8))
    return [(k, v, (v / total_bytes) * 100.0) for k, v in filtered[:max_n]]


def main() -> None:
    cache_dir: Path | None = None
    if "--cache-dir" in sys.argv:
        idx = sys.argv.index("--cache-dir")
        if idx + 1 < len(sys.argv):
            cache_dir = Path(sys.argv[idx + 1])

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    data = load_cache_or_fetch(config, cache_dir)
    profile = data["profile"]
    repos = data["repos"]
    contribs = data["contribs"]

    public_repos = [r for r in repos if not r.get("fork")]
    total_stars = sum(r.get("stargazers_count", 0) for r in public_repos)
    created_year = (profile.get("created_at") or "2020")[:4]
    stats = {
        "repos": profile.get("public_repos", len(public_repos)),
        "stars": total_stars,
        "contributions": contribs["total"],
        "followers": profile.get("followers", 0),
        "gists": profile.get("public_gists", 0),
        "active_days": contribs["active_days"],
        "since_year": int(created_year) if created_year.isdigit() else 2020,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }

    languages = compute_languages(config, data["lang_totals"])
    featured = select_featured(config, repos)

    bias_y = float(config.get("portrait_crop_bias_y", 0.22))
    contrast = float(config.get("portrait_contrast", 1.35))
    portrait_style = str(config.get("portrait_style", "aurora")).lower()
    cells_dark = image_to_halftone_cells(
        data["avatar_bytes"], grid_size=64, mode="dark", style=portrait_style, bias_y=bias_y, contrast=contrast
    )
    cells_light = image_to_halftone_cells(
        data["avatar_bytes"], grid_size=64, mode="light", style=portrait_style, bias_y=bias_y, contrast=contrast
    )

    for mode, theme in THEMES.items():
        mode_dir = OUT_DIR / mode
        mode_dir.mkdir(parents=True, exist_ok=True)
        halftone_cells = cells_dark if mode == "dark" else cells_light
        cards = {
            "hero": render_hero(theme, config, stats, halftone_cells),
            "highlights": render_highlights(theme, config),
            "stack": render_stack(theme, languages),
            "projects": render_constellation(theme, config, featured),
            "timeline": render_timeline(theme, featured),
            "stats": render_stats(theme, stats),
            "heatmap": render_heatmap(theme, contribs),
            "social": render_social(theme, config),
        }
        for name, svg in cards.items():
            (mode_dir / f"{name}.svg").write_text(svg, encoding="utf-8")

    readme = render_readme(config, stats, languages, featured, contribs)
    README_PATH.write_text(readme, encoding="utf-8")

    photo_src = str(find_local_portrait() or "GitHub avatar")
    print(f"Generated 16 SVGs (8 dark + 8 light) and README.md for @{config['username']}")
    print(f"Portrait source: {photo_src}")
    print(f"Stats: repos={stats['repos']} stars={stats['stars']} contribs={stats['contributions']} followers={stats['followers']} streak={contribs['current_streak']}d")


if __name__ == "__main__":
    main()
