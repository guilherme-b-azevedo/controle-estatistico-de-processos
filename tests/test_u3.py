"""Tests for the Unit 3 helpers and the facts the unit text is written around.

The reference numbers in ``TABELA_P`` and the ``test_*_independent_*`` values were computed apart from
``cep.u3`` (a separate script that reads only the CSV files), then pasted here as plain constants.
"""

from __future__ import annotations

import math
import statistics

import pytest

from cep import datasets as D
from cep import fmt, u2, u3

ESP, ESPC = D.U3_SPECIAL_DAY, D.U3_SPECIAL_SAMPLE


@pytest.fixture(scope="module")
def dias():
    return u3.carregar_defeituosos()


@pytest.fixture(scope="module")
def amostras():
    return u3.carregar_defeitos()


# (day, n, D, sigma, lower limit before flooring, lower limit, upper limit, z), centre line from all 25 days
TABELA_P = [
    (1, 193, 3, 0.01484, -2e-05, 0.0, 0.089, -1.95),
    (2, 240, 7, 0.01331, 0.00458, 0.0046, 0.0844, -1.15),
    (3, 214, 10, 0.0141, 0.00222, 0.0022, 0.0868, 0.16),
    (4, 215, 9, 0.01406, 0.00232, 0.0023, 0.0867, -0.19),
    (5, 256, 7, 0.01289, 0.00584, 0.0058, 0.0832, -1.33),
    (6, 214, 14, 0.0141, 0.00222, 0.0022, 0.0868, 1.48),
    (7, 243, 7, 0.01323, 0.00482, 0.0048, 0.0842, -1.19),
    (8, 205, 7, 0.0144, 0.0013, 0.0013, 0.0877, -0.72),
    (9, 227, 10, 0.01369, 0.00345, 0.0034, 0.0856, -0.03),
    (10, 230, 10, 0.0136, 0.00372, 0.0037, 0.0853, -0.08),
    (11, 244, 18, 0.0132, 0.0049, 0.0049, 0.0841, 2.22),
    (12, 247, 8, 0.01312, 0.00515, 0.0051, 0.0839, -0.92),
    (13, 231, 7, 0.01357, 0.00381, 0.0038, 0.0852, -1.05),
    (14, 230, 31, 0.0136, 0.00372, 0.0037, 0.0853, 6.64),
    (15, 191, 9, 0.01492, -0.00025, 0.0, 0.0893, 0.17),
    (16, 255, 14, 0.01291, 0.00577, 0.0058, 0.0833, 0.8),
    (17, 199, 11, 0.01462, 0.00065, 0.0007, 0.0884, 0.74),
    (18, 237, 6, 0.0134, 0.00432, 0.0043, 0.0847, -1.43),
    (19, 181, 8, 0.01533, -0.00147, 0.0, 0.0905, -0.02),
    (20, 210, 10, 0.01423, 0.00182, 0.0018, 0.0872, 0.22),
    (21, 242, 11, 0.01326, 0.00474, 0.0047, 0.0843, 0.07),
    (22, 184, 5, 0.0152, -0.0011, 0.0, 0.0901, -1.14),
    (23, 215, 9, 0.01406, 0.00232, 0.0023, 0.0867, -0.19),
    (24, 240, 8, 0.01331, 0.00458, 0.0046, 0.0844, -0.84),
    (25, 206, 8, 0.01437, 0.00141, 0.0014, 0.0876, -0.4),
]


# --- Loaders ----------------------------------------------------------------------------


def test_loaders_match_generator(dias, amostras):
    _, gen = next(d for d in D.DATASETS if d.arquivo == "u3_defeituosos.csv").table()
    assert [(d.numero, d.data, d.inspecionados, d.defeituosos) for d in dias] == [tuple(g) for g in gen]
    _, gen = next(d for d in D.DATASETS if d.arquivo == "u3_defeitos.csv").table()
    assert [(a.numero, a.data, a.defeitos) for a in amostras] == [tuple(g) for g in gen]
    assert len(dias) == D.U3_DAYS and len(amostras) == D.U3_SAMPLES


def test_day_and_sample_properties(dias):
    assert dias[0].p == dias[0].defeituosos / dias[0].inspecionados
    assert all(D.U3_INSPECTED[0] <= d.inspecionados <= D.U3_INSPECTED[1] for d in dias)


# --- p chart ----------------------------------------------------------------------------


def test_p_chart_matches_independent_numbers(dias):
    lim = u3.limites_p(dias)
    assert (lim.total_inspecionados, lim.total_defeituosos) == (5549, 247)
    assert lim.pbar == pytest.approx(247 / 5549) and round(lim.pbar, 6) == 0.044513
    assert lim.nbar == pytest.approx(221.96, abs=5e-3)
    assert statistics.fmean(d.p for d in dias) == pytest.approx(0.044355, abs=5e-7), "the mean of the fractions is not pbar"
    z = u3.escores_z_p(dias, lim)
    for (k, n, d, sigma, bruto, lic, lsc, zk), dia, l, zi in zip(TABELA_P, dias, lim.dias, z):
        assert (dia.numero, dia.inspecionados, dia.defeituosos) == (k, n, d)
        assert l.sigma == pytest.approx(sigma, abs=5e-6)
        assert l.lic_bruto == pytest.approx(bruto, abs=5e-6)
        assert l.lic == pytest.approx(lic, abs=5e-5) and l.lsc == pytest.approx(lsc, abs=5e-5)
        assert zi == pytest.approx(zk, abs=5e-3)


def test_p_chart_signals_and_floored_limits(dias):
    lim = u3.limites_p(dias)
    assert u3.fora_p(dias, lim) == [ESP]
    assert [d.numero for d, l in zip(dias, lim.dias) if l.lic_bruto < 0] == [1, 15, 19, 22]
    assert all(l.lic == 0.0 for l in lim.dias if l.lic_bruto < 0) and all(l.lic > 0 for l in lim.dias if l.lic_bruto >= 0)
    assert u3.n_minimo_lic(lim.pbar) == pytest.approx(193.19, abs=5e-3)
    # the lower limit is positive exactly for the days with n above that value
    assert all((l.lic > 0) == (d.inspecionados > u3.n_minimo_lic(lim.pbar)) for d, l in zip(dias, lim.dias))


def test_p_chart_revision_without_the_special_day(dias):
    rev = u3.limites_p(dias, excluir=[ESP])
    assert (rev.total_inspecionados, rev.total_defeituosos) == (5319, 216)
    assert rev.pbar == pytest.approx(216 / 5319) and rev.usados == tuple(d.numero for d in dias if d.numero != ESP)
    assert rev.nbar == pytest.approx(5319 / 24)
    assert len(rev.dias) == len(dias), "limits are still returned for the excluded day"
    assert u3.fora_p(dias, rev) == [ESP]
    assert u3.n_minimo_lic(rev.pbar) == pytest.approx(212.62, abs=5e-3)
    # worked values of the revised limits (independent script)
    assert (round(rev.do_dia(6).lsc, 4), round(rev.do_dia(11).lsc, 4), round(rev.do_dia(14).lsc, 4)) == (0.0811, 0.0785, 0.0797)
    assert round(rev.do_dia(22).lic_bruto, 5) == -0.00304 and rev.do_dia(22).lic == 0.0


def test_p_chart_run_rules_are_silent_apart_from_rule_1(dias):
    lim = u3.limites_p(dias)
    assert u2.regras(u3.escores_z_p(dias, lim), 0.0, 1.0) == {1: [ESP], 2: [], 3: [], 4: []}
    rev = u3.limites_p(dias, excluir=[ESP])
    z = [zi for d, zi in zip(dias, u3.escores_z_p(dias, rev)) if d.numero != ESP]
    assert u2.regras(z, 0.0, 1.0) == {1: [], 2: [], 3: [], 4: []}


def test_average_n_shortcut_matches_the_text(dias):
    lim = u3.limites_p(dias)
    atalho = u3.limite_p(lim.pbar, lim.nbar)
    assert (round(atalho.lic, 5), round(atalho.lsc, 5)) == (0.00298, 0.08604)
    assert [d.numero for d in dias if d.p > atalho.lsc or d.p < atalho.lic] == [ESP]


def test_limit_of_one_day_by_hand():
    l = u3.limite_p(0.05, 100)
    assert l.sigma == pytest.approx(math.sqrt(0.05 * 0.95 / 100))
    assert l.lsc == pytest.approx(0.05 + 3 * l.sigma) and l.lic == 0.0 and l.lic_bruto < 0
    assert u3.limite_p(0.5, 400).lic == pytest.approx(0.5 - 3 * 0.025)


# --- c chart ----------------------------------------------------------------------------


def test_c_chart_matches_independent_numbers(amostras):
    assert [a.defeitos for a in amostras] == [3, 6, 2, 5, 3, 5, 7, 1, 3, 5, 6, 8, 3, 6, 5, 4, 2, 2, 3, 3, 3, 1, 12, 4, 2, 5, 1, 4, 1, 9]
    lim = u3.limites_c(amostras)
    assert lim.total == 124 and lim.cbar == pytest.approx(124 / 30)
    assert lim.sigma == pytest.approx(2.03306, abs=5e-6)
    assert lim.lsc == pytest.approx(10.2325, abs=5e-5) and lim.lic_bruto == pytest.approx(-1.9658, abs=5e-5)
    assert lim.lic == 0.0
    assert u3.fora_c(amostras, lim) == [ESPC]
    rev = u3.limites_c(amostras, excluir=[ESPC])
    assert rev.total == 112 and rev.cbar == pytest.approx(112 / 29) and rev.usados == tuple(a.numero for a in amostras if a.numero != ESPC)
    assert rev.lsc == pytest.approx(9.7577, abs=5e-5) and rev.lic_bruto == pytest.approx(-2.0336, abs=5e-5)
    assert u3.fora_c(amostras, rev) == [ESPC]
    assert math.floor(lim.lsc) + 1 == 11 and math.floor(rev.lsc) + 1 == 10


def test_c_chart_run_rules_and_the_largest_ordinary_count(amostras):
    lim, rev = u3.limites_c(amostras), u3.limites_c(amostras, excluir=[ESPC])
    assert u2.regras(u3.escores_z_c(amostras, lim), 0.0, 1.0) == {1: [ESPC], 2: [], 3: [], 4: []}
    outras = [a for a in amostras if a.numero != ESPC]
    assert u2.regras(u3.escores_z_c(outras, rev), 0.0, 1.0) == {1: [], 2: [], 3: [], 4: []}
    a_max = max(outras, key=lambda a: a.defeitos)
    assert (a_max.numero, a_max.defeitos) == (30, 9) and a_max.defeitos > 2 * lim.cbar and a_max.defeitos < rev.lsc


def test_c_lower_limit_is_zero_below_nine():
    assert u3.C_MINIMO_LIC == 9
    assert u3.limites_c([u3.Amostra(1, "x", 9)]).lic_bruto == 0.0
    assert u3.limites_c([u3.Amostra(1, "x", 10)]).lic > 0
    assert u3.limites_c([u3.Amostra(1, "x", 8)]).lic == 0.0


# --- Exact distributions ------------------------------------------------------------------


def test_binomial_and_poisson_masses():
    assert math.fsum(u3.binomial_pmf(k, 12, 0.3) for k in range(13)) == pytest.approx(1.0)
    assert u3.binomial_pmf(2, 5, 0.5) == pytest.approx(10 / 32)
    assert math.fsum(u3.poisson_pmf(k, 3.7) for k in range(80)) == pytest.approx(1.0)
    assert u3.poisson_pmf(0, 2.0) == pytest.approx(math.exp(-2.0)) and u3.poisson_pmf(3, 2.0) == pytest.approx(math.exp(-2.0) * 8 / 6)


def test_smallest_count_beyond_a_limit_follows_the_charts_comparison():
    for n in (5, 181, 230, 256):
        for limite in (0.0, 0.0833, 0.3054, 0.5, 0.2, 0.25):
            k = u3.menor_contagem_acima(n, limite)
            assert k / n > limite and (k == 0 or (k - 1) / n <= limite), (n, limite)
    assert u3.menor_contagem_acima(5, 0.3054) == 2  # 1 / 5 = 20% is below, 2 / 5 = 40% is above
    assert u3.menor_contagem_acima(10, 0.3) == 4, "3 / 10 is not beyond 30%"


def test_binomial_tail_probabilities_match_independent_numbers(dias):
    rev = u3.limites_p(dias, excluir=[ESP])
    l5, l14 = u3.limite_p(rev.pbar, 5), rev.do_dia(ESP)
    assert round(l5.lsc, 4) == 0.3054 and u3.menor_contagem_acima(5, l5.lsc) == 2
    assert u3.binomial_pmf(0, 5, rev.pbar) == pytest.approx(0.8128, abs=5e-5)
    assert u3.prob_binomial_acima(5, 0.12, l5.lsc) == pytest.approx(0.1125, abs=5e-5)
    assert u3.prob_binomial_acima(230, 0.12, l14.lsc) == pytest.approx(0.9727, abs=5e-5)
    assert u3.prob_binomial_acima(230, rev.pbar, l14.lsc) == pytest.approx(0.00292, abs=5e-6)
    assert u3.prob_binomial_abaixo(230, rev.pbar, l14.lic) == pytest.approx(0.00007, abs=5e-6)
    assert u3.prob_binomial_abaixo(181, rev.pbar, u3.limite_p(rev.pbar, 181).lic) == 0.0
    assert u3.prob_binomial_acima(181, 0.12, u3.limite_p(rev.pbar, 181).lsc) == pytest.approx(0.9277, abs=5e-5)
    assert u3.prob_binomial_acima(256, rev.pbar, u3.limite_p(rev.pbar, 256).lsc) == pytest.approx(0.00434, abs=5e-6)


def test_poisson_tail_probabilities_match_independent_numbers(amostras):
    rev, lim = u3.limites_c(amostras, excluir=[ESPC]), u3.limites_c(amostras)
    assert u3.prob_poisson_acima(lim.cbar, lim.lsc) == pytest.approx(0.00362, abs=5e-6)
    assert u3.prob_poisson_acima(rev.cbar, rev.lsc) == pytest.approx(0.00646, abs=5e-6)
    assert u3.prob_poisson_acima(rev.cbar, rev.lsc) / u3.prob_normal_acima(3) == pytest.approx(4.78, abs=5e-3)
    assert u3.poisson_pmf(0, rev.cbar) == pytest.approx(0.0210, abs=5e-5)
    assert u3.prob_poisson_acima(rev.cbar, rev.cbar + 2 * rev.sigma) == pytest.approx(0.0433, abs=5e-5)
    assert u3.prob_poisson_abaixo(rev.cbar, rev.cbar - 2 * rev.sigma) == 0.0
    assert u3.prob_poisson_acima(rev.cbar, 8) == pytest.approx(0.0175, abs=5e-5)  # P(C >= 9)
    assert u3.prob_poisson_abaixo(2.5, 2.5) == pytest.approx(u3.poisson_pmf(0, 2.5) + u3.poisson_pmf(1, 2.5) + u3.poisson_pmf(2, 2.5))
    assert u3.prob_poisson_abaixo(4.0, 0) == 0.0


def test_normal_tail_and_points_to_signal():
    assert u3.prob_normal_acima(3) == pytest.approx(0.00135, abs=5e-6)
    assert u3.prob_normal_acima(0) == 0.5
    assert fmt.cerca(u3.pontos_ate_sinal(u3.prob_normal_acima(3))) == "740"
    assert u3.pontos_ate_sinal(0.25) == 4.0 and u3.pontos_ate_sinal(0) == math.inf


def test_nist_constants():
    assert (u3.NIST_MEDIA_MINIMA_POISSON, u3.NIST_MINIMO_NP, u3.K_SIGMA) == (5, 5, 3)
    assert u3.N_FABRICA == (180, 260)


# --- Expected behaviour (simulation) -------------------------------------------------------


def test_signal_probability_of_a_day_matches_a_direct_sum(dias):
    pbar = u3.limites_p(dias, excluir=[ESP]).pbar
    for n, p in ((5, 0.12), (220, 0.12), (220, pbar), (181, 0.01), (300, 0.15), (50, 0.0)):
        l = u3.limite_p(pbar, n)
        direto = math.fsum(u3.binomial_pmf(k, n, p) for k in range(n + 1) if k / n > l.lsc or k / n < l.lic)
        assert u3.prob_sinal_p(pbar, n, p) == pytest.approx(direto, abs=1e-12), (n, p)
    assert u3.prob_sinal_p(pbar, 5, 0.12) == pytest.approx(0.1125, abs=5e-5)
    assert u3.prob_sinal_p(pbar, 220, pbar) < u3.prob_sinal_p(pbar, 220, 0.08) < u3.prob_sinal_p(pbar, 220, 0.12)


def test_signal_probability_in_the_factory_range(dias):
    pbar = u3.limites_p(dias, excluir=[ESP]).pbar
    ns = range(180, 261)
    assert u3.prob_sinal_p_fabrica(pbar, 0.12) == pytest.approx(statistics.fmean(u3.prob_sinal_p(pbar, n, 0.12) for n in ns))
    assert 0.9 < u3.prob_sinal_p_fabrica(pbar, 0.12) < 1.0


def test_signal_probability_of_a_c_chart_sample(amostras):
    rev = u3.limites_c(amostras, excluir=[ESPC])
    assert u3.prob_sinal_c(rev.cbar, rev.cbar) == pytest.approx(u3.prob_poisson_acima(rev.cbar, rev.lsc), abs=1e-12)
    assert u3.prob_sinal_c(rev.cbar, 8.0) == pytest.approx(u3.prob_poisson_acima(8.0, rev.lsc), abs=1e-12)
    # with a mean far below the centre line the lower limit is zero, so a drop never signals
    assert u3.prob_sinal_c(rev.cbar, 0.5) < u3.prob_sinal_c(rev.cbar, rev.cbar)
