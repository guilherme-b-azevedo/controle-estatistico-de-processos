"""Tests for the course spreadsheets.

The workbook stores formulas only, so each test recalculates it and compares
every formula cell with the numbers the unit text gets from ``cep.u1``, ``cep.u2`` and ``cep.u3``:
- always with the ``formulas`` package (pure Python);
- also with LibreOffice when ``soffice`` is installed (skipped otherwise, unless
  ``REQUIRE_SOFFICE`` is set, as in CI).
A test also checks that the committed file in ``planilhas/`` matches the builder.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import statistics
import subprocess
import warnings
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pytest

from cep import datasets as D
from cep import planilhas as P
from cep import u1, u2, u3, u4

TOL = 1e-9
# Functions the workbooks may use: all exist in Excel 2010+ and LibreOffice Calc.
PERMITIDAS = {
    "ABS", "AND", "AVERAGE", "COUNT", "COUNTIF", "COUNTIFS", "IF", "MAX", "MEDIAN", "MIN", "OR", "ROUND",
    "ROUNDDOWN", "SQRT", "SUM", "SUMIF",
    "_xlfn.NORM.S.DIST", "_xlfn.NORM.S.INV", "_xlfn.STDEV.S",
}


# --- Expected values -------------------------------------------------------------------


def esperado_u1() -> dict[tuple[str, str], float]:
    """Every formula cell of the Unit 1 workbook and the value it must compute."""
    linhas = u1.carregar()
    g = u1.por_turno(linhas)
    exp: dict[tuple[str, str], float] = {}

    fora = {r["peca"] for r in u1.fora_da_especificacao(linhas)}
    for i, r in enumerate(linhas, start=2):
        exp[("Dados", f"D{i}")] = int(r["peca"] in fora)
        exp[("Sequência", f"A{i}")] = r["peca"]
        exp[("Sequência", f"B{i}")] = r["diametro_mm"]
        exp[("Sequência", f"C{i}")] = D.LSL_MM
        exp[("Sequência", f"D{i}")] = D.USL_MM

    for col, t in zip("BC", u1.TURNOS):
        r = u1.resumir(g[t])
        z = u1.z(D.USL_MM, r.media, r.desvio)
        valores = [
            r.n, r.media, r.mediana, r.minimo, r.maximo, r.amplitude, r.desvio,
            r.inferior_3s, r.superior_3s, z,
            u1.fracao_acima(D.USL_MM, r.media, r.desvio),
            1 - u1.phi(round(z, 2)),
            u1.fracao_abaixo(D.LSL_MM, r.media, r.desvio),
            sum(not D.LSL_MM <= v <= D.USL_MM for v in g[t]),
        ]
        assert len(valores) == len(P.RESUMO)
        for i, v in enumerate(valores, start=P.RESUMO_PRIMEIRA_LINHA):
            exp[("Resumo", f"{col}{i}")] = v

    ex = u1.passo_a_passo(g["A"][:5])
    for k, (v, d, q) in enumerate(zip(ex.valores, ex.desvios, ex.quadrados)):
        i = 5 + k
        exp[("Exemplo 1", f"A{i}")] = linhas[k]["peca"]
        exp[("Exemplo 1", f"B{i}")] = v
        exp[("Exemplo 1", f"C{i}")] = d * 1000
        exp[("Exemplo 1", f"D{i}")] = q * 1e6
    exp[("Exemplo 1", "D10")] = ex.soma_quadrados * 1e6
    exp[("Exemplo 1", "B12")] = ex.media
    exp[("Exemplo 1", "B13")] = ex.variancia * 1e6
    exp[("Exemplo 1", "B14")] = ex.desvio * 1000
    exp[("Exemplo 1", "B15")] = ex.desvio
    exp[("Exemplo 1", "B16")] = ex.desvio

    classes = P.classes_histograma()
    for col, t in zip("CD", u1.TURNOS):
        for i, (lo, hi) in enumerate(classes, start=2):
            exp[("Histograma", f"{col}{i}")] = sum(lo <= v < hi for v in g[t])
        exp[("Histograma", f"{col}{len(classes) + 2}")] = len(g[t])
    return exp


def esperado_u2(n_fase: int = D.U2_SHIFT_FROM - 1) -> dict[tuple[str, str], object]:
    """Every formula cell of the Unit 2 workbook and the value it must compute.

    ``n_fase`` is the number of subgroups used for the limits (parameter N_FASE1).
    """
    sub, ind = u2.carregar_subgrupos(), u2.carregar_individuais()
    exp: dict[tuple[str, str], object] = {}

    # X-bar/R sheet
    lim = u2.limites_xbar_r(sub[:n_fase])
    xb, rr = [s.media for s in sub], [s.amplitude for s in sub]
    z = u2.escores_z(xb, lim.centro, lim.sigma_media)
    reg = u2.regras(xb, lim.centro, lim.sigma_media)
    f_x, f_r = u2.fora(xb, lim.lic, lim.lsc), u2.fora(rr, lim.lic_r, lim.lsc_r)
    resumo = [n_fase, lim.soma_medias, lim.soma_amplitudes, lim.centro, lim.rbar, lim.sigma, lim.sigma_media,
              lim.lsc, lim.lic, lim.lsc_r, lim.lic_r, len(f_x), len(f_r)]
    for i, v in enumerate(resumo, start=3):
        exp[("Xbarra-R", f"B{i}")] = v
    for k, s in enumerate(sub, start=1):
        i = P.U2_XR_PRIMEIRA + k - 1
        valores = [s.numero, s.data_hora, xb[k - 1], rr[k - 1], lim.centro, lim.lic, lim.lsc, lim.rbar,
                   lim.lic_r, lim.lsc_r, z[k - 1], int(k in f_x), int(k in f_r),
                   int(k in reg[2]), int(k in reg[3]), int(k in reg[4])]
        for col, v in zip("ABCDEFGHIJKLMNOP", valores):
            exp[("Xbarra-R", f"{col}{i}")] = v

    # I-MR sheet
    x = [r["diametro_mm"] for r in ind]
    mr = u2.amplitudes_moveis(x)
    li = u2.limites_imr(x)
    zi = u2.escores_z(x, li.media, li.sigma)
    regi = u2.regras(x, li.media, li.sigma)
    f_i, f_mr = u2.fora(x, li.lic, li.lsc), [j + 1 for j in u2.fora(mr, li.lic_mr, li.lsc_mr)]
    resumo = [li.n, li.soma, li.media, len(mr), li.soma_mr, li.mrbar, li.sigma, li.lsc, li.lic, li.lsc_mr,
              li.lic_mr, len(f_i), len(f_mr)]
    for i, v in enumerate(resumo, start=3):
        exp[("I-MR", f"B{i}")] = v
    for k, r in enumerate(ind, start=1):
        i = P.U2_IMR_PRIMEIRA + k - 1
        valores = {"A": r["lote"], "B": r["data"], "C": x[k - 1], "E": li.media, "F": li.lic, "G": li.lsc,
                   "K": zi[k - 1], "L": int(k in f_i), "N": int(k in regi[2]), "O": int(k in regi[3]),
                   "P": int(k in regi[4]), "Q": int(not D.LSL_MM <= x[k - 1] <= D.USL_MM)}
        if k > 1:
            valores |= {"D": mr[k - 2], "H": li.mrbar, "I": li.lic_mr, "J": li.lsc_mr, "M": int(k in f_mr)}
        for col, v in valores.items():
            exp[("I-MR", f"{col}{i}")] = v
    return exp


def esperado_u3(excluir_p=(), excluir_c=()) -> dict[tuple[str, str], object]:
    """Every formula cell of the Unit 3 workbook and the value it must compute.

    ``excluir_p`` and ``excluir_c`` are the days and samples set to 0 in the "Usar no cálculo" column.
    """
    dias, amostras = u3.carregar_defeituosos(), u3.carregar_defeitos()
    exp: dict[tuple[str, str], object] = {}

    # p chart sheet
    lim = u3.limites_p(dias, excluir_p)
    z = u3.escores_z_p(dias, lim)
    fora = u3.fora_p(dias, lim)
    n_min = min(d.inspecionados for d in dias)
    np_min = n_min * min(lim.pbar, 1 - lim.pbar)
    resumo = [len(lim.usados), lim.total_inspecionados, lim.total_defeituosos, lim.pbar, lim.nbar, np_min,
              int(np_min >= u3.NIST_MINIMO_NP), u3.n_minimo_lic(lim.pbar), len(fora)]
    for i, v in enumerate(resumo, start=3):
        exp[("Gráfico p", f"B{i}")] = v
    for d, l, zi in zip(dias, lim.dias, z):
        i = P.U3_PRIMEIRA + d.numero - 1
        valores = [d.numero, d.data, None, d.inspecionados, d.defeituosos, d.p, lim.pbar, l.sigma, l.lic_bruto,
                   l.lic, l.lsc, zi, int(d.numero in fora)]
        for col, v in zip("ABCDEFGHIJKLM", valores):
            if v is not None:  # column C is the input, not a formula
                exp[("Gráfico p", f"{col}{i}")] = v

    # c chart sheet
    lc = u3.limites_c(amostras, excluir_c)
    zc = u3.escores_z_c(amostras, lc)
    fora_c = u3.fora_c(amostras, lc)
    resumo = [len(lc.usados), lc.total, lc.cbar, lc.sigma, lc.lsc, lc.lic_bruto, lc.lic,
              int(lc.cbar >= u3.NIST_MEDIA_MINIMA_POISSON), len(fora_c)]
    for i, v in enumerate(resumo, start=3):
        exp[("Gráfico c", f"B{i}")] = v
    for a, zi in zip(amostras, zc):
        i = P.U3_PRIMEIRA + a.numero - 1
        valores = [a.numero, a.data, None, a.defeitos, lc.cbar, lc.lic, lc.lsc, zi, int(a.numero in fora_c)]
        for col, v in zip("ABCDEFGHI", valores):
            if v is not None:
                exp[("Gráfico c", f"{col}{i}")] = v
    return exp


def _piso5(x: float) -> float:
    """ROUNDDOWN(x; 5) as the workbook computes it."""
    return math.floor(x * 1e5) / 1e5


def esperado_u4(media: float = P.U4_E_SE_MEDIA_PADRAO, sigma: float = P.U4_E_SE_SIGMA_PADRAO,
                nivel: float = P.U4_NIVEL_PADRAO) -> dict[tuple[str, str], object]:
    """Every formula cell of the Unit 4 workbook and the value it must compute.

    ``media`` and ``sigma`` are the inputs of the "E se" sheet, ``nivel`` the confidence level.
    """
    sub = u4.carregar()
    est = u4.estudo(sub)
    lim, dentro, total = est.lim, est.dentro, est.total
    exp: dict[tuple[str, str], object] = {}

    # stability sheet
    xb, rr = est.medias, est.amplitudes
    z = u2.escores_z(xb, lim.centro, lim.sigma_media)
    reg = est.regras
    sinais_regras = len(reg[2]) + len(reg[3]) + len(reg[4])
    resumo = [len(sub), lim.soma_medias, lim.soma_amplitudes, lim.centro, lim.rbar, lim.sigma, lim.sigma_media, lim.lsc,
              lim.lic, lim.lsc_r, lim.lic_r, len(est.fora_x), len(est.fora_r), sinais_regras,
              int(not est.fora_x and not est.fora_r and sinais_regras == 0)]
    for i, v in enumerate(resumo, start=3):
        exp[("Estabilidade", f"B{i}")] = v
    for k, s in enumerate(sub, start=1):
        i = P.U4_EST_PRIMEIRA + k - 1
        valores = [s.numero, s.data_hora, xb[k - 1], rr[k - 1], lim.centro, lim.lic, lim.lsc, lim.rbar, lim.lic_r,
                   lim.lsc_r, z[k - 1], int(k in est.fora_x), int(k in est.fora_r), int(k in reg[2]), int(k in reg[3]),
                   int(k in reg[4])]
        for col, v in zip("ABCDEFGHIJKLMNOP", valores):
            exp[("Estabilidade", f"{col}{i}")] = v

    # capacity sheet
    zn = statistics.NormalDist().inv_cdf((1 + nivel) / 2)
    meia = zn * math.sqrt(1 / (9 * est.n) + dentro.cpk**2 / (2 * (est.n - 1)))
    cap = {
        5: exp[("Estabilidade", "B17")], 6: est.n, 7: lim.centro, 8: lim.rbar, 9: lim.sigma, 10: est.s,
        13: dentro.cp, 14: dentro.cpu, 15: dentro.cpl, 16: dentro.cpk, 17: dentro.k, 18: dentro.cp * (1 - dentro.k),
        19: dentro.fracao_usada,
        22: dentro.z_acima, 23: dentro.z_abaixo, 24: dentro.ppm_acima, 25: dentro.ppm_abaixo, 26: dentro.ppm_total,
        27: est.n * dentro.ppm_total / 1e6, 28: len(est.fora_espec),
        31: total.cp, 32: total.cpu, 33: total.cpl, 34: total.cpk, 35: total.ppm_acima, 36: total.ppm_abaixo,
        39: zn, 40: meia, 41: dentro.cpk - meia, 42: dentro.cpk + meia,
        45: int(dentro.cp >= u4.CPK_CONTRATO), 46: int(dentro.cpk >= u4.CPK_CONTRATO),
        47: int(dentro.cpk - meia <= u4.CPK_CONTRATO <= dentro.cpk + meia),
        48: _piso5(u4.sigma_para_cpk(lim.centro, u4.CPK_CONTRATO)),
    }
    assert set(cap) == {i for i, (_, f, _) in P.U4_CAP_LINHAS.items() if f is not None}
    for i, v in cap.items():
        exp[("Capacidade", f"B{i}")] = v

    # "E se" sheet
    ind = u4.indices(media, sigma)
    se = {6: ind.cp, 7: ind.cpu, 8: ind.cpl, 9: ind.cpk, 10: ind.z_acima, 11: ind.z_abaixo, 12: ind.ppm_acima,
          13: ind.ppm_abaixo, 14: ind.ppm_total, 15: ind.fracao_usada, 16: _piso5(u4.sigma_para_cpk(media, u4.CPK_CONTRATO)),
          17: int(ind.cpk >= u4.CPK_CONTRATO)}
    for i, v in se.items():
        exp[("E se", f"B{i}")] = v
    return exp


def celulas_com_formula(path: Path) -> set[tuple[str, str]]:
    wb = openpyxl.load_workbook(path)
    return {
        (ws.title, c.coordinate)
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    }


def conferir(calculado: dict[tuple[str, str], object], exp: dict[tuple[str, str], object]) -> None:
    erros = []
    for chave, v in exp.items():
        got = calculado.get(chave)
        if isinstance(v, str):
            ok = got == v
        else:
            ok = isinstance(got, (int, float)) and abs(float(got) - v) <= TOL * max(1.0, abs(v))
        if not ok:
            erros.append(f"{chave}: got {got!r}, expected {v!r}")
    assert not erros, "\n".join(erros[:20])


# --- Fixtures ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def arquivo_u1(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("planilhas") / P.U1_ARQUIVO
    P.planilha_u1().save(path)
    return path


@pytest.fixture(scope="module")
def arquivo_u2(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("planilhas") / P.U2_ARQUIVO
    P.planilha_u2().save(path)
    return path


def arquivo_u2_com_fase_completa(tmp_path: Path) -> Path:
    """The Unit 2 workbook with every subgroup used for the limits (N_FASE1 = 25), as the text suggests."""
    wb = P.planilha_u2()
    (titulo, ref), = wb.defined_names["N_FASE1"].destinations
    wb[titulo][ref.replace("$", "")].value = D.U2_SUBGROUPS
    path = tmp_path / P.U2_ARQUIVO
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def arquivo_u3(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("planilhas") / P.U3_ARQUIVO
    P.planilha_u3().save(path)
    return path


def arquivo_u3_sem_causas_especiais(tmp_path: Path) -> Path:
    """The Unit 3 workbook with day 14 and sample 23 set to 0 in "Usar no cálculo", as the text suggests."""
    wb = P.planilha_u3()
    wb["Gráfico p"][f"C{P.U3_PRIMEIRA + D.U3_SPECIAL_DAY - 1}"].value = 0
    wb["Gráfico c"][f"C{P.U3_PRIMEIRA + D.U3_SPECIAL_SAMPLE - 1}"].value = 0
    path = tmp_path / P.U3_ARQUIVO
    wb.save(path)
    return path


@pytest.fixture(scope="module")
def arquivo_u4(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("planilhas") / P.U4_ARQUIVO
    P.planilha_u4().save(path)
    return path


def arquivo_u4_com_entradas(tmp_path: Path, media: float, sigma: float | None = None, nivel: float | None = None) -> Path:
    """The Unit 4 workbook with other values in the yellow inputs: the mean (and sigma) of "E se", the confidence level."""
    wb = P.planilha_u4()
    wb["E se"][f"B{P.U4_E_SE_MEDIA}"].value = media
    if sigma is not None:
        wb["E se"][f"B{P.U4_E_SE_SIGMA}"].value = sigma
    if nivel is not None:
        (titulo, ref), = wb.defined_names["NIVEL"].destinations
        wb[titulo][ref.replace("$", "")].value = nivel
    path = tmp_path / P.U4_ARQUIVO
    wb.save(path)
    return path


# --- Structure --------------------------------------------------------------------------


def test_every_formula_cell_has_an_expected_value(arquivo_u1):
    assert celulas_com_formula(arquivo_u1) == set(esperado_u1())


def test_every_formula_cell_of_unit_2_has_an_expected_value(arquivo_u2):
    assert celulas_com_formula(arquivo_u2) == set(esperado_u2())


def test_sheets_names_and_parameters(arquivo_u1):
    wb = openpyxl.load_workbook(arquivo_u1)
    assert wb.sheetnames == ["Leia-me", "Parâmetros", "Dados", "Resumo", "Exemplo 1", "Histograma", "Sequência"]
    for nome, valor in (("NOMINAL", D.NOMINAL_MM), ("LIE", D.LSL_MM), ("LSE", D.USL_MM)):
        (titulo, ref), = wb.defined_names[nome].destinations
        assert wb[titulo][ref.replace("$", "")].value == valor
    dados = wb["Dados"]
    linhas = u1.carregar()
    assert dados.max_row >= len(linhas) + 1
    for i, r in enumerate(linhas, start=2):
        assert (dados[f"A{i}"].value, dados[f"B{i}"].value, dados[f"C{i}"].value) == (
            r["peca"], r["turno"], r["diametro_mm"])
    leia = "\n".join(str(c.value) for c in wb["Leia-me"]["A"] if c.value)
    assert P.CREDITO in leia and "CC BY 4.0" in leia
    assert len(wb["Histograma"]._charts) == 2 and len(wb["Sequência"]._charts) == 1


def test_unit_2_sheets_parameters_and_data(arquivo_u2):
    wb = openpyxl.load_workbook(arquivo_u2)
    assert wb.sheetnames == ["Leia-me", "Parâmetros", "Dados", "Xbarra-R", "I-MR"]
    esperado = {"NOMINAL": D.NOMINAL_MM, "LIE": D.LSL_MM, "LSE": D.USL_MM, "N_FASE1": D.U2_SHIFT_FROM - 1,
                "K_A2": u2.A2, "K_D3": u2.D3, "K_D4": u2.D4, "K_D2": u2.D2, "K_D2MR": u2.D2_MR,
                "K_D3MR": u2.D3_MR, "K_E2": u2.E2, "K_D4MR": u2.D4_MR}
    assert set(wb.defined_names) == set(esperado)
    for nome, valor in esperado.items():
        (titulo, ref), = wb.defined_names[nome].destinations
        assert wb[titulo][ref.replace("$", "")].value == valor, nome
    dados = wb["Dados"]
    for i, s in enumerate(u2.carregar_subgrupos(), start=2):
        assert (dados[f"A{i}"].value, dados[f"B{i}"].value) == (s.numero, s.data_hora)
        assert tuple(dados.cell(i, 3 + j).value for j in range(D.U2_SUBGROUP_SIZE)) == s.valores
    for i, r in enumerate(u2.carregar_individuais(), start=2):
        assert (dados[f"I{i}"].value, dados[f"J{i}"].value, dados[f"K{i}"].value) == (
            r["lote"], r["data"], r["diametro_mm"])
    leia = "\n".join(str(c.value) for c in wb["Leia-me"]["A"] if c.value)
    assert P.CREDITO in leia and "CC BY 4.0" in leia
    assert len(wb["Xbarra-R"]._charts) == 2 and len(wb["I-MR"]._charts) == 2


def test_unit_2_phase_parameter_is_a_validated_input(arquivo_u2):
    ws = openpyxl.load_workbook(arquivo_u2)["Parâmetros"]
    (validacao,) = ws.data_validations.dataValidation
    assert validacao.type == "whole" and (validacao.formula1, validacao.formula2) == ("2", str(D.U2_SUBGROUPS))
    assert ws["B5"].value == D.U2_SHIFT_FROM - 1 and ws["B5"].fill.fgColor.rgb.endswith("FFF2CC")


def test_every_formula_cell_of_unit_3_has_an_expected_value(arquivo_u3):
    assert celulas_com_formula(arquivo_u3) == set(esperado_u3())


def test_unit_3_sheets_parameters_and_data(arquivo_u3):
    wb = openpyxl.load_workbook(arquivo_u3)
    assert wb.sheetnames == ["Leia-me", "Parâmetros", "Dados", "Gráfico p", "Gráfico c"]
    esperado = {"K_SIGMA": u3.K_SIGMA, "MEDIA_MIN_POISSON": u3.NIST_MEDIA_MINIMA_POISSON, "NP_MIN": u3.NIST_MINIMO_NP}
    assert set(wb.defined_names) == set(esperado)
    for nome, valor in esperado.items():
        (titulo, ref), = wb.defined_names[nome].destinations
        assert wb[titulo][ref.replace("$", "")].value == valor, nome
    dados = wb["Dados"]
    for i, d in enumerate(u3.carregar_defeituosos(), start=2):
        assert tuple(dados.cell(i, j).value for j in range(1, 5)) == (d.numero, d.data, d.inspecionados, d.defeituosos)
    for i, a in enumerate(u3.carregar_defeitos(), start=2):
        assert tuple(dados.cell(i, j).value for j in range(6, 9)) == (a.numero, a.data, a.defeitos)
    leia = "\n".join(str(c.value) for c in wb["Leia-me"]["A"] if c.value)
    assert P.CREDITO in leia and "CC BY 4.0" in leia
    assert len(wb["Gráfico p"]._charts) == 1 and len(wb["Gráfico c"]._charts) == 1


def test_unit_3_use_columns_are_validated_yellow_inputs(arquivo_u3):
    wb = openpyxl.load_workbook(arquivo_u3)
    for nome, n in (("Gráfico p", D.U3_DAYS), ("Gráfico c", D.U3_SAMPLES)):
        ws = wb[nome]
        (validacao,) = ws.data_validations.dataValidation
        assert validacao.type == "whole" and (validacao.formula1, validacao.formula2) == ("0", "1")
        assert str(validacao.sqref) == f"C{P.U3_PRIMEIRA}:C{P.U3_PRIMEIRA + n - 1}"
        for i in range(P.U3_PRIMEIRA, P.U3_PRIMEIRA + n):
            assert ws[f"C{i}"].value == 1 and ws[f"C{i}"].fill.fgColor.rgb.endswith("FFF2CC")


def _formulas_portateis(path):
    with zipfile.ZipFile(path) as z:
        assert not any("vba" in n.lower() for n in z.namelist())
    wb = openpyxl.load_workbook(path)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    usadas = set(re.findall(r"([A-Za-z_][A-Za-z0-9_.]*)\(", c.value))
                    assert usadas <= PERMITIDAS, f"{ws.title}!{c.coordinate}: {usadas - PERMITIDAS}"
                assert not isinstance(c.value, openpyxl.worksheet.formula.ArrayFormula)


def test_portable_formulas_and_no_macros(arquivo_u1):
    _formulas_portateis(arquivo_u1)


def test_unit_2_portable_formulas_and_no_macros(arquivo_u2):
    _formulas_portateis(arquivo_u2)


def test_unit_3_portable_formulas_and_no_macros(arquivo_u3):
    _formulas_portateis(arquivo_u3)


def test_unit_3_constants_are_not_typed_inside_formulas(arquivo_u3):
    """The width of the limits and the minimums live in the Parâmetros sheet (K_SIGMA, MEDIA_MIN_POISSON, NP_MIN)."""
    wb = openpyxl.load_workbook(arquivo_u3)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    soltos = re.findall(r"(?<![A-Za-z$\d.!])\d+(?:\.\d+)?(?![\d.A-Za-z(])", c.value)
                    assert not set(soltos) & {"3", "5", "9"}, f"{ws.title}!{c.coordinate}: {soltos}"


def test_unit_2_constants_are_not_typed_inside_formulas(arquivo_u2):
    """Constants live in the Parâmetros sheet (named cells), so a formula never carries a typed A2, D4, ..."""
    wb = openpyxl.load_workbook(arquivo_u2)
    proibidos = {str(v) for v in (u2.A2, u2.D4, u2.D2, u2.D2_MR, u2.E2, u2.D4_MR)}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    assert not proibidos & set(re.findall(r"\d+\.\d+", c.value)), f"{ws.title}!{c.coordinate}"


def _confere_arquivo_salvo(nome, novo_path):
    novo = openpyxl.load_workbook(novo_path)
    salvo = openpyxl.load_workbook(P.PLANILHAS_DIR / nome)
    assert salvo.sheetnames == novo.sheetnames
    assert set(salvo.defined_names) == set(novo.defined_names)
    for a, b in zip(salvo.worksheets, novo.worksheets):
        assert [[(c.value, c.number_format) for c in r] for r in a.iter_rows()] == [
            [(c.value, c.number_format) for c in r] for r in b.iter_rows()
        ], a.title


def test_committed_file_matches_builder(arquivo_u1):
    """Run ``uv run gerar-planilhas`` and commit the result if this fails."""
    _confere_arquivo_salvo(P.U1_ARQUIVO, arquivo_u1)


def test_committed_file_of_unit_2_matches_builder(arquivo_u2):
    """Run ``uv run gerar-planilhas`` and commit the result if this fails."""
    _confere_arquivo_salvo(P.U2_ARQUIVO, arquivo_u2)


def test_committed_file_of_unit_3_matches_builder(arquivo_u3):
    """Run ``uv run gerar-planilhas`` and commit the result if this fails."""
    _confere_arquivo_salvo(P.U3_ARQUIVO, arquivo_u3)


# --- Recalculation ----------------------------------------------------------------------


def _recalcular_com_formulas(path: Path) -> dict[tuple[str, str], object]:
    formulas = pytest.importorskip("formulas")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sol = formulas.ExcelModel().loads(str(path)).finish().calculate()
    calculado = {}
    padrao = re.compile(r"^'\[[^\]]+\](.+)'!([A-Z]+[0-9]+)$")
    titulos = {t.upper(): t for t in openpyxl.load_workbook(path).sheetnames}
    for chave, v in sol.items():
        m = padrao.match(chave)
        if m and m.group(1) in titulos:
            valor = np.asarray(getattr(v, "value", v)).ravel()[0]
            calculado[(titulos[m.group(1)], m.group(2))] = valor.item() if hasattr(valor, "item") else valor
    return calculado


def test_recalculated_with_formulas_matches_cep_u1(arquivo_u1):
    conferir(_recalcular_com_formulas(arquivo_u1), esperado_u1())


def test_recalculated_with_formulas_matches_cep_u2(arquivo_u2):
    conferir(_recalcular_com_formulas(arquivo_u2), esperado_u2())


def test_unit_2_with_all_subgroups_in_phase_1_recalculated_with_formulas(tmp_path):
    conferir(_recalcular_com_formulas(arquivo_u2_com_fase_completa(tmp_path)), esperado_u2(D.U2_SUBGROUPS))


def _soffice() -> str | None:
    """LibreOffice executable: $SOFFICE, then the PATH, then the default install folders."""
    if os.environ.get("SOFFICE"):
        return os.environ["SOFFICE"]
    for nome in ("soffice", "libreoffice"):
        if path := shutil.which(nome):
            return path
    for path in (Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
                 Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")):
        if path.exists():
            return str(path)
    return None


def _recalcular_com_libreoffice(arquivo: Path, tmp_path: Path) -> dict[tuple[str, str], object]:
    soffice = _soffice()
    if soffice is None:
        if os.environ.get("REQUIRE_SOFFICE"):
            pytest.fail("REQUIRE_SOFFICE is set but LibreOffice (soffice) was not found")
        pytest.skip("LibreOffice (soffice) not installed")
    perfil = (tmp_path / "perfil").as_uri()
    saida = tmp_path / "recalculado"
    subprocess.run(
        [soffice, f"-env:UserInstallation={perfil}", "--headless", "--norestore",
         "--convert-to", "xlsx", "--outdir", str(saida), str(arquivo)],
        check=True, capture_output=True, timeout=180,
    )
    wb = openpyxl.load_workbook(saida / arquivo.name, data_only=True)
    return {(ws.title, c.coordinate): c.value for ws in wb.worksheets for row in ws.iter_rows() for c in row}


def test_recalculated_with_libreoffice_matches_cep_u1(arquivo_u1, tmp_path):
    conferir(_recalcular_com_libreoffice(arquivo_u1, tmp_path), esperado_u1())


def test_recalculated_with_libreoffice_matches_cep_u2(arquivo_u2, tmp_path):
    conferir(_recalcular_com_libreoffice(arquivo_u2, tmp_path), esperado_u2())


def test_unit_2_with_all_subgroups_in_phase_1_recalculated_with_libreoffice(tmp_path):
    arquivo = arquivo_u2_com_fase_completa(tmp_path)
    conferir(_recalcular_com_libreoffice(arquivo, tmp_path / "lo"), esperado_u2(D.U2_SUBGROUPS))


def test_recalculated_with_formulas_matches_cep_u3(arquivo_u3):
    conferir(_recalcular_com_formulas(arquivo_u3), esperado_u3())


def test_unit_3_without_the_special_causes_recalculated_with_formulas(tmp_path):
    arquivo = arquivo_u3_sem_causas_especiais(tmp_path)
    conferir(_recalcular_com_formulas(arquivo), esperado_u3([D.U3_SPECIAL_DAY], [D.U3_SPECIAL_SAMPLE]))


def test_recalculated_with_libreoffice_matches_cep_u3(arquivo_u3, tmp_path):
    conferir(_recalcular_com_libreoffice(arquivo_u3, tmp_path), esperado_u3())


def test_unit_3_without_the_special_causes_recalculated_with_libreoffice(tmp_path):
    arquivo = arquivo_u3_sem_causas_especiais(tmp_path)
    conferir(_recalcular_com_libreoffice(arquivo, tmp_path / "lo"),
             esperado_u3([D.U3_SPECIAL_DAY], [D.U3_SPECIAL_SAMPLE]))


def test_unit_3_readme_lists_exactly_the_functions_the_formulas_use(arquivo_u3):
    wb = openpyxl.load_workbook(arquivo_u3)
    usadas = set()
    for ws in wb:
        for linha in ws.iter_rows():
            for c in linha:
                if isinstance(c.value, str) and c.value.startswith("="):
                    usadas |= set(re.findall(r"([A-Z]+)\(", c.value))
    pt = {"SUM": "SOMA", "SUMIF": "SOMASE", "SQRT": "RAIZ", "MAX": "MÁXIMO", "MIN": "MÍNIMO", "IF": "SE", "OR": "OU", "AND": "E"}
    texto = next(c.value for linha in wb["Leia-me"].iter_rows() for c in linha
                 if isinstance(c.value, str) and "os nomes em português:" in c.value)
    lista = texto.split("os nomes em português:")[1].strip().rstrip(".")
    citadas = set(re.split(r", | e ", lista))
    assert citadas == {pt[f] for f in usadas}, (citadas, usadas)


# --- Unit 4 ------------------------------------------------------------------------------------


def test_every_formula_cell_of_unit_4_has_an_expected_value(arquivo_u4):
    assert celulas_com_formula(arquivo_u4) == set(esperado_u4())


def test_unit_4_sheets_parameters_and_data(arquivo_u4):
    wb = openpyxl.load_workbook(arquivo_u4)
    assert wb.sheetnames == ["Leia-me", "Parâmetros", "Dados", "Estabilidade", "Capacidade", "E se"]
    esperado = {"NOMINAL": D.NOMINAL_MM, "LIE": D.LSL_MM, "LSE": D.USL_MM, "CPK_CONTRATO": u4.CPK_CONTRATO,
                "NIVEL": 0.95, "K_A2": u2.A2, "K_D3": u2.D3, "K_D4": u2.D4, "K_D2": u2.D2}
    assert set(wb.defined_names) == set(esperado)
    amarelas = {"NOMINAL", "LIE", "LSE", "CPK_CONTRATO", "NIVEL"}
    for nome, valor in esperado.items():
        (titulo, ref), = wb.defined_names[nome].destinations
        celula = wb[titulo][ref.replace("$", "")]
        assert celula.value == valor, nome
        assert celula.fill.fgColor.rgb.endswith("FFF2CC") == (nome in amarelas), nome
    dados = wb["Dados"]
    for i, s in enumerate(u4.carregar(), start=2):
        assert (dados[f"A{i}"].value, dados[f"B{i}"].value) == (s.numero, s.data_hora)
        assert tuple(dados.cell(i, 3 + j).value for j in range(D.U4_SUBGROUP_SIZE)) == s.valores
    leia = "\n".join(str(c.value) for c in wb["Leia-me"]["A"] if c.value)
    assert P.CREDITO in leia and "CC BY 4.0" in leia and "dados/u4_capacidade.csv" in leia
    assert len(wb["Estabilidade"]._charts) == 2


def test_unit_4_inputs_are_validated_and_the_e_se_defaults_are_the_studys(arquivo_u4):
    wb = openpyxl.load_workbook(arquivo_u4)
    (validacao,) = wb["Parâmetros"].data_validations.dataValidation
    assert validacao.type == "decimal" and (validacao.formula1, validacao.formula2) == ("0.5", "0.999")
    (validacao,) = wb["E se"].data_validations.dataValidation
    assert validacao.type == "decimal" and validacao.operator == "greaterThan" and str(validacao.sqref) == "B4"
    est = u4.estudo(u4.carregar())
    assert P.U4_E_SE_MEDIA_PADRAO == round(est.lim.centro, 4) and P.U4_E_SE_SIGMA_PADRAO == round(est.lim.sigma, 5)
    for linha in (P.U4_E_SE_MEDIA, P.U4_E_SE_SIGMA):
        assert wb["E se"][f"B{linha}"].fill.fgColor.rgb.endswith("FFF2CC")


def test_unit_4_portable_formulas_and_no_macros(arquivo_u4):
    _formulas_portateis(arquivo_u4)


def test_unit_4_constants_are_not_typed_inside_formulas(arquivo_u4):
    """The table factors, the contract's Cpk, the confidence level and the specification live in named cells."""
    wb = openpyxl.load_workbook(arquivo_u4)
    proibidos = {str(v) for v in (u2.A2, u2.D4, u2.D2, u4.CPK_CONTRATO, 0.95, D.LSL_MM, D.USL_MM, D.NOMINAL_MM)}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    assert not proibidos & set(re.findall(r"\d+\.\d+", c.value)), f"{ws.title}!{c.coordinate}"


def test_committed_file_of_unit_4_matches_builder(arquivo_u4):
    """Run ``uv run gerar-planilhas`` and commit the result if this fails."""
    _confere_arquivo_salvo(P.U4_ARQUIVO, arquivo_u4)


def test_recalculated_with_formulas_matches_cep_u4(arquivo_u4):
    conferir(_recalcular_com_formulas(arquivo_u4), esperado_u4())


def test_unit_4_e_se_centred_and_other_level_recalculated_with_formulas(tmp_path):
    """As the text suggests: 25,000 in the mean makes Cpk equal Cp; another confidence level moves the interval."""
    arquivo = arquivo_u4_com_entradas(tmp_path, D.NOMINAL_MM, nivel=0.90)
    calculado = _recalcular_com_formulas(arquivo)
    conferir(calculado, esperado_u4(D.NOMINAL_MM, nivel=0.90))
    assert calculado[("E se", "B9")] == pytest.approx(calculado[("E se", "B6")])


def test_recalculated_with_libreoffice_matches_cep_u4(arquivo_u4, tmp_path):
    conferir(_recalcular_com_libreoffice(arquivo_u4, tmp_path), esperado_u4())


def test_unit_4_e_se_centred_and_other_level_recalculated_with_libreoffice(tmp_path):
    arquivo = arquivo_u4_com_entradas(tmp_path, D.NOMINAL_MM, nivel=0.90)
    calculado = _recalcular_com_libreoffice(arquivo, tmp_path / "lo")
    conferir(calculado, esperado_u4(D.NOMINAL_MM, nivel=0.90))
    assert calculado[("E se", "B9")] == pytest.approx(calculado[("E se", "B6")])


def test_unit_4_the_e_se_sigma_for_the_contract_gives_exactly_the_contract_cpk(tmp_path):
    """Typing the sigma the sheet suggests (Example 4b) brings the Cpk to the contract value."""
    exato = u4.sigma_para_cpk(P.U4_E_SE_MEDIA_PADRAO, u4.CPK_CONTRATO)
    arquivo = arquivo_u4_com_entradas(tmp_path, P.U4_E_SE_MEDIA_PADRAO, sigma=exato)
    sugerido = _recalcular_com_formulas(arquivo)[("E se", "B16")]
    # the suggested value is shown with 5 decimals and rounded down, so that what is shown meets the contract
    assert sugerido == pytest.approx(0.01067) and exato - 1e-5 < sugerido <= exato
    arquivo = arquivo_u4_com_entradas(tmp_path, P.U4_E_SE_MEDIA_PADRAO, sigma=float(f"{sugerido:.5f}"))
    calculado = _recalcular_com_formulas(arquivo)
    assert calculado[("E se", "B9")] == pytest.approx(1.3308, abs=5e-5)
    assert calculado[("E se", "B9")] >= u4.CPK_CONTRATO and calculado[("E se", "B17")] == 1
    assert f"{calculado[('E se', 'B9')]:.2f}" == "1.33"


def test_unit_4_readme_lists_exactly_the_functions_the_formulas_use(arquivo_u4):
    wb = openpyxl.load_workbook(arquivo_u4)
    usadas = set()
    for ws in wb:
        for linha in ws.iter_rows():
            for c in linha:
                if isinstance(c.value, str) and c.value.startswith("="):
                    usadas |= set(re.findall(r"([A-Za-z_][A-Za-z0-9_.]*)\(", c.value))
    pt = {"SUM": "SOMA", "AVERAGE": "MÉDIA", "MAX": "MÁXIMO", "MIN": "MÍNIMO", "ABS": "ABS", "SQRT": "RAIZ", "IF": "SE",
          "OR": "OU", "AND": "E", "COUNT": "CONT.NÚM", "COUNTIF": "CONT.SE", "_xlfn.STDEV.S": "DESVPAD.A",
          "_xlfn.NORM.S.DIST": "DIST.NORMP.N", "_xlfn.NORM.S.INV": "INV.NORMP.N", "ROUNDDOWN": "ARREDONDAR.PARA.BAIXO"}
    texto = next(c.value for linha in wb["Leia-me"].iter_rows() for c in linha
                 if isinstance(c.value, str) and "os nomes em português:" in c.value)
    lista = texto.split("os nomes em português:")[1].strip().rstrip(".")
    citadas = set(re.split(r", | e ", lista))
    assert citadas == {pt[f] for f in usadas}, (citadas, usadas)
