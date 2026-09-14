"""Roda o pipeline nas fotos de data/raw/. Tudo que sai fica em outputs/real/, fora do git.

Foto real não tem gabarito: aqui não existe acerto medido. O único % é o previsto pela F5,
e ele sai rotulado como previsto. Nenhuma saída deste script pode sair da máquina.

Uso: python scripts/run_real.py   (depois do f5_calibrate.py)
"""
from __future__ import annotations

from pathlib import Path

import cv2
import joblib
import numpy as np

from watermark_cv import detect, restore
from watermark_cv.calibrate import image_features
from watermark_cv.report import num

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs" / "real"
PUDIM = "80d971288f7b417878908e514d427a58.jpg"
PUDIM_ROI = (550, 612, 375, 545)  # y0, y1, x0, x1 em volta da marca "ROLE", achado por inspeção visual
PUDIM_LEGENDA = (205, 275, 55, 405)  # caixa da legenda "um pudão", idem
CONTROLES = ("857c6e6b53193729e477c5905a2421f2.jpg", "flubs-the-fool.webp")


def load(p: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(p), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


def save(p: Path, img: np.ndarray) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(p), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))


def overlay(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    out = img.copy()
    out[mask] = (0.5 * out[mask] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
    return out


def box_mask(shape, box) -> np.ndarray:
    y0, y1, x0, x1 = box
    m = np.zeros(shape[:2], bool)
    m[y0:y1, x0:x1] = True
    return m


class Predictor:
    def __init__(self) -> None:
        path = ROOT / "outputs" / "f5" / "modelo.joblib"
        self.cal = joblib.load(path) if path.exists() else None

    def __call__(self, marked, mask, est) -> str:
        if self.cal is None or not mask.any():
            return "n/d"
        f = image_features(marked, mask, est)
        x = np.array([[f[k] for k in self.cal["features"]]])
        p = float(np.clip(self.cal["modelo"].predict(x)[0], 0, 100))
        h = self.cal["meia_largura_90"]
        return f"{num(p)}% (de {num(max(0, p - h))} a {num(min(100, p + h))})"


def cards(pred: Predictor) -> list[str]:
    paths = sorted(RAW.glob("Player-*.jpg"))
    imgs = [load(p) for p in paths]
    naive = detect.detect_multi(imgs)
    masks, blocks = detect.detect_bottom_mark(imgs)
    rows = np.zeros(imgs[0].shape[0], bool)
    for t, b in blocks:
        rows[t:b + 1] = True
    frac = 100 * naive[rows].sum() / max(1, naive.sum())
    save(OUT / "cards" / "mediana_sem_alinhar.png", overlay(imgs[0], naive))
    lines = [
        "## Cards do FC Tools Hub (várias imagens)",
        "",
        f"Mediana dos gradientes sem alinhar: {int(naive.sum())} px marcados, {num(frac)}% deles dentro de alguma",
        "faixa de rodapé. O resto é layout igual entre os cards.",
        "",
        "| card | linhas do rodapé | px na máscara | alfa est. | razão | escolha | acerto PREVISTO |",
        "|---|---|---:|---:|---:|---|---:|",
    ]
    for p, img, m, (t, b) in zip(paths, imgs, masks, blocks):
        mm = restore.grow(m, 2)
        out, est, chosen = restore.restore_auto(img, mm)
        save(OUT / "cards" / f"{p.stem}_mascara.png", overlay(img, mm))
        save(OUT / "cards" / f"{p.stem}_limpo.png", out)
        lines.append(f"| {p.stem} | {t} a {b} | {int(mm.sum())} | {num(est.alpha, 2)} | {num(est.ratio, 2)} | "
                     f"{chosen} | {pred(img, mm, est)} |")
    return lines + [""]


def pudim_e_controles(pred: Predictor) -> list[str]:
    model = detect.train_rf(detect.synthetic_training_set(seed=7), seed=0)
    thr = detect.pick_threshold(model, detect.synthetic_training_set(seed=8, n_smooth=2, n_crops=2))
    img = load(RAW / PUDIM)
    roi, leg = box_mask(img.shape, PUDIM_ROI), box_mask(img.shape, PUDIM_LEGENDA)
    lines = [
        "## Pudim (imagem única, marca translúcida)",
        "",
        f"Floresta treinada só em sintético; limiar {num(thr)} escolhido na validação.",
        "",
        "| detector na imagem inteira | % da imagem marcada | % do marcado na legenda | % do marcado na caixa da marca |",
        "|---|---:|---:|---:|",
    ]
    full = {"tophat": detect.detect_tophat(img), "floresta": detect.detect_rf(img, model, thr)}
    for name, m in full.items():
        save(OUT / "pudim" / f"inteira_{name}.png", overlay(img, m))
        n = max(1, int(m.sum()))
        lines.append(f"| {name} | {num(100 * m.mean())} | {num(100 * m[leg].sum() / n)} | {num(100 * m[roi].sum() / n)} |")

    y0, y1, x0, x1 = PUDIM_ROI
    sub = img[y0:y1, x0:x1]
    lines += ["", "Só dentro da caixa da marca:", "",
              "| detector | px marcados | alfa est. | razão | escolha | acerto PREVISTO |", "|---|---:|---:|---:|---|---:|"]
    for name, m_sub in (("tophat", detect.detect_tophat(sub)), ("floresta", detect.detect_rf(sub, model, thr))):
        m = np.zeros(img.shape[:2], bool)
        m[y0:y1, x0:x1] = m_sub
        out, est, chosen = restore.restore_auto(img, m)
        save(OUT / "pudim" / f"caixa_{name}_mascara.png", overlay(img, m))
        save(OUT / "pudim" / f"caixa_{name}_limpo.png", out)
        lines.append(f"| {name} | {int(m.sum())} | {num(est.alpha, 2)} | {num(est.ratio, 2)} | {chosen} | "
                     f"{pred(img, m, est)} |")

    lines += ["", "## Controles negativos (nenhuma marca vista)", "",
              "| imagem | tophat: % marcado | floresta: % marcado |", "|---|---:|---:|"]
    for fname in CONTROLES:
        c = load(RAW / fname)
        th, rf = detect.detect_tophat(c), detect.detect_rf(c, model, thr)
        save(OUT / "controles" / f"{Path(fname).stem}_tophat.png", overlay(c, th))
        save(OUT / "controles" / f"{Path(fname).stem}_floresta.png", overlay(c, rf))
        lines.append(f"| {fname} | {num(100 * th.mean())} | {num(100 * rf.mean())} |")
    return lines + [""]


def main() -> None:
    pred = Predictor()
    lines = ["# Fotos reais (local, nunca versionar)", "",
             "Sem gabarito: nenhum acerto medido aqui. Todo % é PREVISTO pela F5, com intervalo de 90%.", ""]
    lines += cards(pred)
    lines += pudim_e_controles(pred)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resumo.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
