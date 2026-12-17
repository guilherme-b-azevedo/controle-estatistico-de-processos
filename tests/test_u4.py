"""Tests for the Unit 4 helpers and the facts the unit text is written around.

The reference numbers below were computed apart from ``cep.u4`` (a separate script that reads only the
CSV files, standard library only), then pasted here as plain constants.
"""

from __future__ import annotations

import math
import statistics

import pytest

from cep import datasets as D
from cep import u1, u2, u3, u4

# (subgroup, mean, range) of the 25 hourly subgroups
TABELA = [
    (1, 25.0052, 0.022), (2, 25.0080, 0.030), (3, 25.0106, 0.015), (4, 25.0058, 0.013), (5, 25.0072, 0.029),
    (6, 25.0068, 0.016), (7, 25.0102, 0.016), (8, 25.0042, 0.031), (9, 25.0034, 0.023), (10, 25.0074, 0.041),
    (11, 25.0096, 0.029), (12, 25.0092, 0.026), (13, 25.0086, 0.038), (14, 25.0050, 0.035), (15, 25.0088, 0.026),
    (16, 25.0140, 0.028), (17, 25.0108, 0.042), (18, 25.0098, 0.032), (19, 25.0176, 0.035), (20, 24.9966, 0.015),
    (21, 25.0088, 0.037), (22, 25.0036, 0.037), (23, 25.0030, 0.015), (24, 25.0090, 0.027), (25, 25.0024, 0.026),
]


@pytest.fixture(scope="module")
def sub():
    return u4.carregar()


@pytest.fixture(scope="module")
def est(sub):
    return u4.estudo(sub)


# --- Loader and data ----------------------------------------------------------------------


def test_loader_matches_generator(sub):
    _, gen = next(d for d in D.DATASETS if d.arquivo == "u4_capacidade.csv").table()
    assert len(sub) == D.U4_SUBGROUPS
    for k, s in enumerate(sub, start=1):
        linhas = [r for r in gen if r[0] == k]
        assert s.numero == k and s.data_hora == linhas[0][1]
        assert s.valores == tuple(r[3] for r in linhas) and len(s.valores) == D.U4_SUBGROUP_SIZE == u2.N_SUBGRUPO


def test_subgroup_means_and_ranges_match_the_independent_table(sub):
    for s, (k, media, amplitude) in zip(sub, TABELA):
        assert s.numero == k
        assert s.media == pytest.approx(media, abs=1e-9) and s.amplitude == pytest.approx(amplitude, abs=1e-9)


def test_values_flatten_in_collection_order(sub):
    x = u4.valores(sub)
    assert len(x) == 125 and (min(x), max(x)) == (24.986, 25.038)
    assert x[:5] == [24.990, 25.012, 25.007, 25.011, 25.006]
    assert sum(x[:5]) == pytest.approx(125.026) and sum(x[5:10]) == pytest.approx(125.040)


def test_the_study_runs_from_monday_morning_to_tuesday_afternoon(sub):
    assert (sub[0].data_hora, sub[-1].data_hora) == ("2027-06-07 06:00", "2027-06-08 14:00")
    assert {s.data_hora[:10] for s in sub} == {"2027-06-07", "2027-06-08"}


# --- Constants ---------------------------------------------------------------------------------


def test_constants_quote_nist_and_the_contract():
    assert u4.CPK_CONTRATO == 1.33
    assert (u4.NIST_N_GRANDE, u4.NIST_N_APROX, u4.NIST_N_ESTUDO) == (50, 25, 100)
    assert u4.NIST_TABELA_CP == (1.00, 1.33, 1.66, 2.00) and u4.NIST_TABELA_LARGURAS == (6, 8, 10, 12)
    assert u4.NIST_TABELA_PPM_133 == 64 and u4.NIST_CPK_EXEMPLO == 1.0
    assert u4.Z95 == pytest.approx(1.959964, abs=1e-6)
    assert (u4.LIE, u4.LSE, u4.NOMINAL) == (24.950, 25.050, 25.000)


def test_nist_table_of_rejects_is_recomputed_from_the_normal_model():
    # NIST/SEMATECH 6.1.6 prints 0.27 %, 64 ppm, 0.6 ppm and 2 ppb for Cp = 1.00, 1.33, 1.66, 2.00 (widths 6, 8, 10, 12 sigma)
    ppm = [1e6 * u4.rejeitos_centrado(w / 6) for w in u4.NIST_TABELA_LARGURAS]
    assert ppm == pytest.approx([2699.796063, 63.342484, 0.573303, 0.001973], abs=1e-6)
    assert round(ppm[0] / 1e4, 2) == 0.27 and round(ppm[1]) == 63 and round(ppm[2], 1) == 0.6 and round(ppm[3] * 1e3) == 2
    # NIST rounds Cp = 8/6 to 1.33 and prints 64 ppm; the exact value for 8 sigma is 63.3 ppm
    assert round(1e6 * u4.rejeitos_centrado(1.33)) == 66 and u4.NIST_TABELA_PPM_133 == 64
    assert [round(100 / (w / 6)) for w in u4.NIST_TABELA_LARGURAS] == [100, 75, 60, 50]  # "% of spec used"


# --- Indices -----------------------------------------------------------------------------------


def test_limits_of_the_stability_chart_match_the_independent_script(est):
    lim = est.lim
    assert lim.k == 25
    assert lim.soma_medias == pytest.approx(625.185600, abs=1e-6) and lim.soma_amplitudes == pytest.approx(0.684, abs=1e-9)
    assert lim.centro == pytest.approx(25.007424, abs=1e-9) and lim.rbar == pytest.approx(0.027360, abs=1e-9)
    assert lim.lsc == pytest.approx(25.023211, abs=1e-6) and lim.lic == pytest.approx(24.991637, abs=1e-6)
    assert lim.lsc_r == pytest.approx(0.057839, abs=1e-6) and lim.lic_r == 0.0
    assert lim.sigma == pytest.approx(0.011763, abs=1e-6) and lim.sigma_media == pytest.approx(0.005262, abs=1e-6)


def test_the_process_is_stable_and_inside_the_specification(est):
    assert est.fora_x == [] and est.fora_r == []
    assert est.regras == {1: [], 2: [], 3: [], 4: []}
    assert est.fora_espec == []
    medias = est.medias
    assert (medias.index(max(medias)) + 1, medias.index(min(medias)) + 1) == (19, 20)


def test_overall_statistics(est):
    assert est.n == 125 and est.media_total == pytest.approx(est.lim.centro, abs=1e-12)
    assert est.s == pytest.approx(0.011181, abs=1e-6)
    assert est.s / est.lim.sigma == pytest.approx(0.9506, abs=1e-4)


def test_indices_with_sigma_within_the_subgroups(est):
    c = est.dentro
    assert (c.media, c.sigma) == (est.lim.centro, est.lim.sigma)
    assert c.cp == pytest.approx(1.416910, abs=1e-6) and c.cpu == pytest.approx(1.206527, abs=1e-6)
    assert c.cpl == pytest.approx(1.627293, abs=1e-6) and c.cpk == pytest.approx(1.206527, abs=1e-6)
    assert c.k == pytest.approx(0.148480, abs=1e-6) and c.fracao_usada == pytest.approx(0.705761, abs=1e-6)
    assert c.z_acima == pytest.approx(3.619582, abs=1e-6) and c.z_abaixo == pytest.approx(4.881880, abs=1e-6)
    assert c.ppm_acima == pytest.approx(147.539387, abs=1e-5) and c.ppm_abaixo == pytest.approx(0.525397, abs=1e-6)
    assert c.ppm_total == pytest.approx(148.064784, abs=1e-5)
    assert 125 * c.ppm_total / 1e6 == pytest.approx(0.0185, abs=5e-5)


def test_indices_with_the_overall_standard_deviation(est):
    t = est.total
    assert (t.media, t.sigma) == (est.media_total, est.s)
    assert t.cp == pytest.approx(1.490590, abs=1e-6) and t.cpu == pytest.approx(1.269268, abs=1e-6)
    assert t.cpl == pytest.approx(1.711913, abs=1e-6) and t.cpk == pytest.approx(1.269268, abs=1e-6)
    assert t.ppm_acima == pytest.approx(70.103532, abs=1e-5) and t.ppm_total == pytest.approx(70.244050, abs=1e-5)
    assert t.cpk > est.dentro.cpk, "Ppk > Cpk here because s < Rbar/d2"


def test_index_identities(est):
    for ind in (est.dentro, est.total, u4.indices(25.030, 0.010), u4.indices(24.97, 0.008)):
        assert ind.cp == pytest.approx((ind.cpu + ind.cpl) / 2)  # NIST/SEMATECH 6.1.6
        assert ind.cpk == pytest.approx(ind.cp * (1 - ind.k))  # NIST/SEMATECH 6.1.6, the k form
        assert ind.cpk <= ind.cp and ind.z_acima == pytest.approx(3 * ind.cpu) and ind.z_abaixo == pytest.approx(3 * ind.cpl)
        assert ind.fracao_usada == pytest.approx(1 / ind.cp)
    centrado = u4.indices(25.0, 0.01)
    assert centrado.cpk == pytest.approx(centrado.cp) and centrado.k == 0.0
    assert centrado.ppm_acima == pytest.approx(centrado.ppm_abaixo)
    assert centrado.ppm_total == pytest.approx(1e6 * u4.rejeitos_centrado(centrado.cp))


def test_a_one_sided_requirement_uses_only_the_index_of_that_side():
    # self-study 2: roughness Ra <= 1.6 um, mean 0.9, s 0.15 (hypothetical)
    ra = u4.indices(0.9, 0.15, lie=-math.inf, lse=1.6)
    assert ra.cpu == pytest.approx(1.5556, abs=1e-4) and ra.z_acima == pytest.approx(4.6667, abs=1e-4)
    assert ra.ppm_acima == pytest.approx(1.5306, abs=1e-4)
    assert ra.cpk == ra.cpu and ra.ppm_abaixo == 0.0


def test_phi_matches_a_known_value():
    assert u4.phi(0.0) == 0.5 and u4.phi(1.959964) == pytest.approx(0.975, abs=1e-6)


# --- Improvement options ---------------------------------------------------------------------------


def test_centring_and_sigma_reduction(est):
    cen = u4.indices(D.NOMINAL_MM, est.lim.sigma)
    assert cen.cpk == pytest.approx(1.416910, abs=1e-6) and cen.k == 0.0
    assert cen.ppm_acima == pytest.approx(10.653698, abs=1e-5) and cen.ppm_total == pytest.approx(21.307396, abs=1e-5)
    assert cen.z_acima == pytest.approx(4.250731, abs=1e-6)
    assert est.dentro.ppm_total / cen.ppm_total == pytest.approx(6.95, abs=0.01), '"cerca de um sétimo"'
    sigma = u4.sigma_para_cpk(est.lim.centro, u4.CPK_CONTRATO)
    assert sigma == pytest.approx(0.010671, abs=1e-6) and 1 - sigma / est.lim.sigma == pytest.approx(0.0928, abs=1e-4)
    red = u4.indices(est.lim.centro, sigma)
    assert red.cpk == pytest.approx(1.33, abs=1e-12) and red.cp == pytest.approx(1.561913, abs=1e-6)
    assert red.ppm_acima == pytest.approx(33.036648, abs=1e-5) and red.ppm_total == pytest.approx(33.073586, abs=1e-5)
    assert u4.indices(est.lim.centro, 0.95 * est.lim.sigma).cpk == pytest.approx(1.2700, abs=5e-5)  # objective 3, option b


def test_sigma_for_cpk_uses_the_nearer_limit_on_either_side():
    for media in (25.0074, 24.99, 25.0):
        s = u4.sigma_para_cpk(media, 1.33)
        assert u4.indices(media, s).cpk == pytest.approx(1.33)
    assert u4.sigma_para_cpk(24.99, 1.0) == pytest.approx(0.04 / 3)  # the lower limit is the nearer one


def test_the_gap_between_cpk_and_cp_is_the_off_centre_loss(est):
    assert est.dentro.cp > u4.CPK_CONTRATO > est.dentro.cpk, "story: Cp passes the contract value, Cpk does not"
    assert est.dentro.cpk == pytest.approx(est.dentro.cp * (1 - 0.148480), abs=1e-6)
    assert est.lim.centro - D.NOMINAL_MM == pytest.approx(0.007424, abs=1e-9)


# --- Uncertainty --------------------------------------------------------------------------------------


def test_nist_interval_for_cpk(est):
    lo, hi = u4.intervalo_cpk(est.dentro.cpk, est.n)
    assert (lo, hi) == pytest.approx((1.0454, 1.3677), abs=1e-4) and u4.meia_largura_cpk(est.dentro.cpk, est.n) == pytest.approx(0.1611, abs=1e-4)
    assert lo < u4.CPK_CONTRATO < hi, "the contract value is inside the interval"
    assert u4.intervalo_cpk(est.total.cpk, est.n) == pytest.approx((1.1008, 1.4377), abs=1e-4)
    # self-study 3: Rafael's 6 subgroups (30 shafts), Cpk 1.40
    lo, hi = u4.intervalo_cpk(1.40, 30)
    assert (lo, hi) == pytest.approx((1.0205, 1.7795), abs=1e-4) and u4.meia_largura_cpk(1.40, 30) == pytest.approx(0.3795, abs=1e-4)
    assert lo < u4.CPK_CONTRATO and 30 >= u4.NIST_N_APROX and 30 < u4.NIST_N_ESTUDO


def test_the_interval_formula_by_hand():
    n, cpk = 125, 1.2065
    a = 1 / (9 * n)
    b = cpk**2 / (2 * (n - 1))
    assert u4.meia_largura_cpk(cpk, n, 1.96) == pytest.approx(1.96 * math.sqrt(a + b))
    assert a == pytest.approx(0.00088889, abs=1e-8) and b == pytest.approx(0.0058693, abs=1e-6)


def test_cpk_estimated_from_lists_matches_the_study(sub, est):
    assert u4.cpk_estimado([list(s.valores) for s in sub]) == pytest.approx(est.dentro.cpk, abs=1e-12)
    # a different mean and spread change it as the formulas say
    grupos = [[10.0, 10.2, 9.9, 10.1, 10.0], [10.1, 10.3, 10.0, 10.2, 10.1]]
    xbb = (50.2 / 5 + 50.7 / 5) / 2
    rbar = (0.3 + 0.3) / 2
    assert u4.cpk_estimado(grupos, lie=9.0, lse=11.0) == pytest.approx(min(11 - xbb, xbb - 9) / (3 * rbar / u2.D2))


def test_simulation_is_seeded_and_unbiased_enough(est):
    a = u4.simular_cpk(est.lim.centro, est.lim.sigma, 25, repeticoes=300)
    assert a == u4.simular_cpk(est.lim.centro, est.lim.sigma, 25, repeticoes=300)
    assert a != u4.simular_cpk(est.lim.centro, est.lim.sigma, 25, repeticoes=300, semente=5)
    assert len(a) == 300


def test_percentile_matches_linear_interpolation():
    v = [5.0, 1.0, 4.0, 2.0, 3.0]
    assert [u4.percentil(v, p) for p in (0, 0.25, 0.5, 0.9, 1)] == pytest.approx([1, 2, 3, 4.6, 5])
    assert u4.percentil([7.0], 0.975) == 7.0
    nums = statistics.quantiles(v, n=40, method="inclusive")  # 2.5%, 5%, ...
    assert u4.percentil(v, 0.025) == pytest.approx(nums[0]) and u4.percentil(v, 0.975) == pytest.approx(nums[-1])


@pytest.fixture(scope="module")
def simulados(est):
    c = est.dentro
    return {k: u4.simular_cpk(c.media, c.sigma, k) for k in (25, 6)}


def test_nist_interval_is_a_little_narrow_for_the_rbar_d2_estimate(est, simulados):
    """The unit says the NIST formula, written for estimates that use s, gives a slightly narrow interval for
    ``Rbar/d2``: the seeded simulation of studies with the study's own mean and sigma backs "um pouco maior"."""
    cpk = est.dentro.cpk
    nist = 2 * u4.meia_largura_cpk(cpk, 125)
    sim = u4.percentil(simulados[25], 0.975) - u4.percentil(simulados[25], 0.025)
    assert nist < sim < 1.3 * nist, (nist, sim)  # wider, but only by about a sixth
    assert 1.1 < sim / nist < 1.25
    assert statistics.stdev(simulados[25]) > nist / (2 * u4.Z95)
    # the estimator is close to unbiased: the median sits near the true Cpk
    assert statistics.median(simulados[25]) == pytest.approx(cpk, abs=0.02)


def test_numbers_behind_the_guided_answers_of_the_simulation(est, simulados):
    """Para explorar 3: the spread of the estimates with 25 and with 6 subgroups, and the share reaching 1,33."""
    cpk = est.dentro.cpk
    for k, faixa, acima in ((25, (1.04, 1.42), 0.12), (6, (0.91, 1.72), 0.29)):
        v = simulados[k]
        assert u4.percentil(v, 0.025) == pytest.approx(faixa[0], abs=0.02) and u4.percentil(v, 0.975) == pytest.approx(faixa[1], abs=0.02)
        assert sum(x >= u4.CPK_CONTRATO for x in v) / len(v) == pytest.approx(acima, abs=0.01)
    assert cpk < u4.CPK_CONTRATO
    # fewer subgroups, wider spread and more studies that reach the contract value by luck
    assert statistics.stdev(simulados[6]) > 1.8 * statistics.stdev(simulados[25])


# --- Moments ------------------------------------------------------------------------------------------


def test_the_data_look_roughly_normal(sub):
    a, c = u4.momentos(u4.valores(sub))
    assert a == pytest.approx(0.236, abs=1e-3) and c == pytest.approx(2.479, abs=1e-3)
    assert abs(a) < 0.5 and 2.0 < c < 4.0


# --- Other units used by the story and the questions ----------------------------------------------------


def test_unit_1_shift_b_before_the_improvements():
    B = u1.resumir(u1.por_turno(u1.carregar())["B"])
    antes = u4.indices(B.media, B.desvio)
    assert (B.n, B.media, B.desvio) == (60, pytest.approx(25.013850, abs=1e-9), pytest.approx(0.016165, abs=1e-6))
    assert antes.cp == pytest.approx(1.0310, abs=1e-4) and antes.cpu == pytest.approx(0.7454, abs=1e-4)
    assert antes.cpl == pytest.approx(1.3166, abs=1e-4) and antes.cpk == pytest.approx(0.7454, abs=1e-4)
    assert antes.ppm_acima == pytest.approx(12666.9, abs=0.1) and antes.ppm_abaixo == pytest.approx(39.1042, abs=1e-3)
    A = u1.resumir(u1.por_turno(u1.carregar())["A"])
    assert u4.indices(A.media, A.desvio).cpk == pytest.approx(1.7213, abs=1e-4)


def test_june_against_march_and_shift_b(est):
    sub2 = u2.carregar_subgrupos()
    mar = u2.limites_xbar_r(sub2[:D.U2_SHIFT_FROM - 1])
    assert mar.centro == pytest.approx(25.002400, abs=1e-9) and mar.sigma == pytest.approx(0.011202, abs=1e-6)
    m = u4.indices(mar.centro, mar.sigma)
    assert m.cp == pytest.approx(1.4878, abs=1e-4) and m.cpk == pytest.approx(1.4164, abs=1e-4)
    assert est.lim.centro - mar.centro == pytest.approx(0.005024, abs=1e-9)
    # with March's limits, June's subgroups signal: rule 1 at subgroup 19 and rule 4
    regras = u2.regras(est.medias, mar.centro, mar.sigma_media)
    assert regras[1] == [19] and regras[4]
    # shift B (Unit 1) against June, both with s: the "antes e depois" table
    B = u1.resumir(u1.por_turno(u1.carregar())["B"])
    assert u4.indices(B.media, B.desvio).ppm_acima / est.total.ppm_acima == pytest.approx(180.7, abs=0.1)


def test_the_march_study_with_all_25_subgroups_is_the_unstable_example_of_objective_5():
    sub2 = u2.carregar_subgrupos()
    lim = u2.limites_xbar_r(sub2)
    x = [v for s in sub2 for v in s.valores]
    cpk = u4.indices(lim.centro, lim.sigma).cpk
    ppk = u4.indices(statistics.fmean(x), statistics.stdev(x)).cpk
    assert lim.centro == pytest.approx(25.006272, abs=1e-9) and lim.sigma == pytest.approx(0.010593, abs=1e-6)
    assert statistics.stdev(x) == pytest.approx(0.012535, abs=1e-6)
    assert cpk == pytest.approx(1.3760, abs=1e-4) and ppk == pytest.approx(1.1629, abs=1e-4)
    assert cpk > u4.CPK_CONTRATO > ppk and (len(sub2) - D.U2_SHIFT_FROM + 1) * 5 == 35
    assert all(D.LSL_MM <= v <= D.USL_MM for v in x), "every March shaft is inside the specification"


def test_the_chipped_insert_comes_the_day_after_the_study(sub):
    amostras = u3.carregar_defeitos()
    dias = sorted({s.data_hora[:10] for s in sub})
    do_estudo = [a for a in amostras if a.data in dias]
    assert len(do_estudo) == 2 and amostras[do_estudo[-1].numero] is amostras[D.U3_SPECIAL_SAMPLE - 1]
    assert [a.data for a in do_estudo] == ["2027-06-07", "2027-06-08"] and amostras[D.U3_SPECIAL_SAMPLE - 1].data == "2027-06-09"
    lim_c = u3.limites_c(amostras, excluir=[D.U3_SPECIAL_SAMPLE])
    assert all(a.defeitos <= lim_c.lsc for a in do_estudo)


# --- Numbers of the questions -------------------------------------------------------------------------------


def test_objective_question_numbers(est):
    c, lim = est.dentro, est.lim
    # objective 1: the five options
    assert (c.cp, c.cpk, c.cpl) == pytest.approx((1.4169, 1.2065, 1.6273), abs=1e-4)
    assert (u4.LSE - lim.centro) / (6 * lim.sigma) == pytest.approx(0.6033, abs=1e-4)  # 6 sigma in a one-sided index
    assert (u4.LSE - lim.centro) / (3 * lim.rbar) == pytest.approx(0.5187, abs=1e-4)  # Rbar as sigma
    # objective 2
    assert c.ppm_acima == pytest.approx(147.54, abs=0.01) and 1e6 * u4.rejeitos_centrado(1.0) == pytest.approx(2700, abs=0.5)
    assert 1e6 * (1 - u4.phi((u4.LSE - lim.centro) / lim.rbar)) == pytest.approx(59837.4, abs=0.1)
    # objective 4 is about definitions; objective 5 in the test above


def test_self_study_question_numbers():
    t2, t2c = u4.indices(25.030, 0.010), u4.indices(25.000, 0.010)
    assert (t2.cp, t2.cpu, t2.cpl, t2.cpk) == pytest.approx((1.6667, 0.6667, 2.6667, 0.6667), abs=1e-4)
    assert t2.z_acima == pytest.approx(2.0) and t2.ppm_acima == pytest.approx(22750.13, abs=0.01)
    assert t2c.cpk == pytest.approx(1.6667, abs=1e-4) and t2c.ppm_total == pytest.approx(0.5733, abs=1e-4)
    assert t2c.ppm_total < 1
