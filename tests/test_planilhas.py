"""Tests for the course spreadsheets.

The workbook stores formulas only, so each test recalculates it and compares
every formula cell with the numbers the unit text gets from ``cep.u1``:
- always with the ``formulas`` package (pure Python);
- also with LibreOffice when ``soffice`` is installed (skipped otherwise, unless
  ``REQUIRE_SOFFICE`` is set, as in CI).
A test also checks that the committed file in ``planilhas/`` matches the builder.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import warnings
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pytest

from cep import datasets as D
from cep import planilhas as P
from cep import u1

TOL = 1e-9
# Functions the workbooks may use: all exist in Excel 2010+ and LibreOffice Calc.
PERMITIDAS = {
    "AVERAGE", "COUNT", "COUNTIFS", "IF", "MAX", "MEDIAN", "MIN", "OR", "ROUND", "SQRT", "SUM",
    "_xlfn.NORM.S.DIST", "_xlfn.STDEV.S",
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


def celulas_com_formula(path: Path) -> set[tuple[str, str]]:
    wb = openpyxl.load_workbook(path)
    return {
        (ws.title, c.coordinate)
        for ws in wb.worksheets
        for row in ws.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    }


def conferir(calculado: dict[tuple[str, str], object], exp: dict[tuple[str, str], float]) -> None:
    erros = []
    for chave, v in exp.items():
        got = calculado.get(chave)
        if not isinstance(got, (int, float)) or abs(float(got) - v) > TOL * max(1.0, abs(v)):
            erros.append(f"{chave}: got {got!r}, expected {v!r}")
    assert not erros, "\n".join(erros[:20])


# --- Fixtures ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def arquivo_u1(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("planilhas") / P.U1_ARQUIVO
    P.planilha_u1().save(path)
    return path


# --- Structure --------------------------------------------------------------------------


def test_every_formula_cell_has_an_expected_value(arquivo_u1):
    assert celulas_com_formula(arquivo_u1) == set(esperado_u1())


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


def test_portable_formulas_and_no_macros(arquivo_u1):
    with zipfile.ZipFile(arquivo_u1) as z:
        assert not any("vba" in n.lower() for n in z.namelist())
    wb = openpyxl.load_workbook(arquivo_u1)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    usadas = set(re.findall(r"([A-Za-z_][A-Za-z0-9_.]*)\(", c.value))
                    assert usadas <= PERMITIDAS, f"{ws.title}!{c.coordinate}: {usadas - PERMITIDAS}"
                assert not isinstance(c.value, openpyxl.worksheet.formula.ArrayFormula)


def test_committed_file_matches_builder(arquivo_u1):
    """Run ``uv run gerar-planilhas`` and commit the result if this fails."""
    novo = openpyxl.load_workbook(arquivo_u1)
    salvo = openpyxl.load_workbook(P.PLANILHAS_DIR / P.U1_ARQUIVO)
    assert salvo.sheetnames == novo.sheetnames
    assert set(salvo.defined_names) == set(novo.defined_names)
    for a, b in zip(salvo.worksheets, novo.worksheets):
        assert [[(c.value, c.number_format) for c in r] for r in a.iter_rows()] == [
            [(c.value, c.number_format) for c in r] for r in b.iter_rows()
        ], a.title


# --- Recalculation ----------------------------------------------------------------------


def test_recalculated_with_formulas_matches_cep_u1(arquivo_u1):
    formulas = pytest.importorskip("formulas")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sol = formulas.ExcelModel().loads(str(arquivo_u1)).finish().calculate()
    calculado = {}
    padrao = re.compile(r"^'\[[^\]]+\](.+)'!([A-Z]+[0-9]+)$")
    titulos = {t.upper(): t for t in openpyxl.load_workbook(arquivo_u1).sheetnames}
    for chave, v in sol.items():
        m = padrao.match(chave)
        if m and m.group(1) in titulos:
            valor = np.asarray(getattr(v, "value", v)).ravel()[0]
            calculado[(titulos[m.group(1)], m.group(2))] = valor.item() if hasattr(valor, "item") else valor
    conferir(calculado, esperado_u1())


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


def test_recalculated_with_libreoffice_matches_cep_u1(arquivo_u1, tmp_path):
    soffice = _soffice()
    if soffice is None:
        if os.environ.get("REQUIRE_SOFFICE"):
            pytest.fail("REQUIRE_SOFFICE is set but LibreOffice (soffice) was not found")
        pytest.skip("LibreOffice (soffice) not installed")
    perfil = (tmp_path / "perfil").as_uri()
    saida = tmp_path / "recalculado"
    subprocess.run(
        [soffice, f"-env:UserInstallation={perfil}", "--headless", "--norestore",
         "--convert-to", "xlsx", "--outdir", str(saida), str(arquivo_u1)],
        check=True, capture_output=True, timeout=180,
    )
    wb = openpyxl.load_workbook(saida / P.U1_ARQUIVO, data_only=True)
    calculado = {(ws, ref): wb[ws][ref].value for ws, ref in esperado_u1()}
    conferir(calculado, esperado_u1())
