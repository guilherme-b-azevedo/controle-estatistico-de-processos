"""Rounded values shown in Unit 1 agree with what a reader recomputes from them.

The text prints values computed from unrounded data. These tests check that a
student who repeats a calculation with the values as printed gets the same
result, at the precision the text shows.
"""

from statistics import NormalDist

from cep import datasets as D
from cep import u1
from cep.fmt import br

G = u1.por_turno(u1.carregar())
A, B = u1.resumir(G["A"]), u1.resumir(G["B"])
NOM, LSE = D.NOMINAL_MM, D.USL_MM
TOL = LSE - NOM


def test_example_3_z_from_printed_mean_and_s():
    # the mean is shown with 5 decimals (it is a rounding tie at 4)
    media, desvio = round(B.media, 5), round(B.desvio, 5)
    assert br((LSE - media) / desvio, 2) == br(u1.z(LSE, B.media, B.desvio), 2)


def test_q3_key_centred_limits_agree_with_printed_s():
    desvio = round(B.desvio, 5)
    for sinal in (-1, 1):
        exato = NOM + sinal * 3 * B.desvio
        refeito = NOM + sinal * 3 * desvio
        assert br(exato, 4) == br(refeito, 4)


def test_upper_natural_limit_of_shift_b_needs_unrounded_inputs():
    # The text says the limits use the unrounded mean and s: with the values of
    # Table 1.2 (mean to 3 decimals, s to 4), the last digit changes.
    exato = br(B.superior_3s, 3)
    refeito = br(round(B.media, 3) + 3 * round(B.desvio, 4), 3)
    assert refeito != exato


def test_explore_2_offset_before_one_in_a_thousand_out():
    sigma = round(A.desvio, 3)  # the value the text tells the reader to set
    z = NormalDist().inv_cdf(0.999)
    desloc = TOL - z * sigma
    assert br(desloc, 3) == "0,019"
    # with that offset, the expected fraction out is 0.1% (the far limit adds nothing)
    fora = u1.fracao_acima(LSE, NOM + desloc, sigma) + u1.fracao_abaixo(D.LSL_MM, NOM + desloc, sigma)
    assert abs(fora - 0.001) < 1e-9
