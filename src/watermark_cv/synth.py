"""Gabarito sintético: aplica uma marca d'água conhecida sobre uma imagem limpa.

Toda porcentagem de acerto do projeto nasce daqui. A marca segue a mistura alfa
J = a*W + (1 - a)*I, e a imagem limpa I fica guardada como gabarito.
Imagens são sempre RGB uint8 no formato HxWx3.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
WORDS = ("SAMPLE", "PROOF", "DEMO", "COPY", "MARCA", "FOTO")
TEXTURED = ("astronaut", "coffee", "chelsea", "rocket")


@dataclass
class Sample:
    original: np.ndarray  # o gabarito
    marked: np.ndarray  # o que se vê
    mask: np.ndarray  # bool HxW, pixels onde a marca encosta
    alpha: float
    color: tuple[int, int, int]
    meta: dict = field(default_factory=dict)


def to_uint8(x: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def alpha_map_from(mask: np.ndarray, alpha: float) -> np.ndarray:
    return mask.astype(np.float64) * float(alpha)


def blend(original: np.ndarray, alpha_map: np.ndarray, color) -> np.ndarray:
    """J = a*W + (1 - a)*I, pixel a pixel. Devolve float64."""
    a = np.asarray(alpha_map, dtype=np.float64)[..., None]
    w = np.asarray(color, dtype=np.float64)
    return a * w + (1.0 - a) * original.astype(np.float64)


def unblend(marked: np.ndarray, alpha_map: np.ndarray, color, max_alpha: float = 0.99) -> np.ndarray:
    """I = (J - a*W) / (1 - a). Devolve float64 recortado em [0, 255].

    Onde a >= max_alpha a divisão por (1 - a) explode, e o pixel fica como está.
    """
    a = np.asarray(alpha_map, dtype=np.float64)
    j = marked.astype(np.float64)
    w = np.asarray(color, dtype=np.float64)
    ok = (a > 0) & (a < max_alpha)
    out = j.copy()
    aa = a[ok][:, None]
    out[ok] = (j[ok] - aa * w) / (1.0 - aa)
    return np.clip(out, 0, 255)


def render_text(h: int, w: int, rng: np.random.Generator, text: str | None = None,
                rel_width: float = 0.6) -> np.ndarray:
    """Texto com fonte Hershey do OpenCV, sem antialias, em posição sorteada."""
    text = text or str(rng.choice(WORDS))
    font = cv2.FONT_HERSHEY_DUPLEX
    (tw, th), _ = cv2.getTextSize(text, font, 1.0, 2)
    scale = min(rel_width * w / tw, 0.5 * h / th)
    thickness = max(1, int(round(scale * 2)))
    (tw, th), base = cv2.getTextSize(text, font, scale, thickness)
    x = int(rng.integers(0, max(1, w - tw)))
    y = int(rng.integers(th + 1, max(th + 2, h - base - 1)))
    canvas = np.zeros((h, w), np.uint8)
    cv2.putText(canvas, text, (x, y), font, scale, 255, thickness, cv2.LINE_8)
    return canvas > 0


def render_logo(h: int, w: int, rng: np.random.Generator, rel_size: float = 0.35) -> np.ndarray:
    """Logo genérico: anel com um triângulo cheio dentro."""
    r = int(rel_size * min(h, w) / 2)
    cx = int(rng.integers(r + 1, w - r - 1))
    cy = int(rng.integers(r + 1, h - r - 1))
    t = max(2, r // 6)
    canvas = np.zeros((h, w), np.uint8)
    cv2.circle(canvas, (cx, cy), r - t // 2, 255, t, cv2.LINE_8)
    pts = np.array([[cx, cy - r // 2], [cx - r // 2, cy + r // 3], [cx + r // 2, cy + r // 3]], np.int32)
    cv2.fillPoly(canvas, [pts], 255, cv2.LINE_8)
    return canvas > 0


def jpeg(img: np.ndarray, quality: int) -> np.ndarray:
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    if not ok:
        raise RuntimeError("falha ao codificar JPEG")
    return cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


def make_sample(base: np.ndarray, kind: str = "texto", alpha: float = 0.5, color=WHITE,
                jpeg_quality: int | None = None, seed: int = 0, shape: np.ndarray | None = None) -> Sample:
    """Aplica a marca sobre `base` e guarda tudo que é preciso para medir depois."""
    rng = np.random.default_rng(seed)
    h, w = base.shape[:2]
    if shape is None:
        shape = render_text(h, w, rng) if kind == "texto" else render_logo(h, w, rng)
    marked = to_uint8(blend(base, alpha_map_from(shape, alpha), color))
    if jpeg_quality is not None:
        marked = jpeg(marked, jpeg_quality)
    meta = {"kind": kind, "jpeg": jpeg_quality, "seed": seed}
    return Sample(base.copy(), marked, shape.copy(), float(alpha), tuple(int(c) for c in color), meta)


def smooth_background(h: int, w: int, rng: np.random.Generator) -> np.ndarray:
    """Fundo liso gerado aqui mesmo: degradê entre duas cores com uma ondulação suave."""
    c0, c1 = rng.uniform(20, 235, 3), rng.uniform(20, 235, 3)
    theta = rng.uniform(0, np.pi)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    t = np.cos(theta) * xx / w + np.sin(theta) * yy / h
    t = (t - t.min()) / (t.max() - t.min() + 1e-9)
    img = (1 - t)[..., None] * c0 + t[..., None] * c1
    img += 12 * np.sin(2 * np.pi * rng.uniform(1, 3) * xx / w + rng.uniform(0, 2 * np.pi))[..., None]
    return to_uint8(img)


def smooth_bases(n: int, seed: int, h: int = 240, w: int = 320) -> list[tuple[str, np.ndarray]]:
    rng = np.random.default_rng(seed)
    return [(f"liso{i}", smooth_background(h, w, rng)) for i in range(n)]


def _resize_max(img: np.ndarray, max_side: int) -> np.ndarray:
    s = max_side / max(img.shape[:2])
    if s >= 1:
        return img
    size = (round(img.shape[1] * s), round(img.shape[0] * s))
    return cv2.resize(img, size, interpolation=cv2.INTER_AREA)


def textured_bases(max_side: int = 320) -> list[tuple[str, np.ndarray]]:
    """Imagens de exemplo do scikit-image, carregadas em tempo de execução e nunca copiadas pro repo."""
    from skimage import data

    return [(name, _resize_max(getattr(data, name)(), max_side)) for name in TEXTURED]


def random_crops(n: int, seed: int, h: int = 240, w: int = 320,
                 names: tuple[str, ...] = TEXTURED) -> list[np.ndarray]:
    """Recortes aleatórios das imagens com textura, todos do mesmo tamanho."""
    from skimage import data

    rng = np.random.default_rng(seed)
    pool = [getattr(data, name)() for name in names]
    out = []
    for _ in range(n):
        img = pool[int(rng.integers(len(pool)))]
        y = int(rng.integers(0, img.shape[0] - h + 1))
        x = int(rng.integers(0, img.shape[1] - w + 1))
        out.append(np.ascontiguousarray(img[y:y + h, x:x + w, :3]))
    return out
