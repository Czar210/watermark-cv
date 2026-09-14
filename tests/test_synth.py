import numpy as np

from watermark_cv.metrics import delta_e
from watermark_cv.synth import alpha_map_from, make_sample, smooth_background, to_uint8, unblend


def _base(seed=0):
    return smooth_background(240, 320, np.random.default_rng(seed))


def test_ida_e_volta_com_alfa_e_cor_conhecidos():
    for alpha in (0.2, 0.4, 0.6):
        for kind in ("texto", "logo"):
            s = make_sample(_base(), kind, alpha, seed=1)
            back = to_uint8(unblend(s.marked, alpha_map_from(s.mask, s.alpha), s.color))
            assert delta_e(back, s.original)[s.mask].mean() < 1.0, (alpha, kind)


def test_mascara_gravada_e_exatamente_a_aplicada():
    s = make_sample(_base(), "texto", 0.5, seed=3)
    changed = np.any(s.marked != s.original, axis=-1)
    assert s.mask.any()
    assert np.array_equal(changed, s.mask)


def test_mesma_semente_mesma_amostra():
    a = make_sample(_base(), "logo", 0.5, jpeg_quality=70, seed=11)
    b = make_sample(_base(), "logo", 0.5, jpeg_quality=70, seed=11)
    assert np.array_equal(a.marked, b.marked) and np.array_equal(a.mask, b.mask)
