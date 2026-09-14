import numpy as np

from watermark_cv.metrics import color_score, mask_scores


def test_imagem_identica_da_cem_por_cento():
    img = np.random.default_rng(0).integers(0, 256, (40, 60, 3), dtype=np.uint8)
    mask = np.zeros((40, 60), bool)
    mask[10:30, 10:50] = True
    sc = color_score(img, img, mask)
    assert sc["acerto_de1"] == 100 and sc["acerto_de2"] == 100 and sc["de_mediano"] == 0


def test_deslocamento_de_cor_conhecido_cai_na_faixa_certa():
    true = np.full((32, 32, 3), 128, np.uint8)
    mask = np.ones((32, 32), bool)
    quase = color_score(np.full_like(true, 129), true, mask)  # ΔE2000 bem abaixo de 1
    longe = color_score(np.full_like(true, 160), true, mask)  # ΔE2000 perto de 11
    assert quase["acerto_de1"] == 100
    assert longe["acerto_de5"] == 0 and 5 < longe["de_mediano"] < 20


def test_iou_precisao_revocacao():
    a = np.zeros((20, 20), bool)
    b = np.zeros((20, 20), bool)
    a[0:10, 0:10] = True
    b[5:15, 0:10] = True
    sc = mask_scores(a, b)
    assert np.isclose(sc["iou"], 50 / 150)
    assert np.isclose(sc["precisao"], 0.5) and np.isclose(sc["revocacao"], 0.5)
