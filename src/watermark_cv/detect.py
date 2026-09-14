"""Detecção: onde está a marca.

Três caminhos, do mais simples ao mais esperto:
  detect_tophat       heurística morfológica numa imagem só (F2b)
  detect_rf           floresta aleatória sobre features clássicas por pixel (F2c)
  detect_multi        mediana dos gradientes de várias imagens com a mesma marca (F2a)
  detect_bottom_mark  F2a nos cards: alinha pelo último bloco de conteúdo antes da mediana
"""
from __future__ import annotations

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier

from .metrics import mask_scores
from .synth import TEXTURED, WHITE, make_sample, random_crops, smooth_bases

FEATURES = (
    "r", "g", "b", "cinza", "saturacao",
    "tophat_p", "tophat_g", "blackhat_p", "blackhat_g",
    "gradiente", "desvio_local", "cinza_menos_mediana", "sat_menos_mediana", "laplaciano",
)


def _gray(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)


def _ellipse(k: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def _odd(x: float) -> int:
    k = max(3, int(round(x)))
    return k if k % 2 else k + 1


def _grad(gray: np.ndarray) -> np.ndarray:
    g = gray.astype(np.float32)
    return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))


def fill_holes(mask: np.ndarray) -> np.ndarray:
    m = np.pad(mask.astype(np.uint8), 1)
    ff = m.copy()
    cv2.floodFill(ff, np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8), (0, 0), 1)
    return ((m > 0) | (ff == 0))[1:-1, 1:-1]


def clean_mask(mask: np.ndarray, close: int = 3, min_area: int = 20) -> np.ndarray:
    """Fecha buracos pequenos e joga fora componentes menores que `min_area` pixels."""
    m = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, _ellipse(close))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
    return keep[lab]


def _min_area(shape) -> int:
    return max(20, (shape[0] * shape[1]) // 5000)


# F2b: heurística ----------------------------------------------------------

def detect_tophat(img: np.ndarray, polarity: str = "claro", scale: float | None = None) -> np.ndarray:
    """Top hat destaca estrutura clara mais fina que o elemento estruturante; black hat, a escura.

    O elemento precisa ser mais largo que o traço da marca: com 13 px contra um traço de
    19 px, a resposta dentro da marca foi quase zero. Por isso a escala acompanha a imagem.
    O limiar sai do método de Otsu. Em fundo com textura isso acende a textura também,
    e essa é a lição da heurística.
    """
    g = _gray(img)
    k = _odd(scale or min(g.shape) / 8)
    op = cv2.MORPH_TOPHAT if polarity == "claro" else cv2.MORPH_BLACKHAT
    score = cv2.morphologyEx(g, op, _ellipse(k))
    t, _ = cv2.threshold(score, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return clean_mask(score > t, close=3, min_area=_min_area(g.shape))


# F2c: floresta aleatória ---------------------------------------------------

def pixel_features(img: np.ndarray) -> np.ndarray:
    """HxWxF, uma linha de features por pixel. Escalas relativas ao tamanho da imagem."""
    g = _gray(img)
    s = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)[..., 1]
    ks, kg = _odd(min(g.shape) / 15), _odd(min(g.shape) / 6)
    gf = g.astype(np.float32)
    mean = cv2.blur(gf, (7, 7))
    std = np.sqrt(np.maximum(cv2.blur(gf * gf, (7, 7)) - mean * mean, 0))
    feats = [
        img[..., 0], img[..., 1], img[..., 2], g, s,
        cv2.morphologyEx(g, cv2.MORPH_TOPHAT, _ellipse(ks)),
        cv2.morphologyEx(g, cv2.MORPH_TOPHAT, _ellipse(kg)),
        cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, _ellipse(ks)),
        cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, _ellipse(kg)),
        _grad(g), std,
        gf - cv2.medianBlur(g, kg).astype(np.float32),
        s.astype(np.float32) - cv2.medianBlur(s, kg).astype(np.float32),
        np.abs(cv2.Laplacian(gf, cv2.CV_32F)),
    ]
    return np.stack([f.astype(np.float32) for f in feats], axis=-1)


def synthetic_training_set(names: tuple[str, ...] = TEXTURED, seed: int = 0, n_smooth: int = 6,
                           n_crops: int = 6, per_base: int = 3) -> list:
    """Amostras de treino: fundos lisos novos e recortes só das fotos em `names`."""
    rng = np.random.default_rng(seed)
    bases = [b for _, b in smooth_bases(n_smooth, seed)] + random_crops(n_crops, seed + 1, names=names)
    out = []
    for i, base in enumerate(bases):
        for j in range(per_base):
            kind = ("texto", "logo")[int(rng.integers(2))]
            q = (None, 90, 70)[int(rng.integers(3))]
            out.append(make_sample(base, kind, float(rng.uniform(0.15, 1.0)), WHITE, q,
                                   seed=seed * 1000 + i * 10 + j))
    return out


def train_rf(samples, per_class: int = 1500, seed: int = 0) -> RandomForestClassifier:
    """Treina só em marca sintética, com classes balanceadas por amostragem."""
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for s in samples:
        f = pixel_features(s.marked).reshape(-1, len(FEATURES))
        flat = s.mask.ravel()
        pos, neg = np.flatnonzero(flat), np.flatnonzero(~flat)
        pos = rng.choice(pos, min(per_class, pos.size), replace=False)
        neg = rng.choice(neg, min(per_class, neg.size), replace=False)
        xs += [f[pos], f[neg]]
        ys += [np.ones(pos.size), np.zeros(neg.size)]
    model = RandomForestClassifier(n_estimators=60, max_depth=14, min_samples_leaf=5, n_jobs=-1, random_state=seed)
    model.fit(np.concatenate(xs), np.concatenate(ys))
    return model


def rf_probability(img: np.ndarray, model: RandomForestClassifier) -> np.ndarray:
    f = pixel_features(img)
    return model.predict_proba(f.reshape(-1, f.shape[-1]))[:, 1].reshape(img.shape[:2])


def detect_rf(img: np.ndarray, model: RandomForestClassifier, threshold: float = 0.5) -> np.ndarray:
    p = rf_probability(img, model)
    return clean_mask(p > threshold, close=3, min_area=_min_area(p.shape))


def pick_threshold(model: RandomForestClassifier, samples, options=(0.5, 0.6, 0.7, 0.8, 0.9)) -> float:
    """O treino é balanceado, mas a marca ocupa poucos pixels: o limiar sai da validação, pelo IoU."""
    probs = [(rf_probability(s.marked, model), s.mask) for s in samples]
    ious = [np.mean([mask_scores(clean_mask(p > t, 3, _min_area(p.shape)), m)["iou"] for p, m in probs])
            for t in options]
    return float(options[int(np.argmax(ious))])


# F2a: várias imagens --------------------------------------------------------

def median_gradient(images: list[np.ndarray]) -> np.ndarray:
    """Mediana, entre as imagens, da magnitude do gradiente. O que é igual em todas sobrevive."""
    return np.median(np.stack([_grad(_gray(im)) for im in images]), axis=0)


def detect_multi(images: list[np.ndarray]) -> np.ndarray:
    """Dekel et al. 2017, versão mínima: mediana dos gradientes, Otsu, e preenchimento do contorno."""
    mg = median_gradient(images)
    u8 = cv2.normalize(mg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    t, _ = cv2.threshold(u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    edges = cv2.morphologyEx((u8 > t).astype(np.uint8), cv2.MORPH_CLOSE, _ellipse(3))
    return clean_mask(fill_holes(edges > 0), close=3, min_area=_min_area(mg.shape))


def content_blocks(img: np.ndarray, thr: float = 1.0, margin: int = 12, min_height: int = 10) -> list[tuple[int, int]]:
    """Faixas de linhas com conteúdo (gradiente médio acima de `thr`), ignorando linhas soltas e a moldura."""
    prof = _grad(_gray(img))[:, margin:-margin].mean(axis=1)
    prof[:margin] = 0
    prof[-margin:] = 0
    idx = np.flatnonzero(prof > thr)
    if idx.size == 0:
        return []
    groups = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    return [(int(g[0]), int(g[-1])) for g in groups if g[-1] - g[0] + 1 >= min_height]


def detect_bottom_mark(images: list[np.ndarray], pad: int = 6) -> tuple[list[np.ndarray], list[tuple[int, int]]]:
    """Cards de tamanho igual com a marca no rodapé, em alturas diferentes.

    A mediana direta falha porque a marca muda de linha entre os cards. Alinhando cada card
    pelo seu último bloco de conteúdo, a faixa do rodapé fica no mesmo lugar e a mediana
    dos gradientes isola o que é igual nas faixas.
    """
    blocks = [content_blocks(im)[-1] for im in images]
    height = max(b - t for t, b in blocks) + 1 + 2 * pad
    tops = [max(0, t - pad) for t, _ in blocks]
    bands = [im[t:t + height] for im, t in zip(images, tops)]
    band_mask = detect_multi(bands)
    masks = []
    for im, t in zip(images, tops):
        m = np.zeros(im.shape[:2], bool)
        m[t:t + height] = band_mask[: im.shape[0] - t]
        masks.append(m)
    return masks, blocks
