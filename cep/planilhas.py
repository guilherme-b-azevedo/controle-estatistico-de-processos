"""Spreadsheets for the course units, built with openpyxl.

Run ``uv run gerar-planilhas`` to (re)write the files in ``planilhas/``.

Every number a student sees in a spreadsheet is a formula over the data sheet,
so the workbook recalculates when they change a value. Rules that keep the
files portable between Excel and LibreOffice Calc, in any language:

- no macros and no array or dynamic-array formulas;
- function names in English, with the ``_xlfn.`` prefix for post-2007
  functions (Excel then shows them in the user's language, e.g. DESVPAD.A);
- number formats use the standard codes (``0.000``), which each program shows
  with the user's decimal separator (``25,000`` in a Brazilian setup).

openpyxl stores formulas without cached results; Excel and LibreOffice compute
them when the file is opened. ``tests/test_planilhas.py`` recalculates them and
compares every result with ``cep.u1``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.workbook.defined_name import DefinedName

from cep import datasets as D
from cep import u1
from cep.fmt import br

PLANILHAS_DIR = Path(__file__).resolve().parent.parent / "planilhas"
U1_ARQUIVO = "u1_variacao.xlsx"

CREDITO = "Curadoria e revisão técnica: Guilherme B. Azevedo · conteúdo produzido com apoio de IA"
CURSO_URL = "https://guilherme-b-azevedo.github.io/controle-estatistico-de-processos/"
LICENCA = "Texto e planilha: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.pt-br)"

# Number formats: standard codes, shown with the reader's own decimal separator.
MM = "0.000"
MM4 = "0.0000"
UM = "0"
UM1 = "0.0"
Z = "0.00"
PCT2 = "0.00%"
PCT3 = "0.000%"
INT = "0"

NEGRITO = Font(bold=True)
TITULO = Font(bold=True, size=14)
CABECALHO_FILL = PatternFill("solid", fgColor="DDEBF7")
ENTRADA_FILL = PatternFill("solid", fgColor="FFF2CC")

# Histogram classes: same edges as the unit's figure (cep.figuras.histogramas).
HIST_INICIO_UM, HIST_FIM_UM, HIST_PASSO_UM = 24_940, 25_070, 5


def classes_histograma() -> list[tuple[float, float]]:
    """Lower and upper edges (mm) of each histogram class, [lower, upper)."""
    return [
        (lo / 1000, (lo + HIST_PASSO_UM) / 1000)
        for lo in range(HIST_INICIO_UM, HIST_FIM_UM, HIST_PASSO_UM)
    ]


def _cabecalho(ws, linha: int, rotulos: list[str]) -> None:
    for col, texto in enumerate(rotulos, start=1):
        c = ws.cell(linha, col, texto)
        c.font = NEGRITO
        c.fill = CABECALHO_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _larguras(ws, larguras: dict[str, float]) -> None:
    for col, w in larguras.items():
        ws.column_dimensions[col].width = w


def _sem_cantos(chart) -> None:
    """Chart settings that keep Excel from drawing titles over the plot or hiding axes."""
    chart.roundedCorners = False
    if chart.legend is not None:
        chart.legend.overlay = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False


# --- Unit 1 -------------------------------------------------------------------------


def _u1_leia_me(wb: Workbook, n_linhas: int) -> None:
    ws = wb.active
    ws.title = "Leia-me"
    linhas = [
        ("Controle Estatístico de Processos · Unidade 1: Variação e por que ela importa", TITULO),
        ("Planilha de apoio da unidade (sem macros; funciona no Excel e no LibreOffice Calc).", None),
        ("", None),
        ("Para que serve", NEGRITO),
        (("Refazer, com fórmulas visíveis, os cálculos da unidade: média, mediana, amplitude e desvio-padrão"
          " de cada turno, histogramas, gráfico de sequência e a fração estimada fora da especificação pelo"
          " modelo normal."), None),
        ("", None),
        ("De onde vêm os dados", NEGRITO),
        ((f"Diâmetro (mm) de {n_linhas} eixos medidos na Usinagem Horizonte, fábrica fictícia do curso:"
          f" {D.U1_PER_SHIFT} do turno A e {D.U1_PER_SHIFT} do turno B, na ordem de produção. Os dados são"
          " simulados e são os mesmos do arquivo dados/u1_diametros.csv."), None),
        ("", None),
        ("Abas", NEGRITO),
        ("Parâmetros: valor nominal e limites de especificação (LIE e LSE). As células em amarelo podem ser alteradas.",
         None),
        ("Dados: os diâmetros, com uma coluna que marca os eixos fora da especificação.", None),
        ("Resumo: medidas de posição e de dispersão por turno (Exemplo 2) e a estimativa do Exemplo 3.", None),
        ("Exemplo 1: o cálculo do desvio-padrão dos cinco primeiros eixos do turno A, passo a passo.", None),
        (f"Histograma: contagem de eixos por classe de {br(HIST_PASSO_UM / 1000, 3)} mm, um gráfico por turno.",
         None),
        ("Sequência: o diâmetro de cada eixo na ordem de produção, com os limites de especificação.", None),
        ("", None),
        ("Dica", NEGRITO),
        (("Clique em uma célula calculada para ver a fórmula. No Excel em português, as funções aparecem com"
          " os nomes em português, como MÉDIA, MED, DESVPAD.A, DIST.NORMP.N e CONT.SES."), None),
        ("", None),
        ("Curso", NEGRITO),
        (CURSO_URL, None),
        (CREDITO, None),
        (LICENCA, None),
    ]
    for i, (texto, fonte) in enumerate(linhas, start=1):
        c = ws.cell(i, 1, texto)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if fonte is not None:
            c.font = fonte
    ws.column_dimensions["A"].width = 110


def _u1_parametros(wb: Workbook) -> None:
    ws = wb.create_sheet("Parâmetros")
    _cabecalho(ws, 1, ["Parâmetro", "Valor (mm)", "Nome da célula"])
    params = [
        ("Valor nominal", D.NOMINAL_MM, "NOMINAL"),
        ("Limite inferior de especificação (LIE)", D.LSL_MM, "LIE"),
        ("Limite superior de especificação (LSE)", D.USL_MM, "LSE"),
    ]
    for i, (rotulo, valor, nome) in enumerate(params, start=2):
        ws.cell(i, 1, rotulo)
        c = ws.cell(i, 2, valor)
        c.number_format = MM
        c.fill = ENTRADA_FILL
        ws.cell(i, 3, nome)
        wb.defined_names[nome] = DefinedName(nome, attr_text=f"'{ws.title}'!$B${i}")
    tol = D.USL_MM - D.NOMINAL_MM
    ws.cell(6, 1, f"Especificação do cliente para o diâmetro do eixo: {br(D.NOMINAL_MM, 3)} ± {br(tol, 3)} mm."
                  " As outras abas usam estes valores pelos nomes NOMINAL, LIE e LSE.")
    _larguras(ws, {"A": 42, "B": 14, "C": 18})


def _u1_dados(wb: Workbook, linhas: list[dict]) -> None:
    ws = wb.create_sheet("Dados")
    _cabecalho(ws, 1, ["peca", "turno", "diametro_mm", "fora_spec"])
    for i, r in enumerate(linhas, start=2):
        ws.cell(i, 1, r["peca"])
        ws.cell(i, 2, r["turno"])
        ws.cell(i, 3, r["diametro_mm"]).number_format = MM
        ws.cell(i, 4, f"=IF(OR(C{i}<LIE,C{i}>LSE),1,0)").number_format = INT
    nota = len(linhas) + 3
    ws.cell(nota, 1, "fora_spec = 1 quando o diâmetro está abaixo do LIE ou acima do LSE.")
    ws.freeze_panes = "A2"
    _larguras(ws, {"A": 8, "B": 8, "C": 14, "D": 11})


def _u1_faixas(linhas: list[dict]) -> dict[str, tuple[int, int]]:
    """First and last row of each shift in the data sheet (rows are grouped by shift)."""
    faixas = {}
    for t in u1.TURNOS:
        idx = [i for i, r in enumerate(linhas, start=2) if r["turno"] == t]
        assert idx == list(range(idx[0], idx[-1] + 1)), "the data sheet must keep each shift together"
        faixas[t] = (idx[0], idx[-1])
    return faixas


# Rows of the summary sheet: label, formula template ({c} = diameters, {f} = fora_spec), format.
RESUMO = [
    ("Número de eixos", "=COUNT({c})", INT),
    ("Média (mm)", "=AVERAGE({c})", MM),
    ("Mediana (mm)", "=MEDIAN({c})", MM),
    ("Mínimo (mm)", "=MIN({c})", MM),
    ("Máximo (mm)", "=MAX({c})", MM),
    ("Amplitude (mm)", "={col}7-{col}6", MM),
    ("Desvio-padrão amostral, s (mm)", "=_xlfn.STDEV.S({c})", MM4),
    ("Média − 3s (mm)", "={col}4-3*{col}9", MM),
    ("Média + 3s (mm)", "={col}4+3*{col}9", MM),
    ("Escore z até o LSE", "=(LSE-{col}4)/{col}9", Z),
    ("Fração estimada acima do LSE (modelo normal)", "=1-_xlfn.NORM.S.DIST({col}12,TRUE)", PCT2),
    ("Fração acima do LSE com z arredondado (tabela)", "=1-_xlfn.NORM.S.DIST(ROUND({col}12,2),TRUE)", PCT2),
    ("Fração estimada abaixo do LIE (modelo normal)", "=_xlfn.NORM.S.DIST((LIE-{col}4)/{col}9,TRUE)", PCT3),
    ("Eixos fora da especificação (contagem)", "=SUM({f})", INT),
]
RESUMO_PRIMEIRA_LINHA = 3


def _u1_resumo(wb: Workbook, faixas: dict[str, tuple[int, int]]) -> None:
    ws = wb.create_sheet("Resumo")
    ws.cell(1, 1, "Medidas de posição e de dispersão do diâmetro, por turno (Exemplo 2) e estimativa do Exemplo 3").font = NEGRITO
    _cabecalho(ws, 2, ["Medida", "Turno A", "Turno B"])
    for i, (rotulo, modelo, fmt) in enumerate(RESUMO, start=RESUMO_PRIMEIRA_LINHA):
        ws.cell(i, 1, rotulo)
        for col, t in zip("BC", u1.TURNOS):
            a, b = faixas[t]
            formula = modelo.format(c=f"Dados!$C${a}:$C${b}", f=f"Dados!$D${a}:$D${b}", col=col)
            ws.cell(i, 2 + "BC".index(col), formula).number_format = fmt
    nota = RESUMO_PRIMEIRA_LINHA + len(RESUMO) + 1
    notas = [
        "Desvio-padrão amostral: STDEV.S (DESVPAD.A no Excel em português), que divide por n − 1.",
        "z = (LSE − média) / s. A fração acima do LSE é 1 − DIST.NORMP.N(z; VERDADEIRO).",
        ("O Exemplo 3 arredonda z para duas casas antes de consultar a tabela da normal; a linha"
         " \"com z arredondado\" reproduz esse resultado."),
        "As estimativas supõem que cada turno é estável e que a normal descreve bem os dados.",
    ]
    for k, texto in enumerate(notas):
        ws.cell(nota + k, 1, texto)
    _larguras(ws, {"A": 48, "B": 14, "C": 14})


def _u1_exemplo1(wb: Workbook) -> None:
    ws = wb.create_sheet("Exemplo 1")
    ws.cell(1, 1, "Exemplo 1: desvio-padrão dos cinco primeiros eixos do turno A, passo a passo").font = NEGRITO
    ws.cell(2, 1, "Desvios em micrômetros (1 µm = 0,001 mm) para evitar muitos zeros.")
    _cabecalho(ws, 4, ["Eixo", "xᵢ (mm)", "xᵢ − x̄ (µm)", "(xᵢ − x̄)² (µm²)"])
    primeira, ultima = 5, 9
    for k, i in enumerate(range(primeira, ultima + 1)):
        ws.cell(i, 1, f"=Dados!A{2 + k}")
        ws.cell(i, 2, f"=Dados!C{2 + k}").number_format = MM
        ws.cell(i, 3, f"=(B{i}-$B$12)*1000").number_format = UM
        ws.cell(i, 4, f"=C{i}^2").number_format = UM
    ws.cell(10, 1, "Soma").font = NEGRITO
    c = ws.cell(10, 4, f"=SUM(D{primeira}:D{ultima})")
    c.number_format, c.font = UM, NEGRITO
    rotulos = [
        (12, "Média, x̄ (mm)", f"=AVERAGE(B{primeira}:B{ultima})", MM),
        (13, "Variância, s² = soma / (n − 1) (µm²)", f"=D10/(COUNT(B{primeira}:B{ultima})-1)", UM),
        (14, "Desvio-padrão, s (µm)", "=SQRT(B13)", UM1),
        (15, "Desvio-padrão, s (mm)", "=B14/1000", MM4),
        (16, "Conferência com STDEV.S (mm)", f"=_xlfn.STDEV.S(B{primeira}:B{ultima})", MM4),
    ]
    for linha, rotulo, formula, fmt in rotulos:
        ws.cell(linha, 1, rotulo)
        ws.cell(linha, 2, formula).number_format = fmt
    _larguras(ws, {"A": 38, "B": 14, "C": 14, "D": 16})


def _u1_histograma(wb: Workbook, n_linhas: int) -> None:
    ws = wb.create_sheet("Histograma")
    _cabecalho(ws, 1, ["De (mm)", "Até (mm)", "Turno A", "Turno B"])
    ult = n_linhas + 1
    turno, diam = f"Dados!$B$2:$B${ult}", f"Dados!$C$2:$C${ult}"
    classes = classes_histograma()
    for i, (lo, hi) in enumerate(classes, start=2):
        ws.cell(i, 1, lo).number_format = MM
        ws.cell(i, 2, hi).number_format = MM
        for col, t in zip((3, 4), u1.TURNOS):
            formula = f'=COUNTIFS({turno},"{t}",{diam},">="&$A{i},{diam},"<"&$B{i})'
            ws.cell(i, col, formula).number_format = INT
    total = len(classes) + 2
    ws.cell(total, 1, "Total").font = NEGRITO
    for col in "CD":
        c = ws[f"{col}{total}"]
        c.value, c.number_format, c.font = f"=SUM({col}2:{col}{total - 1})", INT, NEGRITO
    ws.cell(total + 2, 1, "Cada classe inclui o limite \"De\" e exclui o limite \"Até\".")

    cats = Reference(ws, min_col=1, min_row=2, max_row=total - 1)
    for k, (col, t) in enumerate(zip((3, 4), u1.TURNOS)):
        chart = BarChart()
        chart.type = "col"
        chart.gapWidth = 10
        chart.title = f"Turno {t}"
        chart.x_axis.title = "Diâmetro (mm), limite inferior da classe"
        chart.y_axis.title = "Número de eixos"
        chart.add_data(Reference(ws, min_col=col, min_row=1, max_row=total - 1), titles_from_data=True)
        chart.set_categories(cats)
        chart.legend = None
        chart.height, chart.width = 7.5, 18
        _sem_cantos(chart)
        ws.add_chart(chart, f"F{2 + 16 * k}")
    _larguras(ws, {"A": 10, "B": 10, "C": 9, "D": 9})


def _u1_sequencia(wb: Workbook, n_linhas: int) -> None:
    ws = wb.create_sheet("Sequência")
    _cabecalho(ws, 1, ["Eixo", "Diâmetro (mm)", "LIE (mm)", "LSE (mm)"])
    for k in range(n_linhas):
        i = k + 2
        ws.cell(i, 1, f"=Dados!A{i}")
        ws.cell(i, 2, f"=Dados!C{i}").number_format = MM
        ws.cell(i, 3, "=LIE").number_format = MM
        ws.cell(i, 4, "=LSE").number_format = MM
    ult = n_linhas + 1

    chart = LineChart()
    chart.title = (f"Diâmetro na ordem de produção (turno A: eixos 1 a {D.U1_PER_SHIFT};"
                   f" turno B: {D.U1_PER_SHIFT + 1} a {n_linhas})")
    chart.x_axis.title = "Eixo"
    chart.y_axis.title = "Diâmetro (mm)"
    chart.y_axis.scaling.min = 24.92
    chart.y_axis.scaling.max = 25.08
    chart.y_axis.number_format = MM
    chart.add_data(Reference(ws, min_col=2, max_col=4, min_row=1, max_row=ult), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=ult))
    diam, lie, lse = chart.series
    for s in chart.series:
        s.smooth = False
    diam.marker.symbol = "circle"
    diam.marker.size = 4
    for s in (lie, lse):
        s.graphicalProperties.line.dashStyle = "dash"
        s.graphicalProperties.line.solidFill = "404040"
        s.marker.symbol = "none"
    chart.x_axis.tickLblSkip = 10
    chart.height, chart.width = 9, 26
    chart.legend.position = "b"
    _sem_cantos(chart)
    ws.add_chart(chart, "F2")
    ws.freeze_panes = "A2"
    _larguras(ws, {"A": 8, "B": 14, "C": 10, "D": 10})


def planilha_u1(linhas: list[dict] | None = None) -> Workbook:
    """Unit 1 workbook: data, summary per shift, worked example 1, histograms, run chart."""
    linhas = u1.carregar() if linhas is None else linhas
    wb = Workbook()
    _u1_leia_me(wb, len(linhas))
    _u1_parametros(wb)
    _u1_dados(wb, linhas)
    _u1_resumo(wb, _u1_faixas(linhas))
    _u1_exemplo1(wb)
    _u1_histograma(wb, len(linhas))
    _u1_sequencia(wb, len(linhas))
    return wb


PLANILHAS = {U1_ARQUIVO: planilha_u1}


def write_all(out_dir: Path = PLANILHAS_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for nome, construir in PLANILHAS.items():
        path = out_dir / nome
        construir().save(path)
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Gera as planilhas do curso em planilhas/.")
    parser.add_argument("--saida", type=Path, default=PLANILHAS_DIR, help="pasta de saída")
    args = parser.parse_args(argv)
    for path in write_all(args.saida):
        print(path)


if __name__ == "__main__":
    main()
