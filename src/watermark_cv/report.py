"""CSV e tabelas Markdown, sem pandas."""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import numpy as np


def num(x: float, casas: int = 1) -> str:
    """Número em pt-BR: vírgula decimal."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "n/d"
    return f"{x:.{casas}f}".replace(".", ",")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys: list[str] = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except (TypeError, ValueError):
                pass
    return rows


def pivot(rows: list[dict], row_key: str, col_key: str, value: str, casas: int = 1,
          row_order=None, col_order=None) -> str:
    """Tabela Markdown com a média de `value` em cada (linha, coluna)."""
    cells = defaultdict(list)
    for r in rows:
        cells[(r[row_key], r[col_key])].append(float(r[value]))
    rows_ = row_order or sorted({k[0] for k in cells}, key=str)
    cols = col_order or sorted({k[1] for k in cells}, key=str)
    head = f"| {row_key} | " + " | ".join(_label(c) for c in cols) + " |"
    sep = "|---|" + "---:|" * len(cols)
    lines = [head, sep]
    for rk in rows_:
        vals = [num(float(np.mean(cells[(rk, c)])), casas) if cells.get((rk, c)) else "" for c in cols]
        lines.append(f"| {_label(rk)} | " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _label(x) -> str:
    return num(x, 1) if isinstance(x, float) else str(x)
