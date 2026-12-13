"""Tests for the Unit 1 helpers and the claims the unit text relies on."""

from __future__ import annotations

import math

import numpy as np
import pytest

from cep import datasets as D
from cep import u1


@pytest.fixture(scope="module")
def rows():
    return u1.carregar()


def test_loader_matches_generator(rows):
    header, gen = D.DATASETS[0].table()
    assert [(r["peca"], r["turno"], r["diametro_mm"]) for r in rows] == [tuple(g) for g in gen]


def test_resumir_matches_numpy(rows):
    for x in u1.por_turno(rows).values():
        r = u1.resumir(x)
        assert r.n == len(x)
        assert r.media == pytest.approx(x.mean())
        assert r.mediana == pytest.approx(np.median(x))
        assert r.amplitude == pytest.approx(np.ptp(x))
        assert r.desvio == pytest.approx(x.std(ddof=1))
        assert r.largura_6s == pytest.approx(r.superior_3s - r.inferior_3s)


def test_passo_a_passo_matches_resumir():
    x = [24.995, 24.996, 25.005, 24.999, 25.005]
    p = u1.passo_a_passo(x)
    assert p.desvio == pytest.approx(u1.resumir(x).desvio)
    assert math.fsum(p.desvios) == pytest.approx(0, abs=1e-12)
    assert p.variancia == pytest.approx(p.soma_quadrados / (len(x) - 1))


def test_normal_helpers():
    assert u1.phi(0) == pytest.approx(0.5)
    assert u1.dentro_de_k_sigmas(1) == pytest.approx(0.6827, abs=1e-4)
    assert u1.dentro_de_k_sigmas(2) == pytest.approx(0.9545, abs=1e-4)
    assert u1.dentro_de_k_sigmas(3) == pytest.approx(0.9973, abs=1e-4)
    assert u1.fracao_acima(1.0, 0.0, 1.0) + u1.fracao_abaixo(1.0, 0.0, 1.0) == pytest.approx(1)


# The unit text is written around these facts; if the data change, the text must change too.


def test_story_one_oversized_shaft_is_what_shift_b_predicts(rows):
    # The text argues from the expected count, not from "z < 3".
    fora = u1.fora_da_especificacao(rows)
    assert len(fora) == 1 and fora[0]["turno"] == "B"
    b = u1.resumir(u1.por_turno(rows)["B"])
    assert b.superior_3s > D.USL_MM, "shift B natural variation must cross the USL"
    esperados = D.U1_PER_SHIFT * u1.fracao_acima(D.USL_MM, b.media, b.desvio)
    assert 0.5 <= esperados <= 1.5, "finding one oversized shaft in 60 must be the expected outcome"


def test_story_shaft_115_sits_near_the_3s_boundary(rows):
    # The text says it is about 3 s from the mean, with or without itself in the estimate.
    e = u1.fora_da_especificacao(rows)[0]
    b_rows = [r["diametro_mm"] for r in rows if r["turno"] == "B"]
    com = u1.resumir(b_rows)
    sem = u1.resumir([v for r, v in zip([r for r in rows if r["turno"] == "B"], b_rows) if r["peca"] != e["peca"]])
    z_com = u1.z(e["diametro_mm"], com.media, com.desvio)
    z_sem = u1.z(e["diametro_mm"], sem.media, sem.desvio)
    assert 2.5 < z_com < 3 < z_sem < 3.5


def test_story_shift_a_natural_variation_fits_the_specification(rows):
    a = u1.resumir(u1.por_turno(rows)["A"])
    assert D.LSL_MM < a.inferior_3s and a.superior_3s < D.USL_MM


def test_story_worked_example_and_question_2(rows):
    a = u1.por_turno(rows)["A"]
    q2 = sorted(a[5:10])
    # question 2: the wrong options must really be wrong
    assert a[5:10][2] != np.median(q2)
    assert (q2[1] + q2[2]) / 2 != np.median(q2)
    assert round(np.std(a[5:10], ddof=0), 4) != round(np.std(a[5:10], ddof=1), 4)
