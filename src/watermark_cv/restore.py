"""Limpeza: o que tinha embaixo da marca.

Marca translúcida: inverter a mistura alfa, que devolve a cor sem inventar nada.
Marca opaca: inpainting, que estima a cor pelo entorno.
Os dois baselines (nada fazer e média da borda) ficam aqui também, porque todo método
precisa bater os dois.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .synth import BLACK, WHITE, alpha_map_from, to_uint8, unblend

ALPHAS = np.round(np.arange(0.05, 0.951, 0.05), 2)
LUMA = np.array([0.299, 0.587, 0.114])


def _disk(r: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def ring(mask: np.ndarray, inner: int = 2, outer: int = 6) -> np.ndarray:
    """Anel de pixels em volta da máscara, entre `inner` e `outer` pixels de distância."""
    m = mask.astype(np.uint8)
    return (cv2.dilate(m, _disk(outer)) > 0) & ~(cv2.dilate(m, _disk(inner)) > 0)


def contour_band(mask: np.ndarray) -> np.ndarray:
    """Faixa fina dos dois lados da borda da máscara."""
    m = mask.astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    return (cv2.dilate(m, k) > 0) & ~(cv2.erode(m, k) > 0)


def grow(mask: np.ndarray, px: int) -> np.ndarray:
    return mask if px <= 0 else cv2.dilate(mask.astype(np.uint8), _disk(px)) > 0


def _box(mask: np.ndarray, pad: int, shape) -> tuple[slice, slice]:
    ys, xs = np.nonzero(mask)
    y0, y1 = max(0, ys.min() - pad), min(shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(shape[1], xs.max() + pad + 1)
    return slice(y0, y1), slice(x0, x1)


def _grad_gray(img: np.ndarray) -> np.ndarray:
    g = (img.astype(np.float32) @ LUMA.astype(np.float32))
    return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))


# baselines ---------------------------------------------------------------

def noop(marked: np.ndarray, mask: np.ndarray) -> np.ndarray:
    return marked.copy()


def mean_border_fill(marked: np.ndarray, mask: np.ndarray) -> np.ndarray:
    out = marked.copy()
    r = ring(mask, 1, 3)
    if r.any():
        out[mask] = np.rint(marked[r].mean(axis=0)).astype(np.uint8)
    return out


# inversão alfa -----------------------------------------------------------

@dataclass
class AlphaEstimate:
    alpha: float
    color: tuple[int, int, int]
    ratio: float  # energia de borda depois de inverter / energia antes; perto de 1 = inversão não explicou a marca


def color_candidates(marked: np.ndarray, mask: np.ndarray) -> list[tuple[int, int, int]]:
    """W é assumida uniforme. Candidatas: branco, preto e a mediana dos 10% mais claros da máscara."""
    px = marked[mask].astype(np.float64)
    lum = px @ LUMA
    top = px[lum >= np.quantile(lum, 0.9)]
    brightest = tuple(int(v) for v in np.median(top, axis=0))
    return [WHITE, BLACK, brightest]


def estimate_alpha(marked: np.ndarray, mask: np.ndarray) -> AlphaEstimate:
    """Busca em grade de (W, alfa): marca bem removida não deixa contorno.

    Para cada candidata, inverte a mistura e mede o gradiente médio na faixa da borda da
    máscara. Fica a combinação que mais apaga a borda. A grade grossa anda de 0,05 em 0,05 e
    depois refina de 0,01 em 0,01 em volta do melhor ponto: com 0,05 só, um alfa verdadeiro
    entre dois pontos da grade já derrubava o acerto (a F6 mostrou isso).
    """
    if not mask.any():
        return AlphaEstimate(0.0, WHITE, 1.0)
    ys, xs = _box(grow(mask, 3), 4, mask.shape)
    j, m = marked[ys, xs], mask[ys, xs]
    band = contour_band(m)
    e0 = float(_grad_gray(j)[band].mean()) + 1e-9
    best = AlphaEstimate(0.0, WHITE, 1.0)

    def consider(color, a) -> None:
        nonlocal best
        e = float(_grad_gray(unblend(j, alpha_map_from(m, a), color))[band].mean())
        if e / e0 < best.ratio:
            best = AlphaEstimate(float(a), color, e / e0)

    for color in color_candidates(j, m):
        for a in ALPHAS:
            consider(color, a)
    if best.alpha > 0:
        coarse = best
        for a in np.round(np.arange(max(0.01, coarse.alpha - 0.04), min(0.99, coarse.alpha + 0.041), 0.01), 2):
            consider(coarse.color, a)
    return best


def restore_unblend(marked: np.ndarray, mask: np.ndarray, est: AlphaEstimate | None = None) -> np.ndarray:
    est = est or estimate_alpha(marked, mask)
    return to_uint8(unblend(marked, alpha_map_from(mask, est.alpha), est.color))


def restore_unblend_known(marked: np.ndarray, mask: np.ndarray, alpha: float, color) -> np.ndarray:
    """Oráculo: inversão com o alfa e a cor verdadeiros. É o teto da inversão, não um método."""
    return to_uint8(unblend(marked, alpha_map_from(mask, alpha), color))


# inpainting --------------------------------------------------------------

def inpaint_cv(marked: np.ndarray, mask: np.ndarray, method: str = "telea", radius: int = 3,
               grow_px: int = 1) -> np.ndarray:
    """Telea 2004 (marcha rápida) ou Navier-Stokes (Bertalmio et al. 2001), via OpenCV.

    A máscara cresce `grow_px` pixels porque a borda da marca, com JPEG, vaza para fora dela.
    """
    m = grow(mask, grow_px).astype(np.uint8) * 255
    flag = cv2.INPAINT_TELEA if method == "telea" else cv2.INPAINT_NS
    bgr = cv2.cvtColor(marked, cv2.COLOR_RGB2BGR)
    return cv2.cvtColor(cv2.inpaint(bgr, m, radius, flag), cv2.COLOR_BGR2RGB)


def inpaint_exemplar(marked: np.ndarray, mask: np.ndarray, patch: int = 9, search: int = 40,
                     grow_px: int = 1) -> np.ndarray:
    """Criminisi, Pérez e Toyama 2004, versão simples.

    Preenche de fora para dentro, sempre pelo pixel da borda com maior prioridade
    (confiança vezes termo de dados), copiando o patch conhecido mais parecido da vizinhança.
    Simplificação: o termo de dados usa gradientes de um preenchimento Telea prévio, calculado
    uma vez só.
    """
    m = grow(mask, grow_px)
    if not m.any():
        return marked.copy()
    half = patch // 2
    ys, xs = _box(m, search + patch, m.shape)
    out = marked.copy()
    crop, mc = marked[ys, xs], m[ys, xs]

    img = cv2.copyMakeBorder(crop, half, half, half, half, cv2.BORDER_REFLECT).astype(np.float32)
    unknown = np.pad(mc, half)
    pre = cv2.copyMakeBorder(inpaint_cv(crop, mc, grow_px=0), half, half, half, half,
                             cv2.BORDER_REFLECT).astype(np.float32)
    gray = pre @ LUMA.astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    conf = (~unknown).astype(np.float32)
    H, W = unknown.shape
    k3 = np.ones((3, 3), np.uint8)

    while unknown.any():
        front = unknown & (cv2.dilate((~unknown).astype(np.uint8), k3) > 0)
        fy, fx = np.nonzero(front)
        c = cv2.boxFilter(conf, -1, (patch, patch), normalize=True, borderType=cv2.BORDER_CONSTANT)
        um = unknown.astype(np.float32)
        nx = cv2.Sobel(um, cv2.CV_32F, 1, 0, ksize=3)[fy, fx]
        ny = cv2.Sobel(um, cv2.CV_32F, 0, 1, ksize=3)[fy, fx]
        nn = np.hypot(nx, ny) + 1e-6
        data = np.abs(-gy[fy, fx] * nx / nn + gx[fy, fx] * ny / nn) / 255.0
        i = int(np.argmax(c[fy, fx] * (data + 1e-3)))
        y, x = int(fy[i]), int(fx[i])
        y0, y1, x0, x1 = y - half, y + half + 1, x - half, x + half + 1
        hole = unknown[y0:y1, x0:x1]
        templ = img[y0:y1, x0:x1]
        tmask = np.repeat((~hole).astype(np.float32)[..., None], 3, axis=2)

        s, src = search, None
        while src is None:
            sy0, sy1 = max(0, y0 - s), min(H, y1 + s)
            sx0, sx1 = max(0, x0 - s), min(W, x1 + s)
            res = cv2.matchTemplate(img[sy0:sy1, sx0:sx1], templ, cv2.TM_SQDIFF, mask=tmask)
            integ = cv2.integral(unknown[sy0:sy1, sx0:sx1].astype(np.uint8))
            cnt = integ[patch:, patch:] - integ[:-patch, patch:] - integ[patch:, :-patch] + integ[:-patch, :-patch]
            res = np.where(cnt > 0, np.inf, res)
            if np.isfinite(res).any():
                by, bx = np.unravel_index(int(np.argmin(res)), res.shape)
                src = img[sy0 + by:sy0 + by + patch, sx0 + bx:sx0 + bx + patch]
            elif sy0 == 0 and sx0 == 0 and sy1 == H and sx1 == W:
                src = pre[y0:y1, x0:x1]  # nenhum patch inteiro conhecido: cai no Telea
            else:
                s *= 2

        img[y0:y1, x0:x1][hole] = src[hole]
        conf[y0:y1, x0:x1][hole] = c[y, x]
        unknown[y0:y1, x0:x1][hole] = False

    out[ys, xs] = to_uint8(img[half:-half, half:-half])
    return out


# escolha automática ------------------------------------------------------

def restore_auto(marked: np.ndarray, mask: np.ndarray, alpha_max: float = 0.8, ratio_max: float = 0.8,
                 est: AlphaEstimate | None = None) -> tuple[np.ndarray, AlphaEstimate, str]:
    """Inverte quando a marca parece translúcida; senão, inpainting Telea.

    Parece opaca quando o alfa estimado passa de `alpha_max`, ou quando nenhuma inversão
    consegue apagar a borda (razão de energia acima de `ratio_max`).
    """
    est = est or estimate_alpha(marked, mask)
    if not mask.any():
        return marked.copy(), est, "nada"
    if est.alpha >= alpha_max or est.ratio > ratio_max:
        return inpaint_cv(marked, mask, "telea"), est, "telea"
    return restore_unblend(marked, mask, est), est, "inversao"


# várias imagens com a mesma marca ----------------------------------------

def estimate_alpha_multi(images: list[np.ndarray], mask: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int]]:
    """Alfa a partir de várias imagens com a mesma marca no mesmo lugar.

    Entre imagens diferentes, o desvio padrão de um pixel sob a marca encolhe pelo fator
    (1 - alfa). Comparando com o desvio no anel em volta sai o alfa; a média dá W.
    Supõe que as imagens de baixo variam do mesmo jeito dentro e fora da máscara, e que o
    alfa é uniforme: o desvio de cada pixel medido em 5 a 20 imagens é ruidoso demais para
    valer sozinho (a F6 deu 19% a 32% de acerto assim), então vale a mediana sobre a máscara.
    """
    alpha = np.zeros(mask.shape)
    if not mask.any():
        return alpha, WHITE
    st = np.stack([im.astype(np.float64) for im in images])
    mean, std = st.mean(0), st.std(0).mean(-1)
    r = ring(mask, 2, 8)
    sigma, mu = std[r].mean(), mean[r].mean(0)
    a = float(np.median(np.clip(1 - std[mask] / sigma, 0, 0.98)))
    alpha[mask] = a
    if a < 0.05:
        return alpha, WHITE
    w = np.median((mean[mask] - (1 - a) * mu) / a, axis=0)
    return alpha, tuple(int(v) for v in np.clip(np.rint(w), 0, 255))
