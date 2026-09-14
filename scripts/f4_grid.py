"""F2, F3 e F4: a grade sintética inteira.

Uso: python scripts/f4_grid.py [--seed 0] [--rapido]

Grava outputs/f4/cor.csv, outputs/f4/deteccao.csv e outputs/f4/curva_alfa.png (fora do git)
e relatorios/f4.md (no git: só números, nenhuma imagem).
"""
from __future__ import annotations

import argparse
import hashlib
import time
from pathlib import Path

import numpy as np

from watermark_cv import detect, restore
from watermark_cv.calibrate import image_features
from watermark_cv.metrics import PRIMARY, color_score, mask_scores
from watermark_cv.report import num, pivot, write_csv
from watermark_cv.synth import WHITE, make_sample, smooth_bases, textured_bases

ROOT = Path(__file__).resolve().parents[1]
ALPHAS = (0.2, 0.4, 0.6, 0.8, 1.0)
KINDS = ("texto", "logo")
JPEGS = (None, 90, 70)
FOLDS = {"A": ("astronaut", "coffee"), "B": ("chelsea", "rocket")}
METHODS = ("nada", "media_borda", "inversao_oraculo", "inversao", "telea", "ns", "exemplares", "auto",
           "ponta_a_ponta")


def jpeg_label(q) -> str:
    return "sem_perda" if q is None else str(q)


def sample_seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def train_fold_models(seed: int) -> dict:
    """Cada foto com textura só é avaliada pela floresta que nunca viu aquela foto."""
    models = {}
    for fold, other in (("A", "B"), ("B", "A")):
        names = FOLDS[other]
        model = detect.train_rf(detect.synthetic_training_set(names, sample_seed(seed, "treino", fold) % 10**6),
                                seed=seed)
        val = detect.synthetic_training_set(names, sample_seed(seed, "val", fold) % 10**6, n_smooth=2, n_crops=2)
        models[fold] = (model, detect.pick_threshold(model, val))
    return models


def run(seed: int, quick: bool) -> tuple[list[dict], list[dict], dict]:
    models = train_fold_models(seed)
    bases = [("liso", n, b) for n, b in smooth_bases(4, sample_seed(seed, "liso") % 10**6)]
    bases += [("textura", n, b) for n, b in textured_bases()]
    jpegs = JPEGS
    if quick:
        bases, jpegs = bases[::3], (None,)
    color_rows, det_rows = [], []
    for bi, (bg, name, base) in enumerate(bases):
        fold = "A" if name in FOLDS["A"] or (bg == "liso" and bi % 2 == 0) else "B"
        model, thr = models[fold]
        for kind in KINDS:
            for alpha in ALPHAS:
                for q in jpegs:
                    s = make_sample(base, kind, alpha, WHITE, q, seed=sample_seed(seed, name, kind, alpha, q))
                    key = {"fundo": bg, "base": name, "tipo": kind, "alfa": alpha, "jpeg": jpeg_label(q)}
                    est = restore.estimate_alpha(s.marked, s.mask)
                    feats = image_features(s.marked, s.mask, est)
                    auto, _, chosen = restore.restore_auto(s.marked, s.mask, est=est)
                    rf_mask = detect.detect_rf(s.marked, model, thr)
                    outs = {
                        "nada": restore.noop(s.marked, s.mask),
                        "media_borda": restore.mean_border_fill(s.marked, s.mask),
                        "inversao_oraculo": restore.restore_unblend_known(s.marked, s.mask, s.alpha, s.color),
                        "inversao": restore.restore_unblend(s.marked, s.mask, est),
                        "telea": restore.inpaint_cv(s.marked, s.mask, "telea"),
                        "ns": restore.inpaint_cv(s.marked, s.mask, "ns"),
                        "exemplares": restore.inpaint_exemplar(s.marked, s.mask),
                        "auto": auto,
                        "ponta_a_ponta": restore.restore_auto(s.marked, rf_mask)[0],
                    }
                    for dname, dmask in (("tophat", detect.detect_tophat(s.marked)), ("floresta", rf_mask)):
                        det_rows.append({**key, "detector": dname, **mask_scores(dmask, s.mask)})
                    for mname in METHODS:
                        color_rows.append({**key, "metodo": mname, **color_score(outs[mname], s.original, s.mask),
                                           **feats, "escolha_auto": chosen})
        print(f"base {bi + 1}/{len(bases)} ({name}) pronta", flush=True)
    return color_rows, det_rows, {f: t for f, (_, t) in models.items()}


def plot(color_rows: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for m in ("nada", "media_borda", "inversao_oraculo", "inversao", "telea", "exemplares", "auto"):
        ys = [np.mean([r[PRIMARY] for r in color_rows if r["metodo"] == m and r["alfa"] == a]) for a in ALPHAS]
        ax.plot(ALPHAS, ys, marker="o", label=m)
    ax.set_xlabel("alfa da marca")
    ax.set_ylabel("% de pixels com ΔE2000 < 2")
    ax.set_ylim(0, 100)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=120)


def report(color_rows, det_rows, thresholds, seed, secs) -> str:
    alphas = [float(a) for a in ALPHAS]
    n = len(color_rows) // len(METHODS)
    translucent = [r for r in color_rows if r["alfa"] < 1.0]
    auto = [r for r in color_rows if r["metodo"] == "auto"]
    chose = [{**r, "inversao_pct": 100.0 if r["escolha_auto"] == "inversao" else 0.0} for r in auto]
    alpha_err = [{**r, "erro_alfa": abs(r["alfa_est"] - r["alfa"])} for r in auto if r["alfa"] < 1.0]
    lines = [
        "# F4: o palpite da cor, com % de sucesso",
        "",
        f"Gerado por `python scripts/f4_grid.py --seed {seed}`: {n} amostras sintéticas em {num(secs / 60)} min.",
        "Acerto é o % dos pixels da máscara verdadeira com ΔE2000 < 2. Cada célula é a média sobre fundos,",
        "tipos de marca e níveis de JPEG, salvo quando o título diz outra coisa. Nenhuma foto real entra aqui:",
        "as bases são fundos lisos gerados pelo código e as quatro imagens de exemplo do scikit-image.",
        "",
        "`inversao_oraculo` usa o alfa e a cor verdadeiros; é o teto da inversão, não um método.",
        "`ponta_a_ponta` usa a máscara da floresta em vez da verdadeira.",
        "",
        "## Acerto por método e alfa",
        "",
        pivot(color_rows, "metodo", "alfa", PRIMARY, row_order=METHODS, col_order=alphas),
        "",
        "## ΔE2000 mediano por método e alfa",
        "",
        pivot(color_rows, "metodo", "alfa", "de_mediano", row_order=METHODS, col_order=alphas),
        "",
        "## Acerto por método e fundo",
        "",
        pivot(color_rows, "metodo", "fundo", PRIMARY, row_order=METHODS),
        "",
        "## Efeito do JPEG, só marcas translúcidas (alfa < 1)",
        "",
        pivot(translucent, "metodo", "jpeg", PRIMARY, row_order=METHODS, col_order=["sem_perda", "90", "70"]),
        "",
        "## Erro do alfa estimado (média de |estimado − verdadeiro|, alfa < 1)",
        "",
        pivot(alpha_err, "fundo", "alfa", "erro_alfa", casas=2, col_order=alphas[:-1]),
        "",
        "## Escolha automática: % das vezes que foi inversão",
        "",
        pivot(chose, "fundo", "alfa", "inversao_pct", col_order=alphas),
        "",
        "## Detecção: IoU por detector e alfa",
        "",
        pivot(det_rows, "detector", "alfa", "iou", casas=2, col_order=alphas),
        "",
        "## Detecção: IoU, precisão e revocação por detector e fundo",
        "",
        pivot(det_rows, "detector", "fundo", "iou", casas=2),
        "",
        pivot(det_rows, "detector", "fundo", "precisao", casas=2),
        "",
        pivot(det_rows, "detector", "fundo", "revocacao", casas=2),
        "",
        f"Limiar da floresta escolhido na validação: dobra A = {num(thresholds['A'])}, dobra B = {num(thresholds['B'])}.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rapido", action="store_true", help="grade reduzida, só para conferir que roda")
    args = ap.parse_args()
    t0 = time.time()
    color_rows, det_rows, thresholds = run(args.seed, args.rapido)
    out = ROOT / "outputs" / "f4"
    write_csv(out / "cor.csv", color_rows)
    write_csv(out / "deteccao.csv", det_rows)
    plot(color_rows, out / "curva_alfa.png")
    if not args.rapido:
        (ROOT / "relatorios").mkdir(exist_ok=True)
        (ROOT / "relatorios" / "f4.md").write_text(report(color_rows, det_rows, thresholds, args.seed,
                                                         time.time() - t0), encoding="utf-8")
    print(f"pronto em {time.time() - t0:.0f} s; {len(color_rows)} linhas de cor, {len(det_rows)} de detecção")


if __name__ == "__main__":
    main()
