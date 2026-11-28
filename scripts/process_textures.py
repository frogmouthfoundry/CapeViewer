#!/usr/bin/env python3
"""
Convert and clean _refs/textures/*.HEIC into seamless 1024x1024 PBR albedo textures
in assets/textures/ for Blender, RealityKit (USDZ), and Three.js (GLB).

Uses ImageMagick (`magick`) for HEIC decoding, deskewing, resizing, and JPEG output,
and NumPy for illumination flattening, hair/speck cleanup, and seamless tiling.
"""

import os
import subprocess
import tempfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "_refs", "textures")
OUT_DIR = os.path.join(ROOT, "assets", "textures")
SIZE = 1024


def read_ppm(path: str) -> np.ndarray:
    with open(path, "rb") as f:
        magic = f.readline().strip()
        assert magic == b"P6", f"Unexpected PPM magic: {magic}"
        tokens = []
        while len(tokens) < 3:
            line = f.readline()
            if line.startswith(b"#"):
                continue
            tokens.extend(line.split())
        w, h, maxval = int(tokens[0]), int(tokens[1]), int(tokens[2])
        assert maxval == 255
        data = np.frombuffer(f.read(w * h * 3), dtype=np.uint8)
        return data.reshape((h, w, 3)).astype(np.float32)


def write_ppm(path: str, img: np.ndarray) -> None:
    arr = np.clip(np.round(img), 0, 255).astype(np.uint8)
    h, w, _ = arr.shape
    with open(path, "wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode("ascii"))
        f.write(arr.tobytes())


def load_heic(heic_path: str, extra_args=None) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tf:
        tmp = tf.name
    try:
        cmd = ["magick", heic_path, "-auto-orient"]
        if extra_args:
            cmd.extend(extra_args)
        cmd.extend(["-depth", "8", f"ppm:{tmp}"])
        subprocess.run(cmd, check=True)
        return read_ppm(tmp)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def save_jpg(img: np.ndarray, out_path: str, quality: int = 88) -> None:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tf:
        tmp = tf.name
    try:
        write_ppm(tmp, img)
        subprocess.run(
            [
                "magick",
                tmp,
                "-resize",
                f"{SIZE}x{SIZE}!",
                "-strip",
                "-interlace",
                "Plane",
                "-quality",
                str(quality),
                out_path,
            ],
            check=True,
        )
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def gaussian_blur_fft(img: np.ndarray, sigma: float) -> np.ndarray:
    """Fast separable-style Gaussian blur via FFT with reflect padding."""
    h, w = img.shape[:2]
    pad = int(min(max(3 * sigma, 32), min(h, w) // 2))
    padded = np.pad(img, ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    ph, pw = padded.shape[:2]
    fy = np.fft.fftfreq(ph)[:, None]
    fx = np.fft.fftfreq(pw)[None, :]
    kernel = np.exp(-2.0 * (np.pi * sigma) ** 2 * (fx**2 + fy**2))
    out = np.empty_like(padded)
    for c in range(3):
        f_img = np.fft.fft2(padded[:, :, c])
        out[:, :, c] = np.fft.ifft2(f_img * kernel).real
    return out[pad : pad + h, pad : pad + w, :]


def flatten_illumination(
    img: np.ndarray,
    sigma: float = 120.0,
    strength: float = 0.85,
    target_mean=None,
) -> np.ndarray:
    """Remove low-frequency lighting gradients / glare while preserving local texture."""
    low = gaussian_blur_fft(img, sigma=sigma)
    mean_rgb = np.mean(img, axis=(0, 1), keepdims=True) if target_mean is None else np.array(target_mean, dtype=np.float32).reshape((1, 1, 3))
    # Multiplicative correction blended by strength
    eps = 1e-3
    ratio = mean_rgb / np.maximum(low, eps)
    corrected = img * (1.0 - strength + strength * ratio)
    return np.clip(corrected, 0, 255)


def make_seamless_crossfade(
    img: np.ndarray,
    blend_x: float = 0.16,
    blend_y: float = 0.16,
) -> np.ndarray:
    """
    Make a texture tile seamlessly by rolling by 50% and blending the central seam
    using a smooth cosine window from the unrolled interior.
    Set blend_x=0 or blend_y=0 to skip blending along an axis that already wraps naturally.
    """
    h, w, _ = img.shape
    out = img.copy()

    if blend_x > 0:
        half_w = w // 2
        rolled = np.roll(out, shift=half_w, axis=1)
        bw = max(8, int(w * blend_x))
        # Mask centered on the seam at x = half_w (which was edge 0 / w-1)
        x = np.arange(w)
        dist = np.abs(x - half_w)
        # Weight for `out` (the unrolled interior) near the seam of `rolled`
        t = np.clip(dist / bw, 0.0, 1.0)
        alpha = 0.5 * (1.0 + np.cos(np.pi * t))  # 1 at seam, 0 outside bw
        alpha = alpha[None, :, None]
        out = rolled * (1.0 - alpha) + out * alpha

    if blend_y > 0:
        half_h = h // 2
        rolled = np.roll(out, shift=half_h, axis=0)
        bh = max(8, int(h * blend_y))
        y = np.arange(h)
        dist = np.abs(y - half_h)
        t = np.clip(dist / bh, 0.0, 1.0)
        alpha = 0.5 * (1.0 + np.cos(np.pi * t))
        alpha = alpha[:, None, None]
        out = rolled * (1.0 - alpha) + out * alpha

    return out


def remove_dark_specks(img: np.ndarray, threshold: float = 28.0, radius: int = 4) -> np.ndarray:
    """Suppress thin dark hairs/dust flecks by replacing strong negative local outliers."""
    blur = gaussian_blur_fft(img, sigma=float(radius))
    luma = 0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]
    blur_luma = 0.299 * blur[:, :, 0] + 0.587 * blur[:, :, 1] + 0.114 * blur[:, :, 2]
    diff = blur_luma - luma
    mask = np.clip((diff - threshold) / 15.0, 0.0, 1.0)[:, :, None]
    return img * (1.0 - mask) + blur * mask


def crop_frac(img: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    h, w = img.shape[:2]
    return img[int(h * y0) : int(h * y1), int(w * x0) : int(w * x1), :]


def resize_np(img: np.ndarray, size: int = SIZE) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tf1, tempfile.NamedTemporaryFile(
        suffix=".ppm", delete=False
    ) as tf2:
        p1, p2 = tf1.name, tf2.name
    try:
        write_ppm(p1, img)
        subprocess.run(["magick", p1, "-resize", f"{size}x{size}!", f"ppm:{p2}"], check=True)
        return read_ppm(p2)
    finally:
        for p in (p1, p2):
            if os.path.exists(p):
                os.remove(p)


def process_all():
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. marble.HEIC -> marble.jpg (light white/grey floor marble)
    # Crop away left grout line (x < 0.08) and bottom-right heavy shadow (y > 0.65)
    print("Processing marble...")
    img = load_heic(os.path.join(SRC_DIR, "marble.HEIC"), ["-resize", "1600x"])
    img = crop_frac(img, 0.10, 0.04, 0.96, 0.68)
    img = remove_dark_specks(img, threshold=22.0, radius=3)
    img = flatten_illumination(img, sigma=110.0, strength=0.92, target_mean=[218, 217, 214])
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.20, blend_y=0.20)
    save_jpg(img, os.path.join(OUT_DIR, "marble.jpg"))

    # 2. woodgrain1.HEIC -> woodgrain1.jpg (warm oak bedroom/study/closet flooring)
    # Horizontal planks; detect exact plank seam rows so vertical tiling lands on real plank seams!
    print("Processing woodgrain1...")
    img = load_heic(os.path.join(SRC_DIR, "woodgrain1.HEIC"), ["-resize", "1600x"])
    gray = np.mean(img, axis=2)
    row_means = np.mean(gray, axis=1)
    # Local minima in row_means correspond to horizontal plank seams
    h_img = img.shape[0]
    # Find darkest rows in expected bands: ~11%, ~35%, ~60%, ~86%
    seams = []
    for lo, hi in [(0.06, 0.16), (0.30, 0.42), (0.54, 0.66), (0.80, 0.92)]:
        a, b = int(h_img * lo), int(h_img * hi)
        seams.append(a + int(np.argmin(row_means[a:b])))
    print("  woodgrain1 plank seams (y):", seams)
    # Crop from seam[0] to seam[-1] (exactly 3 full planks vertically!)
    img = img[seams[0] : seams[-1], int(img.shape[1] * 0.03) : int(img.shape[1] * 0.97), :]
    img = remove_dark_specks(img, threshold=32.0, radius=3)
    img = flatten_illumination(img, sigma=130.0, strength=0.80)
    img = resize_np(img, SIZE)
    # Wrap horizontally with crossfade; tiny vertical edge blend since top/bottom are both plank seams
    img = make_seamless_crossfade(img, blend_x=0.18, blend_y=0.02)
    save_jpg(img, os.path.join(OUT_DIR, "woodgrain1.jpg"))

    # 3. woodgrain2.HEIC -> woodgrain2.jpg (balcony & AC ledge light weathered wood deck planks)
    # Slightly rotated (~2.5 deg clockwise), vertical planks; deskew counter-clockwise
    print("Processing woodgrain2...")
    img = load_heic(os.path.join(SRC_DIR, "woodgrain2.HEIC"), ["-rotate", "+1.4", "-resize", "1600x"])
    # Avoid rotated border corners and dark bottom-right strip
    img = crop_frac(img, 0.04, 0.04, 0.95, 0.92)
    # Detect vertical plank seams
    col_means = np.mean(img, axis=(0, 2))
    w_img = img.shape[1]
    s1 = int(w_img * 0.20) + int(np.argmin(col_means[int(w_img * 0.20) : int(w_img * 0.38)]))
    s2 = int(w_img * 0.65) + int(np.argmin(col_means[int(w_img * 0.65) : int(w_img * 0.85)]))
    plank_w = s2 - s1
    print(f"  woodgrain2 vertical seams: x={s1}, x={s2} (plank_w={plank_w})")
    # Take 2 full plank widths centered around s1..s2+plank_w if possible, or s1..s2 (1 full plank)
    # Actually keeping ~2 full planks horizontally looks great and tiles cleanly at seams!
    x_start = max(0, s1 - plank_w // 2)
    x_end = min(w_img, x_start + 2 * plank_w)
    if x_end - x_start < int(1.8 * plank_w):
        x_start, x_end = s1, s2
    img = img[:, x_start:x_end, :]
    img = flatten_illumination(img, sigma=120.0, strength=0.85)
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.03, blend_y=0.16)
    save_jpg(img, os.path.join(OUT_DIR, "woodgrain2.jpg"))

    # 4. woodtrim.HEIC -> woodtrim.jpg (dark espresso wood trim, loft, stairs)
    # Remove specular reflection patch on left-center; target dark espresso albedo from non-glare region
    print("Processing woodtrim...")
    img = load_heic(os.path.join(SRC_DIR, "woodtrim.HEIC"), ["-resize", "1600x"])
    img = crop_frac(img, 0.06, 0.05, 0.94, 0.93)
    # Sample target dark wood color from the clean top-right area (low glare)
    ref_patch = crop_frac(img, 0.55, 0.05, 0.90, 0.40)
    target = np.mean(ref_patch, axis=(0, 1))
    # Slightly darken target so it reads rich dark espresso without washout
    target = np.minimum(target, np.array([58.0, 54.0, 50.0]))
    img = flatten_illumination(img, sigma=90.0, strength=0.95, target_mean=target)
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.18, blend_y=0.18)
    save_jpg(img, os.path.join(OUT_DIR, "woodtrim.jpg"))

    # 5. walls.HEIC -> walls.jpg (interior matte off-white walls)
    print("Processing walls...")
    img = load_heic(os.path.join(SRC_DIR, "walls.HEIC"), ["-resize", "1400x"])
    img = crop_frac(img, 0.15, 0.10, 0.90, 0.80)
    # Brighten neutral matte off-white wall albedo (raw phone photo was underexposed grey)
    img = flatten_illumination(img, sigma=100.0, strength=0.98, target_mean=[232, 231, 227])
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.20, blend_y=0.20)
    save_jpg(img, os.path.join(OUT_DIR, "walls.jpg"))

    # 6. kitchen_counter.HEIC -> kitchen_counter.jpg (dark charcoal speckled stone)
    # Crop sharp lower-middle flat band free of top glare/reflection
    print("Processing kitchen_counter...")
    img = load_heic(os.path.join(SRC_DIR, "kitchen_counter.HEIC"), ["-resize", "1600x"])
    img = crop_frac(img, 0.08, 0.50, 0.92, 0.94)
    img = flatten_illumination(img, sigma=90.0, strength=0.92, target_mean=[62, 60, 58])
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.20, blend_y=0.20)
    save_jpg(img, os.path.join(OUT_DIR, "kitchen_counter.jpg"))

    # 7. bathroom-counter.HEIC -> bathroom_counter.jpg (dark black/gold-veined marble)
    print("Processing bathroom-counter...")
    img = load_heic(os.path.join(SRC_DIR, "bathroom-counter.HEIC"), ["-resize", "1600x"])
    img = crop_frac(img, 0.02, 0.22, 0.98, 0.94)
    img = flatten_illumination(img, sigma=130.0, strength=0.72, target_mean=[68, 66, 62])
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.18, blend_y=0.18)
    save_jpg(img, os.path.join(OUT_DIR, "bathroom_counter.jpg"))

    # 8. bedroom-ledge-BW.HEIC -> bedroom_ledge_bw.jpg (light grey speckled quartz/terrazzo)
    print("Processing bedroom-ledge-BW...")
    img = load_heic(os.path.join(SRC_DIR, "bedroom-ledge-BW.HEIC"), ["-resize", "1600x"])
    img = crop_frac(img, 0.04, 0.04, 0.90, 0.90)
    img = flatten_illumination(img, sigma=110.0, strength=0.92, target_mean=[186, 187, 189])
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.20, blend_y=0.20)
    save_jpg(img, os.path.join(OUT_DIR, "bedroom_ledge_bw.jpg"))

    # 9. wavy.HEIC -> wavy.jpg (Master Bath East accent wall textured horizontal wavy stone tiles)
    # Detect exact horizontal dark groove seams so vertical tiling wraps cleanly on a real groove!
    print("Processing wavy...")
    img = load_heic(os.path.join(SRC_DIR, "wavy.HEIC"), ["-resize", "1600x"])
    gray = np.mean(img, axis=2)
    row_means = np.mean(gray, axis=1)
    h_img = img.shape[0]
    grooves = []
    for lo, hi in [(0.14, 0.26), (0.46, 0.58), (0.76, 0.88)]:
        a, b = int(h_img * lo), int(h_img * hi)
        grooves.append(a + int(np.argmin(row_means[a:b])))
    print("  wavy horizontal grooves (y):", grooves)
    # Crop from groove[0] to groove[-1] (exact 2 full horizontal wave bands vertically -> ~25-30cm tall!)
    img = img[grooves[0] : grooves[-1], int(img.shape[1] * 0.02) : int(img.shape[1] * 0.98), :]
    img = flatten_illumination(img, sigma=120.0, strength=0.80)
    img = resize_np(img, SIZE)
    img = make_seamless_crossfade(img, blend_x=0.16, blend_y=0.02)
    save_jpg(img, os.path.join(OUT_DIR, "wavy.jpg"))

    print("All textures processed to:", OUT_DIR)


if __name__ == "__main__":
    process_all()
