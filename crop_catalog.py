"""
Traitement et organisation du catalogue photo CZ.Ceram.
Analyse, recadre et classe les photos de `photos-vrac/` vers `raw-images/`
sans modifier les originaux.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter, ImageOps

SOURCE_DIR = Path("photos-vrac")
OUTPUT_DIR = Path("raw-images")
MAX_WIDTH = 2000
JPEG_QUALITY = 92
MARGIN_RATIO = 0.17  # ~17% de marge respirante autour de la pièce


@dataclass(frozen=True)
class CatalogItem:
    source_name: str
    category: str
    target_name: str
    aspect_ratio: Optional[Tuple[int, int]]  # (w, h) ou None pour copie sans recadrage
    note: str = ""


CATALOG_PLAN: list[CatalogItem] = [
    # Soliflores (4:5 portrait)
    CatalogItem("20261213_140500.jpg", "soliflores", "cover.jpg", (4, 5), "Soliflore grenade blanc cristallisé"),
    CatalogItem("20261213_140431.jpg", "soliflores", "photo-2.jpg", (4, 5), "Petit soliflore dôme turquoise"),
    CatalogItem("20261213_140336.jpg", "soliflores", "photo-3.jpg", (4, 5), "Soliflore goutte céladon mat"),

    # Vases (4:5 portrait)
    CatalogItem("20261213_140344.jpg", "vases", "cover.jpg", (4, 5), "Vase marbré brun/blanc col ondulé (face)"),
    CatalogItem("20261213_140324.jpg", "vases", "photo-2.jpg", (4, 5), "Vase marbré brun/blanc col ondulé (plongée)"),
    CatalogItem("20261213_140535.jpg", "vases", "photo-3.jpg", (4, 5), "Vase sculptural noir et rouge cuivre"),
    CatalogItem("20261213_140516.jpg", "vases", "photo-4.jpg", (4, 5), "Grand vase bouteille blanc cristallisé"),
    CatalogItem("20261213_140446.jpg", "vases", "photo-5.jpg", (4, 5), "Petit vase ovoïde blanc à coulure brune"),

    # Bols (1:1 carré)
    CatalogItem("20261213_140414.jpg", "bols", "cover.jpg", (1, 1), "Bol boule émaillé gris-bleu moucheté"),
    CatalogItem("20261213_140626.jpg", "bols", "photo-2.jpg", (1, 1), "Bol bas émaillé blanc texture bullée"),
    CatalogItem("20261213_140611.jpg", "bols", "photo-3.jpg", (1, 1), "Bol bas en biscuit blanc mat"),
    CatalogItem("20261213_140725.jpg", "bols", "photo-4.jpg", (1, 1), "Bol sur pied beige à bord épais"),

    # Assiettes (1:1 carré)
    CatalogItem("20261213_140646.jpg", "assiettes", "cover.jpg", (1, 1), "Assiette creuse bleu moucheté"),
    CatalogItem("20261213_140708.jpg", "assiettes", "photo-2.jpg", (1, 1), "Assiette creuse céladon mouchetée"),
    CatalogItem("20261213_140653.jpg", "assiettes", "photo-3.jpg", (1, 1), "Assiette creuse blanche intérieur bleu ciel"),

    # Cylindres (4:5 portrait)
    CatalogItem("20261213_140553.jpg", "cylindres", "cover.jpg", (4, 5), "Cylindre raku blanc craquelé noir"),

    # À trier (photo multi-pièces)
    CatalogItem("20261213_140801.jpg", "_a-trier", "20261213_140801.jpg", None, "Photo de groupe multi-pièces"),
]

# Boîtes englobantes vérifiées visuellement (x0, y0, x1, y1) normalisées [0..1] sur l'image redressée EXIF.
# Utilisées après contrôle visuel pour éviter les artefacts de reflets ou plis sur le kraft.
VERIFIED_OBJECT_BOXES: Dict[str, Tuple[float, float, float, float]] = {
    "20261213_140500.jpg": (0.398, 0.185, 0.678, 0.752),
    "20261213_140431.jpg": (0.384, 0.305, 0.606, 0.768),
    "20261213_140344.jpg": (0.175, 0.312, 0.840, 0.742),
    "20261213_140535.jpg": (0.273, 0.298, 0.762, 0.748),
    "20261213_140516.jpg": (0.318, 0.163, 0.665, 0.768),
    "20261213_140446.jpg": (0.415, 0.292, 0.663, 0.798),
    "20261213_140414.jpg": (0.415, 0.198, 0.688, 0.648),
    "20261213_140611.jpg": (0.342, 0.385, 0.682, 0.822),
    "20261213_140646.jpg": (0.198, 0.260, 0.768, 0.700),
    "20261213_140708.jpg": (0.236, 0.178, 0.758, 0.614),
    "20261213_140653.jpg": (0.126, 0.244, 0.731, 0.684),
    "20261213_140553.jpg": (0.270, 0.378, 0.675, 0.728),
}


def _largest_central_component(mask: np.ndarray) -> Optional[np.ndarray]:
    """Retourne les coordonnées (y, x) de la composante connexe principale centrée."""
    h, w = mask.shape
    visited = np.zeros_like(mask, dtype=bool)
    cy, cx = h * 0.48, w * 0.50
    best_pts = None
    best_score = -1.0

    for y in range(int(h * 0.15), int(h * 0.85), 3):
        for x in range(int(w * 0.15), int(w * 0.85), 3):
            if mask[y, x] and not visited[y, x]:
                stack = [(y, x)]
                visited[y, x] = True
                pts = []
                while stack:
                    py, px = stack.pop()
                    pts.append((py, px))
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = py + dy, px + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            stack.append((ny, nx))
                pts_arr = np.asarray(pts)
                my, mx = pts_arr.mean(axis=0)
                dist = float(np.hypot(my - cy, mx - cx))
                score = len(pts) / (1.0 + dist * 0.04)
                if score > best_score:
                    best_score = score
                    best_pts = pts_arr
    return best_pts


def detect_subject_bbox(im: Image.Image) -> Tuple[int, int, int, int]:
    """Détecte automatiquement la boîte englobante (x0, y0, x1, y1) de la céramique."""
    w, h = im.size
    scale = 480.0 / max(w, h)
    sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
    small = im.resize((sw, sh), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)

    blur = np.asarray(small.filter(ImageFilter.GaussianBlur(radius=sw // 8)), dtype=np.float32)
    lum = arr.mean(axis=2)
    blum = blur.mean(axis=2)

    chroma_diff = np.linalg.norm((arr - lum[:, :, None]) - (blur - blum[:, :, None]), axis=2)
    bright_up = lum - blum

    gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
    gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    grad = np.hypot(gx, gy)

    valid = np.zeros((sh, sw), dtype=bool)
    valid[int(sh * 0.13):int(sh * 0.87), int(sw * 0.10):int(sw * 0.90)] = True

    fg = valid & ((chroma_diff > 9.5) | (bright_up > 20.0) | (lum < 42.0) | (grad > 14.0))
    m_im = Image.fromarray((fg * 255).astype(np.uint8))
    m_im = m_im.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5))
    fg_clean = np.asarray(m_im) > 128

    comp = _largest_central_component(fg_clean)
    if comp is None or len(comp) < 30:
        return int(w * 0.25), int(h * 0.20), int(w * 0.75), int(h * 0.80)

    y0, x0 = comp.min(axis=0)
    y1, x1 = comp.max(axis=0)
    return int(x0 / scale), int(y0 / scale), int(x1 / scale), int(y1 / scale)


def compute_target_crop(
    obj_box: Tuple[int, int, int, int],
    img_size: Tuple[int, int],
    aspect_ratio: Tuple[int, int],
) -> Tuple[int, int, int, int]:
    """Calcule le rectangle de recadrage (x0, y0, x1, y1) centré avec marge 15-20% et ratio cible."""
    w, h = img_size
    ox0, oy0, ox1, oy1 = obj_box
    ow = max(1, ox1 - ox0)
    oh = max(1, oy1 - oy0)

    req_w = ow * (1.0 + 2.0 * MARGIN_RATIO)
    req_h = oh * (1.0 + 2.0 * MARGIN_RATIO)

    ar = aspect_ratio[0] / aspect_ratio[1]
    if req_w / req_h > ar:
        crop_w = req_w
        crop_h = crop_w / ar
    else:
        crop_h = req_h
        crop_w = crop_h * ar

    # Assure que le recadrage reste strictement dans l'image si l'objet lui-même y tient
    if crop_w > w and ow < w:
        crop_w = float(w)
        crop_h = crop_w / ar
    if crop_h > h and oh < h and crop_w <= w:
        # Pour les pièces très larges (assiettes), on autorise l'extension verticale plutôt que de couper les bords
        if crop_w <= ow * 1.12:
            pass
        else:
            max_cw = h * ar
            if max_cw >= ow * 1.24:
                crop_h = float(h)
                crop_w = max_cw

    crop_w_i = int(round(crop_w))
    crop_h_i = int(round(crop_h))

    cx = (ox0 + ox1) / 2.0
    cy = (oy0 + oy1) / 2.0

    x0 = int(round(cx - crop_w_i / 2.0))
    y0 = int(round(cy - crop_h_i / 2.0))
    x1 = x0 + crop_w_i
    y1 = y0 + crop_h_i

    if crop_w_i <= w:
        if x0 < 0:
            x1 -= x0
            x0 = 0
        if x1 > w:
            x0 -= (x1 - w)
            x1 = w
    if crop_h_i <= h:
        if y0 < 0:
            y1 -= y0
            y0 = 0
        if y1 > h:
            y0 -= (y1 - h)
            y1 = h

    return x0, y0, x1, y1


def crop_clean(
    im: Image.Image,
    crop_box: Tuple[int, int, int, int],
    obj_box: Tuple[int, int, int, int],
) -> Image.Image:
    """
    Découpe `crop_box` dans `im`. Pour les rares pièces très larges dépassant la hauteur
    en 1:1 (assiettes), étend uniquement les bandes papier kraft pures hors de l'objet.
    """
    w, h = im.size
    x0, y0, x1, y1 = crop_box
    _, oy0, _, oy1 = obj_box
    cw, ch = x1 - x0, y1 - y0

    if x0 >= 0 and y0 >= 0 and x1 <= w and y1 <= h:
        return im.crop((x0, y0, x1, y1))

    sx0 = max(0, x0)
    sx1 = min(w, x1)
    sy0 = max(0, y0)
    sy1 = min(h, y1)

    patch = im.crop((sx0, sy0, sx1, sy1))
    canvas = Image.new("RGB", (cw, ch))
    paste_x = sx0 - x0
    paste_y = sy0 - y0
    canvas.paste(patch, (paste_x, paste_y))

    arr = np.asarray(canvas, dtype=np.float32)

    # Nettoie doucement les coins extérieurs de pièce en haut des photos 16:9 (sans toucher l'objet)
    if y0 < 0 and h < w:
        corner_h = min(int(h * 0.23), max(0, oy0 - sy0 - 10))
        if corner_h > 0:
            left_limit = max(0, int(w * 0.11) - sx0)
            right_limit = min(patch.width, int(w * 0.78) - sx0)
            for ry in range(paste_y, paste_y + corner_h):
                if left_limit > 0 and left_limit + 60 < patch.width:
                    ref_l = np.median(arr[ry, paste_x + left_limit:paste_x + left_limit + 60], axis=0)
                    for rx in range(left_limit):
                        t = rx / float(left_limit)
                        # Fondu doux vers le kraft adjacent
                        arr[ry, paste_x + rx] = ref_l * (1.0 - t * 0.15) + arr[ry, paste_x + left_limit] * (t * 0.15)
                if right_limit < patch.width and right_limit - 60 >= 0:
                    ref_r = np.median(arr[ry, paste_x + right_limit - 60:paste_x + right_limit], axis=0)
                    span = patch.width - right_limit
                    for rx in range(span):
                        arr[ry, paste_x + right_limit + rx] = ref_r
            # Lissage vertical sur la bordure basse du nettoyage de coin
            fade_h = min(50, corner_h)
            orig_patch = np.asarray(patch, dtype=np.float32)
            for fy in range(fade_h):
                alpha = fy / float(fade_h)
                ry = paste_y + corner_h - fade_h + fy
                if left_limit > 0:
                    arr[ry, paste_x:paste_x + left_limit] = (
                        arr[ry, paste_x:paste_x + left_limit] * (1.0 - alpha)
                        + orig_patch[ry - paste_y, :left_limit] * alpha
                    )
                if right_limit < patch.width:
                    arr[ry, paste_x + right_limit:paste_x + patch.width] = (
                        arr[ry, paste_x + right_limit:paste_x + patch.width] * (1.0 - alpha)
                        + orig_patch[ry - paste_y, right_limit:] * alpha
                    )

    # Bande kraft supérieure propre (strictement au-dessus de la céramique)
    if paste_y > 0:
        clean_band_end = min(paste_y + max(80, min(280, (oy0 - sy0) - 30)), paste_y + patch.height)
        band = arr[paste_y:clean_band_end, paste_x:paste_x + patch.width]
        top_row = np.median(band, axis=0, keepdims=True)
        top_img = Image.fromarray(np.repeat(top_row, 8, axis=0).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=45)
        )
        top_profile = np.asarray(top_img, dtype=np.float32)[4:5]

        for dy in range(paste_y):
            arr[dy, paste_x:paste_x + patch.width] = top_profile[0]
        feather = min(220, max(1, (oy0 - sy0) - 30))
        for fy in range(feather):
            w_orig = fy / float(feather)
            y_idx = paste_y + fy
            arr[y_idx, paste_x:paste_x + patch.width] = (
                top_profile[0] * (1.0 - w_orig) + arr[y_idx, paste_x:paste_x + patch.width] * w_orig
            )

    # Bande kraft inférieure propre (strictement en dessous de la céramique)
    bottom_start = paste_y + patch.height
    if bottom_start < ch:
        bot_need = ch - bottom_start
        clean_band_start = max(paste_y, paste_y + (oy1 - sy0) + 40)
        if clean_band_start >= bottom_start - 20:
            clean_band_start = max(paste_y, bottom_start - 80)
        band = arr[clean_band_start:bottom_start, paste_x:paste_x + patch.width]
        bot_row = np.median(band, axis=0, keepdims=True)
        bot_img = Image.fromarray(np.repeat(bot_row, 8, axis=0).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=40)
        )
        bot_profile = np.asarray(bot_img, dtype=np.float32)[4:5]

        for dy in range(bot_need):
            arr[bottom_start + dy, paste_x:paste_x + patch.width] = bot_profile[0]
        feather = min(180, max(1, bottom_start - clean_band_start))
        for fy in range(feather):
            w_orig = fy / float(feather)
            y_idx = bottom_start - 1 - fy
            arr[y_idx, paste_x:paste_x + patch.width] = (
                bot_profile[0] * (1.0 - w_orig) + arr[y_idx, paste_x:paste_x + patch.width] * w_orig
            )

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def process_all() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for item in CATALOG_PLAN:
        src_path = SOURCE_DIR / item.source_name
        if not src_path.exists():
            raise FileNotFoundError(f"Fichier introuvable : {src_path}")

        dest_dir = OUTPUT_DIR / item.category
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / item.target_name

        with Image.open(src_path) as raw_im:
            im = ImageOps.exif_transpose(raw_im).convert("RGB")
            w, h = im.size

            if item.aspect_ratio is None:
                out_im = im.copy()
                if out_im.width > MAX_WIDTH:
                    new_h = int(round(out_im.height * (MAX_WIDTH / out_im.width)))
                    out_im = out_im.resize((MAX_WIDTH, new_h), Image.Resampling.LANCZOS)
                crop_info = f"copie complète ({w}x{h})"
            else:
                if item.source_name in VERIFIED_OBJECT_BOXES:
                    nx0, ny0, nx1, ny1 = VERIFIED_OBJECT_BOXES[item.source_name]
                    obj_box = (int(nx0 * w), int(ny0 * h), int(nx1 * w), int(ny1 * h))
                    mode = "vérifié"
                else:
                    obj_box = detect_subject_bbox(im)
                    mode = "auto"

                crop_box = compute_target_crop(obj_box, (w, h), item.aspect_ratio)
                out_im = crop_clean(im, crop_box, obj_box)

                target_w = min(MAX_WIDTH, out_im.width)
                target_h = int(round(target_w * item.aspect_ratio[1] / item.aspect_ratio[0]))
                if out_im.size != (target_w, target_h):
                    out_im = out_im.resize((target_w, target_h), Image.Resampling.LANCZOS)
                crop_info = f"{mode} obj={obj_box} crop={crop_box}"

            out_im.save(dest_path, format="JPEG", quality=JPEG_QUALITY, optimize=True, subsampling=0)
            print(f"[OK] {item.source_name} -> {dest_path.as_posix()} ({out_im.size[0]}x{out_im.size[1]}, {crop_info})")


if __name__ == "__main__":
    process_all()
