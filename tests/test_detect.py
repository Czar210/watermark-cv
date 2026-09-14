import numpy as np

from watermark_cv.detect import detect_multi, detect_rf, detect_tophat, train_rf
from watermark_cv.metrics import mask_scores
from watermark_cv.synth import make_sample, render_text, smooth_background


def _base(seed=0):
    return smooth_background(240, 320, np.random.default_rng(seed))


def test_tophat_acha_texto_claro_em_fundo_liso():
    s = make_sample(_base(), "texto", 0.6, seed=2)
    assert mask_scores(detect_tophat(s.marked), s.mask)["iou"] > 0.5


def test_varias_imagens_acham_marca_na_mesma_posicao():
    rng = np.random.default_rng(0)
    shape = render_text(240, 320, np.random.default_rng(5))
    imgs = [make_sample(smooth_background(240, 320, rng), alpha=0.5, shape=shape).marked for _ in range(8)]
    assert mask_scores(detect_multi(imgs), shape)["iou"] > 0.5


def test_floresta_aprende_no_sintetico():
    train = [make_sample(_base(i), kind, a, seed=i)
             for i, (kind, a) in enumerate([("texto", 0.3), ("texto", 0.6), ("logo", 0.4), ("logo", 0.8),
                                            ("texto", 1.0), ("logo", 0.2), ("texto", 0.5), ("logo", 0.6)])]
    model = train_rf(train, per_class=500)
    test = make_sample(_base(99), "texto", 0.5, seed=99)
    assert mask_scores(detect_rf(test.marked, model), test.mask)["iou"] > 0.5
