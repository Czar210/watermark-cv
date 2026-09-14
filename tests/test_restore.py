import numpy as np

from watermark_cv.metrics import color_score
from watermark_cv.restore import (estimate_alpha, estimate_alpha_multi, inpaint_cv, inpaint_exemplar,
                                  mean_border_fill, restore_auto, restore_unblend)
from watermark_cv.synth import make_sample, render_text, smooth_background


def _base(seed=0):
    return smooth_background(240, 320, np.random.default_rng(seed))


def _score(img, s):
    return color_score(img, s.original, s.mask)


def test_alfa_estimado_perto_do_verdadeiro_e_inversao_bate_nada_fazer():
    s = make_sample(_base(), "texto", 0.4, seed=4)
    est = estimate_alpha(s.marked, s.mask)
    assert abs(est.alpha - 0.4) <= 0.1
    assert _score(restore_unblend(s.marked, s.mask, est), s)["acerto_de2"] > _score(s.marked, s)["acerto_de2"]


def test_marca_opaca_vai_para_inpainting():
    s = make_sample(_base(), "logo", 1.0, seed=6)
    _, _, chosen = restore_auto(s.marked, s.mask)
    assert chosen == "telea"


def test_marca_translucida_vai_para_inversao():
    s = make_sample(_base(), "texto", 0.3, seed=12)
    _, _, chosen = restore_auto(s.marked, s.mask)
    assert chosen == "inversao"


def test_telea_em_fundo_liso_recupera_quase_tudo():
    s = make_sample(_base(), "texto", 1.0, seed=7)
    assert _score(inpaint_cv(s.marked, s.mask, "telea"), s)["acerto_de5"] > 90


def test_exemplares_preenche_tudo_e_bate_nada_fazer():
    s = make_sample(_base(), "logo", 1.0, seed=8)
    rest = inpaint_exemplar(s.marked, s.mask)
    assert _score(rest, s)["acerto_de5"] > _score(s.marked, s)["acerto_de5"]
    assert not np.all(rest[s.mask] == 255, axis=-1).any()


def test_media_da_borda_bate_nada_fazer_na_marca_opaca():
    s = make_sample(_base(), "logo", 1.0, seed=9)
    assert _score(mean_border_fill(s.marked, s.mask), s)["acerto_de5"] > _score(s.marked, s)["acerto_de5"]


def test_alfa_por_varias_imagens():
    rng = np.random.default_rng(1)
    shape = render_text(240, 320, np.random.default_rng(5))
    imgs = [make_sample(smooth_background(240, 320, rng), alpha=0.5, shape=shape).marked for _ in range(20)]
    alpha, color = estimate_alpha_multi(imgs, shape)
    assert abs(np.median(alpha[shape]) - 0.5) < 0.1
    assert min(color) > 200
