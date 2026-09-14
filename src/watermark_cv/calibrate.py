"""F5: features que dá para medir numa foto real, onde não existe gabarito.

Com elas, uma regressão treinada na grade sintética prevê o % de acerto. O número que sai
é previsto, nunca medido, e tem que ser rotulado assim.
"""
from __future__ import annotations

import cv2
import numpy as np

from .restore import AlphaEstimate, _grad_gray, ring

CAL_FEATURES = ("alfa_est", "razao", "textura_borda", "espessura", "blocagem")


def blockiness(img: np.ndarray) -> float:
    """Quanto a diferença entre vizinhos salta na fronteira dos blocos 8x8 do JPEG. Zero = sem blocagem."""
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float64)

    def one(d: np.ndarray) -> float:
        b = (np.arange(d.shape[1]) % 8) == 7
        return d[:, b].mean() / (d[:, ~b].mean() + 1e-6)

    return float((one(np.abs(np.diff(g, axis=1))) + one(np.abs(np.diff(g, axis=0)).T)) / 2 - 1)


def image_features(marked: np.ndarray, mask: np.ndarray, est: AlphaEstimate) -> dict[str, float]:
    if not mask.any():
        return {k: 0.0 for k in CAL_FEATURES}
    r = ring(mask, 2, 8)
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    return {
        "alfa_est": est.alpha,
        "razao": est.ratio,
        "textura_borda": float(_grad_gray(marked)[r].mean()) if r.any() else 0.0,
        "espessura": float(2 * dist[mask].mean()),
        "blocagem": blockiness(marked),
    }
