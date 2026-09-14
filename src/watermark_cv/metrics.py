"""A régua: quanto da cor original voltou, medido em CIEDE2000 dentro da máscara verdadeira."""
from __future__ import annotations

import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab
from skimage.metrics import structural_similarity

THRESHOLDS = (1, 2, 5)
PRIMARY = "acerto_de2"  # o "% de acerto" do projeto: fração de pixels com ΔE2000 < 2


def _u8(x: np.ndarray) -> np.ndarray:
    return x if x.dtype == np.uint8 else np.clip(np.rint(x), 0, 255).astype(np.uint8)


def delta_e(pred: np.ndarray, true: np.ndarray) -> np.ndarray:
    """ΔE2000 por pixel, HxW."""
    return deltaE_ciede2000(rgb2lab(_u8(true)), rgb2lab(_u8(pred)))


def color_score(pred: np.ndarray, true: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    pred, true = _u8(pred), _u8(true)
    de = delta_e(pred, true)[mask]
    diff = pred.astype(np.float64)[mask] - true.astype(np.float64)[mask]
    mse = float(np.mean(diff ** 2))
    psnr = 100.0 if mse == 0 else min(100.0, 10 * np.log10(255.0 ** 2 / mse))
    _, smap = structural_similarity(true, pred, channel_axis=2, data_range=255, full=True)
    out = {f"acerto_de{t}": float(np.mean(de < t) * 100) for t in THRESHOLDS}
    out.update(de_mediano=float(np.median(de)), psnr=float(psnr), ssim=float(smap[mask].mean()))
    return out


def mask_scores(pred: np.ndarray, true: np.ndarray) -> dict[str, float]:
    """IoU, precisão e revocação de uma máscara detectada contra a verdadeira."""
    inter = float(np.logical_and(pred, true).sum())
    union = float(np.logical_or(pred, true).sum())
    npred, ntrue = float(pred.sum()), float(true.sum())
    return {
        "iou": inter / union if union else 1.0,
        "precisao": inter / npred if npred else float(ntrue == 0),
        "revocacao": inter / ntrue if ntrue else 1.0,
    }
