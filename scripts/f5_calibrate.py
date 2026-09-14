"""F5: prever o % de acerto numa foto real a partir da grade sintética.

Uso: python scripts/f5_calibrate.py   (depois do f4_grid.py)

Lê outputs/f4/cor.csv, grava outputs/f5/modelo.joblib (fora do git) e relatorios/f5.md.
O erro é medido deixando uma base inteira de fora por vez, para o modelo nunca ser avaliado
numa imagem que viu no treino.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from watermark_cv.calibrate import CAL_FEATURES
from watermark_cv.metrics import PRIMARY
from watermark_cv.report import num, read_csv

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "constante": None,
    "linear": lambda: LinearRegression(),
    "floresta": lambda: RandomForestRegressor(n_estimators=200, min_samples_leaf=5, random_state=0, n_jobs=-1),
}


def main() -> None:
    rows = [r for r in read_csv(ROOT / "outputs" / "f4" / "cor.csv") if r["metodo"] == "auto"]
    x = np.array([[r[k] for k in CAL_FEATURES] for r in rows])
    y = np.array([r[PRIMARY] for r in rows])
    groups = np.array([r["base"] for r in rows])

    oof = {k: np.zeros_like(y) for k in MODELS}
    for g in np.unique(groups):
        te = groups == g
        for k, make in MODELS.items():
            if make is None:
                oof[k][te] = y[~te].mean()
            else:
                oof[k][te] = np.clip(make().fit(x[~te], y[~te]).predict(x[te]), 0, 100)
    mae = {k: float(np.mean(np.abs(oof[k] - y))) for k in MODELS}
    best = min((k for k in MODELS if MODELS[k] is not None), key=mae.get)
    resid = np.abs(oof[best] - y)
    half = float(np.quantile(resid, 0.9))
    final = MODELS[best]().fit(x, y)

    out = ROOT / "outputs" / "f5"
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump({"modelo": final, "features": CAL_FEATURES, "meia_largura_90": half, "nome": best},
                out / "modelo.joblib")

    lines = [
        "# F5: % de acerto previsto",
        "",
        "Gerado por `python scripts/f5_calibrate.py` sobre as linhas do método `auto` da F4.",
        f"Features: {', '.join(f'`{k}`' for k in CAL_FEATURES)}. Alvo: `{PRIMARY}`.",
        "Validação: deixa uma base inteira de fora por vez e prevê nela.",
        "",
        "## Erro absoluto médio, em pontos percentuais",
        "",
        "| modelo | erro |",
        "|---|---:|",
        *[f"| {k} | {num(v)} |" for k, v in mae.items()],
        "",
        f"Escolhido: `{best}`. `constante` prevê a média do treino e é o baseline que o modelo tem que bater.",
        f"Intervalo de 90%: previsão ± {num(half)} pontos (quantil 90 do erro fora da dobra; cobre 90% da",
        "validação por construção, e foto real parecida com a grade é suposição).",
        "",
        "## Erro por base deixada de fora",
        "",
        "| base | erro |",
        "|---|---:|",
        *[f"| {g} | {num(float(resid[groups == g].mean()))} |" for g in np.unique(groups)],
        "",
    ]
    if best == "floresta":
        imp = final.feature_importances_
        lines += ["## Importância das features (floresta)", "", "| feature | importância |", "|---|---:|",
                  *[f"| {k} | {num(float(v), 2)} |" for k, v in sorted(zip(CAL_FEATURES, imp), key=lambda t: -t[1])],
                  ""]
    (ROOT / "relatorios").mkdir(exist_ok=True)
    (ROOT / "relatorios" / "f5.md").write_text("\n".join(lines), encoding="utf-8")
    print({k: round(v, 2) for k, v in mae.items()}, "escolhido:", best, "meia largura:", round(half, 2))


if __name__ == "__main__":
    main()
