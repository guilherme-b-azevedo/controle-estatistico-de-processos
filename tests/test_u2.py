"""Tests for the Unit 2 helpers and the facts the unit text is written around."""

from __future__ import annotations

import math
import statistics

import numpy as np
import pytest

from cep import datasets as D
from cep import u1, u2

BASE = D.U2_SHIFT_FROM - 1  # Phase I: the subgroups before the shift


@pytest.fixture(scope="module")
def sub():
    return u2.carregar_subgrupos()


@pytest.fixture(scope="module")
def ind():
    return u2.carregar_individuais()


# --- Loaders ----------------------------------------------------------------------------


def test_subgroup_loader_matches_generator(sub):
    _, gen = next(d for d in D.DATASETS if d.arquivo == "u2_subgrupos.csv").table()
    assert len(sub) == D.U2_SUBGROUPS
    for k, s in enumerate(sub, start=1):
        linhas = [r for r in gen if r[0] == k]
        assert s.numero == k and s.data_hora == linhas[0][1]
        assert s.valores == tuple(r[3] for r in linhas) and len(s.valores) == D.U2_SUBGROUP_SIZE


def test_individuals_loader_matches_generator(ind):
    _, gen = next(d for d in D.DATASETS if d.arquivo == "u2_individuais.csv").table()
    assert [(r["lote"], r["data"], r["diametro_mm"]) for r in ind] == [tuple(g) for g in gen]


# --- Constants --------------------------------------------------------------------------


def _d2_d3(n: int, passos: int = 4000) -> tuple[float, float]:
    """Mean (d2) and standard deviation (d3) of the range of n standard normal values."""
    x = np.linspace(-9, 9, passos + 1)
    h = x[1] - x[0]
    phi = np.array([u2.phi(v) for v in x])
    dens = np.exp(-x * x / 2) / math.sqrt(2 * math.pi)

    def trap(f):
        return float(np.sum(f) - 0.5 * (f[0] + f[-1])) * h

    # P(W > w) = 1 - n * integral dens(x) [Phi(x + w) - Phi(x)]^(n - 1) dx
    w = np.linspace(0, 14, 1401)
    dw = w[1] - w[0]
    surv = np.array([
        1 - n * trap(dens * (np.interp(x + wi, x, phi, right=1.0) - phi) ** (n - 1)) for wi in w
    ])
    e1 = float(np.sum(surv) - 0.5 * (surv[0] + surv[-1])) * dw  # E[W]
    e2 = float(np.sum(2 * w * surv) - 0.5 * (2 * w[-1] * surv[-1])) * dw  # E[W^2]
    return e1, math.sqrt(e2 - e1 * e1)


def test_constants_for_n5_follow_from_d2_and_d3():
    d2, d3 = _d2_d3(5)
    assert d2 == pytest.approx(2.3259, abs=2e-4)
    assert d3 == pytest.approx(0.8641, abs=2e-4)
    assert u2.D2 == round(d2, 3)
    assert u2.A2 == round(3 / (d2 * math.sqrt(5)), 3)
    assert u2.D3 == 0.0 and 1 - 3 * d3 / d2 < 0, "D3 is 0 because 1 - 3 d3/d2 is negative"
    # unrounded D4 is 2.1145: the tables print 2.114 (Montgomery style) or 2.115 (NIST)
    d4 = 1 + 3 * d3 / d2
    assert 2.1140 < d4 < 2.1150
    assert u2.D4 in (round(d4 - 5e-4, 3), round(d4 + 5e-4, 3))


def test_constants_for_moving_range_of_two():
    d2, d3 = _d2_d3(2)
    assert d2 == pytest.approx(2 / math.sqrt(math.pi), abs=2e-4)  # 1.12838
    assert u2.D2_MR == round(d2, 3)
    # unrounded 1 + 3 d3/d2 = 3.2665, on the edge between 3.266 and 3.267: the tables print 3.267
    assert abs(u2.D4_MR - (1 + 3 * d3 / d2)) < 6e-4
    assert u2.E2 == round(3 / d2, 2)  # 2.66 (3 / 1.128 = 2.6596)
    assert u2.D3_MR == 0.0


def test_a2_equals_three_over_d2_root_n_with_the_tabulated_values():
    assert u2.A2 == pytest.approx(3 / (u2.D2 * math.sqrt(u2.N_SUBGRUPO)), abs=5e-4)


# --- Statistics -------------------------------------------------------------------------


def test_subgroup_mean_and_range(sub):
    s = sub[0]
    assert s.media == pytest.approx(sum(s.valores) / 5)
    assert s.amplitude == pytest.approx(max(s.valores) - min(s.valores))


def test_limits_xbar_r_match_hand_computation(sub):
    f = u2.limites_xbar_r(sub[:BASE])
    xb = [s.media for s in sub[:BASE]]
    rr = [s.amplitude for s in sub[:BASE]]
    assert f.k == BASE
    assert f.soma_medias == pytest.approx(sum(xb)) and f.soma_amplitudes == pytest.approx(sum(rr))
    assert f.centro == pytest.approx(sum(xb) / BASE)
    assert f.rbar == pytest.approx(sum(rr) / BASE)
    assert f.lsc == pytest.approx(f.centro + 0.577 * f.rbar)
    assert f.lic == pytest.approx(f.centro - 0.577 * f.rbar)
    assert f.lsc_r == pytest.approx(2.114 * f.rbar) and f.lic_r == 0
    assert f.sigma == pytest.approx(f.rbar / 2.326)
    assert f.sigma_media == pytest.approx(f.sigma / math.sqrt(5), rel=1e-3)  # A2 d2 = 3 / sqrt 5 up to rounding


# Independent hand-computed values (standard library only, written before cep.u2).
def test_phase1_limits_equal_the_independent_numbers(sub):
    f = u2.limites_xbar_r(sub[:BASE])
    assert f.soma_medias == pytest.approx(450.0432, abs=1e-9)
    assert f.soma_amplitudes == pytest.approx(0.469, abs=1e-9)
    assert (f.centro, f.rbar) == pytest.approx((25.002400, 0.026056), abs=1e-6)
    assert (f.lsc, f.lic) == pytest.approx((25.017434, 24.987366), abs=1e-6)
    assert (f.lsc_r, f.lic_r) == pytest.approx((0.055081, 0.0), abs=1e-6)
    assert (f.sigma, f.sigma_media) == pytest.approx((0.011202, 0.005011), abs=1e-6)


def test_all_subgroups_limits_equal_the_independent_numbers(sub):
    t = u2.limites_xbar_r(sub)
    assert (t.centro, t.rbar) == pytest.approx((25.006272, 0.024640), abs=1e-6)
    assert (t.lsc, t.lic) == pytest.approx((25.020489, 24.992055), abs=1e-6)


def test_imr_limits_equal_the_independent_numbers(ind):
    x = [r["diametro_mm"] for r in ind]
    mr = u2.amplitudes_moveis(x)
    assert len(mr) == len(x) - 1
    assert [round(m, 3) for m in mr[:5]] == [0.001, 0.006, 0.003, 0.007, 0.009]
    i = u2.limites_imr(x)
    assert (i.soma, i.media) == pytest.approx((750.048, 25.0016), abs=1e-9)
    assert (i.soma_mr, i.mrbar) == pytest.approx((0.340, 0.011724), abs=1e-6)
    assert (i.lsc, i.lic) == pytest.approx((25.032786, 24.970414), abs=1e-6)
    assert (i.lsc_mr, i.lic_mr) == pytest.approx((0.038303, 0.0), abs=1e-6)
    assert i.sigma == pytest.approx(0.010394, abs=1e-6)
    assert statistics.stdev(x) == pytest.approx(0.014144, abs=1e-6)


def test_limit_constant_in_the_text_is_three_over_d2(ind):
    x = [r["diametro_mm"] for r in ind]
    i = u2.limites_imr(x)
    assert i.lsc - i.media == pytest.approx(3 * i.sigma, rel=2e-3)


def test_wrong_subgroup_size_is_rejected(sub):
    from dataclasses import replace

    with pytest.raises(ValueError):
        u2.limites_xbar_r([replace(sub[0], valores=sub[0].valores[:4])])


# --- Signals: the facts the text relies on -----------------------------------------------


def test_story_xbar_chart_phase1_and_phase2(sub):
    f = u2.limites_xbar_r(sub[:BASE])
    xb = [s.media for s in sub]
    rr = [s.amplitude for s in sub]
    assert u2.fora(xb[:BASE], f.lic, f.lsc) == []
    assert u2.fora(xb, f.lic, f.lsc) == [19, 24, 25]
    assert u2.fora(rr, f.lic_r, f.lsc_r) == []
    assert all(f.lic < xb[i] < f.lsc for i in (BASE + 1, BASE + 2, BASE + 3)), "subgroups 20-22 are inside"
    assert u2.regras(xb, f.centro, f.sigma_media) == {1: [19, 24, 25], 2: [24, 25], 3: [22, 23, 24, 25], 4: []}


def test_story_limits_from_all_subgroups_hide_the_shift(sub):
    t = u2.limites_xbar_r(sub)
    xb = [s.media for s in sub]
    assert u2.fora(xb, t.lic, t.lsc) == [24, 25]
    assert u2.fora([s.amplitude for s in sub], t.lic_r, t.lsc_r) == []
    r = u2.regras(xb, t.centro, t.sigma_media)
    baixo = sorted(i for k in (2, 3) for i in r[k] if xb[i - 1] < t.centro)
    assert baixo == [8, 10, 14, 17, 18], "false signals on the low side, before the shift"


def test_story_no_shaft_is_out_of_specification(sub):
    assert all(D.LSL_MM <= v <= D.USL_MM for s in sub for v in s.valores)
    f = u2.limites_xbar_r(sub[:BASE])
    assert (D.USL_MM - f.centro) / f.sigma_media == pytest.approx(9.50, abs=0.005)
    assert 2 * (f.lsc - f.centro) < (D.USL_MM - D.LSL_MM) / 3


def test_story_subgroup_estimate_of_sigma_versus_pooled_s(sub):
    base = [v for s in sub[:BASE] for v in s.valores]
    todos = [v for s in sub for v in s.valores]
    f = u2.limites_xbar_r(sub[:BASE])
    assert u1.resumir(base).desvio == pytest.approx(0.011244, abs=1e-6)
    assert u1.resumir(todos).desvio == pytest.approx(0.012535, abs=1e-6)
    assert abs(u1.resumir(base).desvio - f.sigma) < 0.0005


def test_story_imr_chart(ind):
    x = [r["diametro_mm"] for r in ind]
    i = u2.limites_imr(x)
    mr = u2.amplitudes_moveis(x)
    assert u2.fora(x, i.lic, i.lsc) == [D.U2_SPECIAL_LOT]
    # moving range number j ends at lot j + 1
    assert [j + 2 for j in u2.fora(mr, i.lic_mr, i.lsc_mr) for j in [j - 1]] == [17, 18]
    assert u2.regras(x, i.media, i.sigma) == {1: [17], 2: [], 3: [28], 4: []}
    assert x[D.U2_SPECIAL_LOT - 1] > D.USL_MM
    parcela = (mr[15] + mr[16]) / sum(mr)
    assert parcela == pytest.approx(0.4059, abs=5e-5)


# --- Run rules on synthetic series ----------------------------------------------------------


def _z(valores):
    return u2.regras(valores, 0.0, 1.0)


def test_rule_1_is_strict_and_two_sided():
    assert _z([0, 3.0, -3.0])[1] == []
    assert _z([0, 3.01, -3.01])[1] == [2, 3]


def test_rule_2_two_of_three_beyond_2_sigma_same_side():
    assert _z([2.5, 0, 2.5])[2] == [3]
    assert _z([0, 2.5, 2.5])[2] == [3]
    assert _z([2.5, 2.5])[2] == []
    assert _z([2.5, -2.5, 0])[2] == []
    assert _z([2.5, 0, 0, 2.5])[2] == []
    assert _z([2.5, 0.5, 1.5])[2] == []  # the signalling point must itself be beyond 2 sigma


def test_rule_3_four_of_five_beyond_1_sigma_same_side():
    assert _z([1.5, 1.5, 0, 1.5, 1.5])[3] == [5]
    assert _z([1.5, 1.5, 1.5, 0.5, 1.5])[3] == [5]
    assert _z([1.5, 1.5, 1.5, 1.5, 0.5])[3] == []  # the signalling point must itself be beyond 1 sigma
    assert _z([1.5, 1.5, 1.5, 0.5, 0.5])[3] == []
    assert _z([-1.5, -1.5, 0, -1.5, -1.5])[3] == [5]


def test_rule_4_eight_on_one_side():
    assert _z([0.1] * 7)[4] == []
    assert _z([0.1] * 8)[4] == [8]
    assert _z([0.1] * 8 + [0.2])[4] == [8, 9]
    assert _z([0.1] * 4 + [-0.1] + [0.1] * 7)[4] == []
    assert _z([-0.1] * 8)[4] == [8]


def test_a_window_must_be_complete():
    assert _z([2.5, 2.5])[2] == [] and _z([1.5] * 4)[3] == []


# --- Expected behaviour (simulation and its guided questions) -------------------------------


def test_range_distribution_matches_simulation():
    rng = np.random.default_rng(7)
    w = np.ptp(rng.standard_normal((400_000, 5)), axis=1)
    for corte in (2.0, 3.0, 4.917):
        assert u2.prob_acima_amplitude(corte) == pytest.approx(float(np.mean(w > corte)), abs=1.5e-3)
    assert u2.prob_acima_amplitude(0) == 1.0


def test_probability_of_a_point_out_of_the_xbar_chart(sub):
    f = u2.limites_xbar_r(sub[:BASE])
    assert u2.subgrupos_ate_sinal(u2.prob_xbar_fora(f)) == pytest.approx(370.4, rel=5e-3)  # about 1 / 0.0027
    # one standard deviation of single shafts: 1 sigma * sqrt(5) = 2.24 sigma of the mean
    assert u2.subgrupos_ate_sinal(u2.prob_xbar_fora(f, 1.0)) == pytest.approx(4.5, abs=0.05)
    assert u2.prob_xbar_fora(f, 1.0) == pytest.approx(u2.prob_xbar_fora(f, -1.0))
    assert u2.prob_xbar_fora(f, 0, 2.0) > u2.prob_xbar_fora(f, 0, 1.0)
    assert u2.subgrupos_ate_sinal(0.0) == math.inf


def test_probability_of_a_range_out_of_the_r_chart(sub):
    f = u2.limites_xbar_r(sub[:BASE])
    assert 1 / u2.prob_r_fora(f) == pytest.approx(217, abs=2)
    assert u2.prob_r_fora(f, 2.0) > 0.4 > u2.prob_r_fora(f, 1.5) > u2.prob_r_fora(f, 1.0)
