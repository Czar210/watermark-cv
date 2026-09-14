"""F6: a marca que resiste.

A mesma marca em várias imagens, fixa ou com uma perturbação geométrica pequena por imagem
(deslocamento, escala e alfa), como Dekel et al. 2017 propõem. Mede quanto o ataque por
várias imagens perde quando a marca deixa de ser idêntica.

Uso: python scripts/f6_robust.py [--seed 0]
Grava relatorios/f6.md.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from watermark_cv.detect import detect_multi
from watermark_cv.metrics import PRIMARY, color_score, mask_scores
from watermark_cv.report import num
from watermark_cv.restore import estimate_alpha_multi, restore_auto
from watermark_cv.synth import make_sample, random_crops, render_text, to_uint8, unblend

ROOT = Path(__file__).resolve().parents[1]
N_LIST = (5, 10, 20)
REPS = 3
H, W = 240, 320


def perturb(shape: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    ang = 0.0
    scale = rng.uniform(0.9, 1.1)
    m = cv2.getRotationMatrix2D((W / 2, H / 2), ang, scale)
    m[:, 2] += rng.uniform(-20, 20, 2)
    return cv2.warpAffine(shape.astype(np.uint8), m, (W, H), flags=cv2.INTER_NEAREST) > 0


def trial(cond: str, n: int, rep: int, seed: int) -> dict:
    rng = np.random.default_rng(seed * 10_000 + rep * 100 + n)
    base_shape = render_text(H, W, np.random.default_rng(seed * 100 + rep), "SAMPLE", rel_width=0.55)
    crops = random_crops(n, seed * 10_000 + rep * 100 + n)
    if cond == "fixa":
        shapes, alphas = [base_shape] * n, [0.5] * n
    else:
        shapes = [perturb(base_shape, rng) for _ in range(n)]
        alphas = list(rng.uniform(0.4, 0.6, n))
    samples = [make_sample(c, alpha=a, shape=sh) for c, sh, a in zip(crops, shapes, alphas)]
    marked = [s.marked for s in samples]
    det = detect_multi(marked)
    amap, color = estimate_alpha_multi(marked, det)
    multi = [color_score(to_uint8(unblend(s.marked, amap, color)), s.original, s.mask)[PRIMARY] for s in samples]
    via_det = [color_score(restore_auto(s.marked, det)[0], s.original, s.mask)[PRIMARY] for s in samples]
    alone = [color_score(restore_auto(s.marked, s.mask)[0], s.original, s.mask)[PRIMARY] for s in samples]
    noop = [color_score(s.marked, s.original, s.mask)[PRIMARY] for s in samples]
    return {
        "iou": float(np.mean([mask_scores(det, s.mask)["iou"] for s in samples])),
        "multi": float(np.mean(multi)), "mascara_multi": float(np.mean(via_det)),
        "sozinha": float(np.mean(alone)), "nada": float(np.mean(noop)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    lines = [
        "# F6: a marca que resiste",
        "",
        f"Gerado por `python scripts/f6_robust.py --seed {args.seed}`. Texto branco, alfa 0,5, sobre recortes das",
        f"imagens de exemplo do scikit-image; média de {REPS} repetições.",
        "Perturbada = deslocamento de até 20 px, escala de 0,9 a 1,1 e alfa de 0,4 a 0,6, sorteados por imagem.",
        "",
        "`multi` = detecção e alfa pelas várias imagens juntas, sem gabarito nenhum.",
        "`máscara multi` = máscara achada pelas várias imagens, alfa estimado em cada imagem pela borda.",
        "`sozinha` = cada imagem restaurada pela escolha automática com a máscara verdadeira (referência).",
        "",
        "| marca | N imagens | IoU da detecção | acerto multi | acerto máscara multi | acerto sozinha | acerto nada |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for cond in ("fixa", "perturbada"):
        for n in N_LIST:
            res = [trial(cond, n, rep, args.seed) for rep in range(REPS)]
            avg = {k: float(np.mean([r[k] for r in res])) for k in res[0]}
            lines.append(f"| {cond} | {n} | {num(avg['iou'], 2)} | {num(avg['multi'])} | {num(avg['mascara_multi'])} | "
                         f"{num(avg['sozinha'])} | {num(avg['nada'])} |")
            print(cond, n, {k: round(v, 2) for k, v in avg.items()}, flush=True)
    (ROOT / "relatorios").mkdir(exist_ok=True)
    (ROOT / "relatorios" / "f6.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
