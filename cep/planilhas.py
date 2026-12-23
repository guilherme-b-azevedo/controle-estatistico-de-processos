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
compares every result with ``cep.u1``, ``cep.u2``, ``cep.u3`` and ``cep.u4``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName

from cep import datasets as D
from cep import u1, u2, u3, u4
from cep.fmt import br

PLANILHAS_DIR = Path(__file__).resolve().parent.parent / "planilhas"
U1_ARQUIVO = "u1_variacao.xlsx"
U2_ARQUIVO = "u2_controle_variaveis.xlsx"
U3_ARQUIVO = "u3_controle_atributos.xlsx"
U4_ARQUIVO = "u4_capacidade.xlsx"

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
CONSTANTE_FILL = PatternFill("solid", fgColor="EDEDED")
SINAL_FILL = PatternFill("solid", bgColor="F4B6B6", fgColor="F4B6B6")  # conditional format: signal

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


# --- Unit 2 -------------------------------------------------------------------------

# Layout of the Unit 2 sheets. The tests read the cells through these constants.
U2_XR_CABECALHO, U2_XR_PRIMEIRA = 18, 19
U2_IMR_CABECALHO, U2_IMR_PRIMEIRA = 18, 19
U2_DADOS_XR_COLUNAS = "CDEFG"  # the five shafts of each subgroup in the data sheet
U2_N_FASE1_PADRAO = D.U2_SHIFT_FROM - 1

# (label, cell name, value, number format, origin text, is an input)
U2_PARAMETROS = [
    ("Valor nominal (mm)", "NOMINAL", D.NOMINAL_MM, MM, "Desenho do cliente", True),
    ("Limite inferior de especificação, LIE (mm)", "LIE", D.LSL_MM, MM, "Desenho do cliente", True),
    ("Limite superior de especificação, LSE (mm)", "LSE", D.USL_MM, MM, "Desenho do cliente", True),
    ("Subgrupos usados para calcular os limites (Fase I)", "N_FASE1", U2_N_FASE1_PADRAO, INT,
     f"Entrada: de 2 a {D.U2_SUBGROUPS}. Os {D.U2_SHIFT_FROM - 1} primeiros são anteriores à mudança de média (Fase I).", True),
    ("A₂ (n = 5)", "K_A2", u2.A2, "0.000", "NIST/SEMATECH, seção 6.3.2.1; recalculado nos testes do curso", False),
    ("D₃ (n = 5)", "K_D3", u2.D3, "0.000", "NIST/SEMATECH, seção 6.3.2.1", False),
    ("D₄ (n = 5)", "K_D4", u2.D4, "0.000", f"1 + 3·d₃/d₂ ≈ 2,1145, recalculado nos testes (o NIST imprime {br(u2.D4_NIST, 3)})", False),
    ("d₂ (n = 5)", "K_D2", u2.D2, "0.000", "Média da amplitude de 5 valores normais padrão; recalculado nos testes do curso", False),
    ("d₂ (amplitude móvel de 2)", "K_D2MR", u2.D2_MR, "0.000", "NIST/SEMATECH, seção 6.3.2.2", False),
    ("D₃ (amplitude móvel de 2)", "K_D3MR", u2.D3_MR, "0.000", "NIST/SEMATECH, seção 6.3.2.1", False),
    ("E₂ = 3 / d₂ (amplitude móvel de 2)", "K_E2", u2.E2, "0.00", "3 / 1,128, arredondado como nas tabelas", False),
    ("D₄ (amplitude móvel de 2)", "K_D4MR", u2.D4_MR, "0.000", "NIST/SEMATECH, seção 6.3.2.1", False),
]


def _u2_leia_me(wb: Workbook, k: int, n_lotes: int) -> None:
    ws = wb.active
    ws.title = "Leia-me"
    linhas = [
        ("Controle Estatístico de Processos · Unidade 2: Gráficos de controle para variáveis (X̄-R e I-MR)", TITULO),
        ("Planilha de apoio da unidade (sem macros; funciona no Excel e no LibreOffice Calc).", None),
        ("", None),
        ("Para que serve", NEGRITO),
        (("Refazer, com fórmulas visíveis, os cálculos dos Exemplos 1 e 2: médias e amplitudes dos subgrupos,"
          " limites dos gráficos X̄-R e I-MR, e a marcação dos pontos que dão sinal. Os gráficos se atualizam"
          " quando você muda um dado ou um parâmetro."), None),
        ("", None),
        ("De onde vêm os dados", NEGRITO),
        ((f"Diâmetro (mm) dos eixos da Usinagem Horizonte, fábrica fictícia do curso: {k} subgrupos de"
          f" {D.U2_SUBGROUP_SIZE} eixos, um por hora, e {n_lotes} lotes da versão especial, um eixo por lote."
          " Os dados são simulados e são os mesmos dos arquivos dados/u2_subgrupos.csv e"
          " dados/u2_individuais.csv."), None),
        ("", None),
        ("Abas", NEGRITO),
        (("Parâmetros: valor nominal, limites de especificação, número de subgrupos da Fase I e constantes"
          " das tabelas. As células em amarelo podem ser alteradas; as cinzas são constantes das tabelas."), None),
        ("Dados: os diâmetros dos subgrupos (um subgrupo por linha) e dos lotes.", None),
        (("Xbarra-R: média e amplitude de cada subgrupo, linhas centrais, limites e dois gráficos (X̄ e R). Colunas"
          " de sinal: Fora X̄ e Fora R (regra 1) e Regra 2, 3 e 4 (sequências, só para X̄). 1 = sinal."), None),
        (("I-MR: valor e amplitude móvel de cada lote, limites e dois gráficos (I e MR). Mesmas colunas de sinal;"
          " a última marca os lotes fora da especificação."), None),
        ("", None),
        ("Experimente", NEGRITO),
        (f"Na aba Parâmetros, mude o número de subgrupos da Fase I de {U2_N_FASE1_PADRAO} para {k}: a linha central"
         f" sobe, os limites se deslocam e o subgrupo {D.U2_SHIFT_FROM} deixa de dar sinal (como na tabela que compara as duas escolhas, no texto).", None),
        ("", None),
        ("Dica", NEGRITO),
        (("Clique em uma célula calculada para ver a fórmula. No Excel em português, as funções aparecem com"
          " os nomes em português: MÉDIA, MÁXIMO, MÍNIMO, ABS, SE, OU, E, SOMASE, CONT.NÚM e CONT.SE."), None),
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


def _u2_parametros(wb: Workbook, k: int) -> None:
    ws = wb.create_sheet("Parâmetros")
    _cabecalho(ws, 1, ["Parâmetro", "Valor", "Nome da célula", "Origem"])
    for i, (rotulo, nome, valor, fmt, origem, entrada) in enumerate(U2_PARAMETROS, start=2):
        ws.cell(i, 1, rotulo)
        c = ws.cell(i, 2, valor)
        c.number_format = fmt
        c.fill = ENTRADA_FILL if entrada else CONSTANTE_FILL
        ws.cell(i, 3, nome)
        ws.cell(i, 4, origem)
        wb.defined_names[nome] = DefinedName(nome, attr_text=f"'{ws.title}'!$B${i}")
    n_fase = 2 + [p[1] for p in U2_PARAMETROS].index("N_FASE1")
    validacao = DataValidation(type="whole", operator="between", formula1="2", formula2=str(k), allow_blank=False,
                               showErrorMessage=True, errorTitle="Valor inválido",
                               error=f"Informe um número inteiro de 2 a {k}.")
    ws.add_data_validation(validacao)
    validacao.add(f"B{n_fase}")
    nota = len(U2_PARAMETROS) + 3
    notas = [
        (f"Especificação do cliente: {br(D.NOMINAL_MM, 3)} ± {br(D.USL_MM - D.NOMINAL_MM, 3)} mm. Ela vale para cada eixo"
         " e não entra nos limites de controle."),
        "As constantes valem para subgrupos de 5 eixos (gráfico X̄-R) e para amplitudes móveis de 2 valores (gráfico I-MR).",
        "As outras abas usam estas células pelos nomes da terceira coluna.",
    ]
    for j, texto in enumerate(notas):
        ws.cell(nota + j, 1, texto)
    _larguras(ws, {"A": 52, "B": 12, "C": 16, "D": 72})


def _u2_dados(wb: Workbook, sub: list[u2.Subgrupo], ind: list[dict]) -> None:
    ws = wb.create_sheet("Dados")
    n = D.U2_SUBGROUP_SIZE
    _cabecalho(ws, 1, ["subgrupo", "data_hora"] + [f"x{j}" for j in range(1, n + 1)] + ["", "lote", "data", "diametro_mm"])
    for i, s in enumerate(sub, start=2):
        ws.cell(i, 1, s.numero)
        ws.cell(i, 2, s.data_hora)
        for j, v in enumerate(s.valores):
            ws.cell(i, 3 + j, v).number_format = MM
    for i, r in enumerate(ind, start=2):
        ws.cell(i, 9, r["lote"])
        ws.cell(i, 10, r["data"])
        ws.cell(i, 11, r["diametro_mm"]).number_format = MM
    ws.cell(len(sub) + 3, 1, "x1 a x5: diâmetros (mm) dos cinco eixos do subgrupo, na ordem de produção.")
    ws.freeze_panes = "A2"
    _larguras(ws, {"A": 10, "B": 17, "C": 9, "D": 9, "E": 9, "F": 9, "G": 9, "H": 3, "I": 8, "J": 12, "K": 14})


def _u2_janela(coluna: str, linha: int, primeira: int, tamanho: int) -> str:
    return f"{coluna}{max(primeira, linha - tamanho + 1)}:{coluna}{linha}"


def _u2_regras_formulas(z: str, linha: int, primeira: int) -> tuple[str, str, str]:
    """Formulas of run rules 2, 3 and 4 for the z-score in column ``z`` at row ``linha``."""
    zi = f"{z}{linha}"
    j3, j5, j8 = (_u2_janela(z, linha, primeira, t) for t in (3, 5, 8))
    r2 = (f'=IF(AND(COUNT({j3})=3,OR(AND({zi}>2,COUNTIF({j3},">2")>=2),'
          f'AND({zi}<-2,COUNTIF({j3},"<-2")>=2))),1,0)')
    r3 = (f'=IF(AND(COUNT({j5})=5,OR(AND({zi}>1,COUNTIF({j5},">1")>=4),'
          f'AND({zi}<-1,COUNTIF({j5},"<-1")>=4))),1,0)')
    r4 = f'=IF(OR(COUNTIF({j8},">0")=8,COUNTIF({j8},"<0")=8),1,0)'
    return r2, r3, r4


def _u2_marcar_sinais(ws, intervalo: str, formula: str) -> None:
    ws.conditional_formatting.add(intervalo, FormulaRule(formula=[formula], fill=SINAL_FILL))


def _u2_linha_grafico(chart, nomes_estilos) -> None:
    """Style the series of a control chart: first the data, then limit and centre lines."""
    dados, *linhas = chart.series
    dados.smooth = False
    dados.marker.symbol = "circle"
    dados.marker.size = 5
    for serie, (cor, traco) in zip(linhas, nomes_estilos):
        serie.smooth = False
        serie.marker.symbol = "none"
        serie.graphicalProperties.line.solidFill = cor
        if traco:
            serie.graphicalProperties.line.dashStyle = traco


def _u2_xbarra_r(wb: Workbook, k: int) -> None:
    ws = wb.create_sheet("Xbarra-R")
    h, p = U2_XR_CABECALHO, U2_XR_PRIMEIRA
    u = p + k - 1
    ws.cell(1, 1, "Gráfico X̄-R: limites calculados com os primeiros m subgrupos (Fase I) e aplicados a todos").font = NEGRITO
    ws.cell(2, 1, "m é o parâmetro N_FASE1 (aba Parâmetros). Células vermelhas: pontos que dão sinal.")
    col_n, col_xb, col_r = f"$A${p}:$A${u}", f"$C${p}:$C${u}", f"$D${p}:$D${u}"
    resumo = [
        ("Subgrupos usados na Fase I, m", "=N_FASE1", INT),
        ("Soma das médias, Σ x̄ᵢ (mm)", f'=SUMIF({col_n},"<="&B3,{col_xb})', MM4),
        ("Soma das amplitudes, Σ Rᵢ (mm)", f'=SUMIF({col_n},"<="&B3,{col_r})', MM),
        ("Média das médias, x̿ (mm)", "=B4/B3", MM4),
        ("Amplitude média, R̄ (mm)", "=B5/B3", "0.00000"),
        ("Desvio-padrão dos eixos, σ̂ = R̄ / d₂ (mm)", "=B7/K_D2", MM4),
        ("Desvio-padrão das médias, A₂R̄ / 3 (mm)", "=K_A2*B7/3", "0.00000"),
        ("LSC do gráfico X̄ = x̿ + A₂R̄ (mm)", "=B6+K_A2*B7", MM4),
        ("LIC do gráfico X̄ = x̿ − A₂R̄ (mm)", "=B6-K_A2*B7", MM4),
        ("LSC do gráfico R = D₄R̄ (mm)", "=K_D4*B7", MM4),
        ("LIC do gráfico R = D₃R̄ (mm)", "=K_D3*B7", MM4),
        ("Subgrupos além dos limites do gráfico X̄ (regra 1)", f"=SUM(L{p}:L{u})", INT),
        ("Subgrupos além do LSC do gráfico R", f"=SUM(M{p}:M{u})", INT),
    ]
    for i, (rotulo, formula, fmt) in enumerate(resumo, start=3):
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    _cabecalho(ws, h, ["Subgrupo", "Data e hora", "X̄ (mm)", "R (mm)", "LC X̄", "LIC X̄", "LSC X̄", "LC R", "LIC R",
                       "LSC R", "z da média", "Fora X̄ (regra 1)", "Fora R", "Regra 2", "Regra 3", "Regra 4"])
    ws.row_dimensions[h].height = 32
    for i in range(p, u + 1):
        d = i - p + 2  # row in the data sheet
        ws.cell(i, 1, f"=Dados!A{d}")
        ws.cell(i, 2, f"=Dados!B{d}")
        ws.cell(i, 3, f"=AVERAGE(Dados!C{d}:G{d})").number_format = MM4
        ws.cell(i, 4, f"=MAX(Dados!C{d}:G{d})-MIN(Dados!C{d}:G{d})").number_format = MM
        ws.cell(i, 5, "=$B$6").number_format = MM4
        ws.cell(i, 6, "=$B$11").number_format = MM4
        ws.cell(i, 7, "=$B$10").number_format = MM4
        ws.cell(i, 8, "=$B$7").number_format = MM4
        ws.cell(i, 9, "=$B$13").number_format = MM4
        ws.cell(i, 10, "=$B$12").number_format = MM4
        ws.cell(i, 11, f"=(C{i}-$B$6)/$B$9").number_format = Z
        ws.cell(i, 12, f"=IF(OR(C{i}<F{i},C{i}>G{i}),1,0)").number_format = INT
        ws.cell(i, 13, f"=IF(OR(D{i}<I{i},D{i}>J{i}),1,0)").number_format = INT
        for col, f in zip((14, 15, 16), _u2_regras_formulas("K", i, p)):
            ws.cell(i, col, f).number_format = INT
    _u2_marcar_sinais(ws, f"C{p}:C{u}", f"$L{p}=1")
    _u2_marcar_sinais(ws, f"D{p}:D{u}", f"$M{p}=1")
    _u2_marcar_sinais(ws, f"L{p}:P{u}", f"L{p}=1")
    nota = u + 2
    ws.cell(nota, 1, ("Regra 2: dois de três pontos além de 2 desvios-padrão, do mesmo lado. Regra 3: quatro de cinco além de 1"
                      " desvio-padrão, do mesmo lado. Regra 4: oito seguidos do mesmo lado da linha central."))
    ws.cell(nota + 1, 1, ("O desvio-padrão da média é o da coluna z. O sinal vai para o ponto que completa o padrão, e esse ponto"
                          " precisa estar além da linha da regra. As regras 2 a 4 valem só para o gráfico X̄."))
    cats = Reference(ws, min_col=1, min_row=p, max_row=u)
    for ancora, titulo, colunas, eixo, largura in (
        ("D2", "Gráfico X̄: média de cada subgrupo", (3, 5, 6, 7), "Média do subgrupo (mm)", 12.5),
        ("K2", "Gráfico R: amplitude de cada subgrupo", (4, 8, 9, 10), "Amplitude (mm)", 12.5),
    ):
        chart = LineChart()
        chart.title = titulo
        chart.x_axis.title = "Subgrupo"
        chart.y_axis.title = eixo
        chart.y_axis.number_format = MM
        for col in colunas:
            chart.add_data(Reference(ws, min_col=col, min_row=h, max_row=u), titles_from_data=True)
        chart.set_categories(cats)
        _u2_linha_grafico(chart, (("595959", None), ("C00000", "dash"), ("C00000", "dash")))
        chart.height, chart.width = 7.5, largura
        chart.legend.position = "b"
        _sem_cantos(chart)
        ws.add_chart(chart, ancora)
    ws.freeze_panes = f"A{p}"
    _larguras(ws, {"A": 48, "B": 17, **{c: 11 for c in "CDEFGHIJK"}, "L": 13, "M": 9, "N": 9, "O": 9, "P": 9})


def _u2_imr(wb: Workbook, n: int) -> None:
    ws = wb.create_sheet("I-MR")
    h, p = U2_IMR_CABECALHO, U2_IMR_PRIMEIRA
    u = p + n - 1
    ws.cell(1, 1, "Gráfico I-MR: um eixo por lote; limites calculados com todos os lotes").font = NEGRITO
    ws.cell(2, 1, "Células vermelhas: pontos que dão sinal.")
    resumo = [
        ("Número de lotes, n", f"=COUNT(C{p}:C{u})", INT),
        ("Soma dos diâmetros, Σ xᵢ (mm)", f"=SUM(C{p}:C{u})", MM),
        ("Média, x̄ (mm)", "=B4/B3", MM4),
        ("Número de amplitudes móveis", f"=COUNT(D{p}:D{u})", INT),
        ("Soma das amplitudes móveis, Σ MRᵢ (mm)", f"=SUM(D{p}:D{u})", MM),
        ("Amplitude móvel média, MR̄ (mm)", "=B7/B6", "0.00000"),
        ("Desvio-padrão, σ̂ = MR̄ / d₂ (mm)", "=B8/K_D2MR", MM4),
        ("LSC do gráfico I = x̄ + E₂·MR̄ (mm)", "=B5+K_E2*B8", MM4),
        ("LIC do gráfico I = x̄ − E₂·MR̄ (mm)", "=B5-K_E2*B8", MM4),
        ("LSC do gráfico MR = D₄·MR̄ (mm)", "=K_D4MR*B8", MM4),
        ("LIC do gráfico MR = D₃·MR̄ (mm)", "=K_D3MR*B8", MM4),
        ("Lotes além dos limites do gráfico I (regra 1)", f"=SUM(L{p}:L{u})", INT),
        ("Amplitudes móveis além do LSC", f"=SUM(M{p}:M{u})", INT),
    ]
    for i, (rotulo, formula, fmt) in enumerate(resumo, start=3):
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    _cabecalho(ws, h, ["Lote", "Data", "Diâmetro (mm)", "MR (mm)", "LC I", "LIC I", "LSC I", "LC MR", "LIC MR",
                       "LSC MR", "z", "Fora I (regra 1)", "Fora MR", "Regra 2", "Regra 3", "Regra 4",
                       "Fora da especificação"])
    ws.row_dimensions[h].height = 32
    for i in range(p, u + 1):
        d = i - p + 2
        ws.cell(i, 1, f"=Dados!I{d}")
        ws.cell(i, 2, f"=Dados!J{d}")
        ws.cell(i, 3, f"=Dados!K{d}").number_format = MM
        ws.cell(i, 5, "=$B$5").number_format = MM4
        ws.cell(i, 6, "=$B$11").number_format = MM4
        ws.cell(i, 7, "=$B$10").number_format = MM4
        ws.cell(i, 11, f"=(C{i}-$B$5)/$B$9").number_format = Z
        ws.cell(i, 12, f"=IF(OR(C{i}<F{i},C{i}>G{i}),1,0)").number_format = INT
        for col, f in zip((14, 15, 16), _u2_regras_formulas("K", i, p)):
            ws.cell(i, col, f).number_format = INT
        ws.cell(i, 17, f"=IF(OR(C{i}<LIE,C{i}>LSE),1,0)").number_format = INT
        if i > p:  # the first lot has no moving range
            ws.cell(i, 4, f"=ABS(C{i}-C{i - 1})").number_format = MM
            ws.cell(i, 8, "=$B$8").number_format = MM4
            ws.cell(i, 9, "=$B$13").number_format = MM4
            ws.cell(i, 10, "=$B$12").number_format = MM4
            ws.cell(i, 13, f"=IF(OR(D{i}<I{i},D{i}>J{i}),1,0)").number_format = INT
    _u2_marcar_sinais(ws, f"C{p}:C{u}", f"$L{p}=1")
    _u2_marcar_sinais(ws, f"D{p}:D{u}", f"$M{p}=1")
    _u2_marcar_sinais(ws, f"L{p}:Q{u}", f"L{p}=1")
    ws.cell(u + 2, 1, ("MR do lote i = |xᵢ − xᵢ₋₁|: a amplitude móvel de um lote atípico aparece duas vezes (no lote e no seguinte)."
                       " As regras 2 a 4 usam σ̂ = MR̄ / d₂."))
    cats = Reference(ws, min_col=1, min_row=p, max_row=u)
    for ancora, titulo, colunas, eixo in (
        ("D2", "Gráfico I: diâmetro de cada lote", (3, 5, 6, 7), "Diâmetro (mm)"),
        ("K2", "Gráfico MR: amplitude móvel", (4, 8, 9, 10), "Amplitude móvel (mm)"),
    ):
        chart = LineChart()
        chart.title = titulo
        chart.x_axis.title = "Lote"
        chart.y_axis.title = eixo
        chart.y_axis.number_format = MM
        for col in colunas:
            chart.add_data(Reference(ws, min_col=col, min_row=h, max_row=u), titles_from_data=True)
        chart.set_categories(cats)
        _u2_linha_grafico(chart, (("595959", None), ("C00000", "dash"), ("C00000", "dash")))
        chart.height, chart.width = 7.5, 12.5
        chart.legend.position = "b"
        _sem_cantos(chart)
        ws.add_chart(chart, ancora)
    ws.freeze_panes = f"A{p}"
    _larguras(ws, {"A": 46, "B": 12, **{c: 11 for c in "CDEFGHIJK"}, "L": 13, "M": 9, "N": 9, "O": 9, "P": 9, "Q": 14})


def planilha_u2(sub: list[u2.Subgrupo] | None = None, ind: list[dict] | None = None) -> Workbook:
    """Unit 2 workbook: data, X-bar/R chart with Phase I limits, I-MR chart, signal flags."""
    sub = u2.carregar_subgrupos() if sub is None else sub
    ind = u2.carregar_individuais() if ind is None else ind
    wb = Workbook()
    _u2_leia_me(wb, len(sub), len(ind))
    _u2_parametros(wb, len(sub))
    _u2_dados(wb, sub, ind)
    _u2_xbarra_r(wb, len(sub))
    _u2_imr(wb, len(ind))
    return wb


# --- Unit 3 -------------------------------------------------------------------------

# Layout of the Unit 3 sheets. The tests read the cells through these constants.
U3_CABECALHO, U3_PRIMEIRA = 22, 23  # header row and first data row of both chart sheets
U3_PARAMETROS = [
    ("Largura dos limites, em desvios-padrão da estatística marcada", "K_SIGMA", u3.K_SIGMA, INT,
     "Convenção dos limites de 3 desvios-padrão (NIST/SEMATECH, seções 6.3.3.1 e 6.3.3.2)"),
    ("Média mínima de defeitos para a aproximação normal da Poisson", "MEDIA_MIN_POISSON",
     u3.NIST_MEDIA_MINIMA_POISSON, INT, "NIST/SEMATECH, seção 6.3.3.1"),
    ("Mínimo de n·p e n(1 − p) para a aproximação normal da binomial", "NP_MIN", u3.NIST_MINIMO_NP, INT,
     "NIST/SEMATECH, seção 7.2.4"),
]


def _u3_leia_me(wb: Workbook, k_dias: int, m_amostras: int) -> None:
    ws = wb.active
    ws.title = "Leia-me"
    dia, amostra = D.U3_SPECIAL_DAY, D.U3_SPECIAL_SAMPLE
    linhas = [
        ("Controle Estatístico de Processos · Unidade 3: Gráficos de controle para atributos (p e c)", TITULO),
        ("Planilha de apoio da unidade (sem macros; funciona no Excel e no LibreOffice Calc).", None),
        ("", None),
        ("Para que serve", NEGRITO),
        (("Refazer, com fórmulas visíveis, os cálculos dos Exemplos 1 a 3: fração defeituosa média, limites de"
          " cada dia do gráfico p, limites do gráfico c e a marcação dos pontos que dão sinal. Os gráficos se"
          " atualizam quando você muda um dado ou uma célula amarela."), None),
        ("", None),
        ("De onde vêm os dados", NEGRITO),
        ((f"Inspeção final da Usinagem Horizonte, fábrica fictícia do curso: {k_dias} dias com o número de eixos"
          f" inspecionados e de eixos defeituosos, e {m_amostras} amostras de {D.U3_SHAFTS_PER_SAMPLE} eixos com o"
          " número de defeitos de superfície. Os dados são simulados e são os mesmos dos arquivos"
          " dados/u3_defeituosos.csv e dados/u3_defeitos.csv."), None),
        ("", None),
        ("Abas", NEGRITO),
        (("Parâmetros: a largura dos limites (3 desvios-padrão) e os mínimos da aproximação normal, com a origem de"
          " cada um. As células cinzas são constantes."), None),
        ("Dados: os dois conjuntos de dados.", None),
        (("Gráfico p: fração defeituosa de cada dia, linha central, desvio-padrão, limites de cada dia (o LIC fica em"
          " zero quando a conta dá negativa), distância à linha central em desvios-padrão e a marca Fora (1 = sinal)."
          " Cada dia tem os seus limites, porque o número de eixos inspecionados muda."), None),
        ("Gráfico c: defeitos de cada amostra, linha central, limites e a marca Fora.", None),
        (("Nos gráficos do Excel, os limites do gráfico p ligam um dia ao seguinte por segmentos de reta, embora cada"
          " dia tenha o seu próprio limite; confira os valores na tabela."), None),
        ("", None),
        ("Experimente", NEGRITO),
        ((f"Na coluna amarela Usar no cálculo de cada aba, o valor 1 inclui o dia (ou a amostra) na linha central e 0 o"
          f" retira. Mude o dia {dia} do gráfico p para 0: a fração defeituosa média cai e os limites de todos os"
          f" dias se deslocam, como na revisão da Fase I do texto; o dia {dia} continua no gráfico, mas agora"
          f" é comparado com os limites revisados. Faça o mesmo com a amostra {amostra} do gráfico c."), None),
        ("", None),
        ("Dica", NEGRITO),
        (("Clique em uma célula calculada para ver a fórmula. No Excel em português, as funções aparecem com"
          " os nomes em português: SOMA, SOMASE, RAIZ, MÁXIMO, MÍNIMO, SE e OU."), None),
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


def _u3_parametros(wb: Workbook) -> None:
    ws = wb.create_sheet("Parâmetros")
    _cabecalho(ws, 1, ["Parâmetro", "Valor", "Nome da célula", "Origem"])
    for i, (rotulo, nome, valor, fmt, origem) in enumerate(U3_PARAMETROS, start=2):
        ws.cell(i, 1, rotulo)
        c = ws.cell(i, 2, valor)
        c.number_format = fmt
        c.fill = CONSTANTE_FILL
        ws.cell(i, 3, nome)
        ws.cell(i, 4, origem)
        wb.defined_names[nome] = DefinedName(nome, attr_text=f"'{ws.title}'!$B${i}")
    nota = len(U3_PARAMETROS) + 3
    notas = [
        "A escolha dos dias e das amostras que entram na linha central fica nas abas Gráfico p e Gráfico c (coluna amarela).",
        "As outras abas usam estas células pelos nomes da terceira coluna.",
    ]
    for j, texto in enumerate(notas):
        ws.cell(nota + j, 1, texto)
    _larguras(ws, {"A": 62, "B": 10, "C": 20, "D": 66})


def _u3_dados(wb: Workbook, dias: list[u3.Dia], amostras: list[u3.Amostra]) -> None:
    ws = wb.create_sheet("Dados")
    _cabecalho(ws, 1, ["dia", "data", "inspecionados", "defeituosos", "", "amostra", "data", "defeitos"])
    for i, d in enumerate(dias, start=2):
        ws.cell(i, 1, d.numero)
        ws.cell(i, 2, d.data)
        ws.cell(i, 3, d.inspecionados)
        ws.cell(i, 4, d.defeituosos)
    for i, a in enumerate(amostras, start=2):
        ws.cell(i, 6, a.numero)
        ws.cell(i, 7, a.data)
        ws.cell(i, 8, a.defeitos)
    ws.cell(max(len(dias), len(amostras)) + 3, 1,
            f"Colunas A a D: um dia de inspeção final por linha. Colunas F a H: uma amostra de {D.U3_SHAFTS_PER_SAMPLE} eixos por linha.")
    ws.freeze_panes = "A2"
    _larguras(ws, {"A": 8, "B": 12, "C": 15, "D": 13, "E": 3, "F": 10, "G": 12, "H": 10})


def _u3_entrada_usar(ws, coluna: str, primeira: int, ultima: int) -> None:
    """Yellow 0/1 input column "Usar no cálculo", validated."""
    validacao = DataValidation(type="whole", operator="between", formula1="0", formula2="1", allow_blank=False,
                               showErrorMessage=True, errorTitle="Valor inválido", error="Informe 1 (usar) ou 0 (retirar).")
    ws.add_data_validation(validacao)
    validacao.add(f"{coluna}{primeira}:{coluna}{ultima}")
    for i in range(primeira, ultima + 1):
        ws[f"{coluna}{i}"].fill = ENTRADA_FILL


def _u3_grafico_p(wb: Workbook, k: int) -> None:
    ws = wb.create_sheet("Gráfico p")
    h, p = U3_CABECALHO, U3_PRIMEIRA
    u = p + k - 1
    ws.cell(1, 1, "Gráfico p: fração de eixos defeituosos por dia, com limites próprios para cada dia").font = NEGRITO
    ws.cell(2, 1, "Coluna amarela: 1 usa o dia no cálculo da linha central, 0 retira. Células vermelhas: pontos que dão sinal.")
    col_n, col_d, col_usar = f"$D${p}:$D${u}", f"$E${p}:$E${u}", f"$C${p}:$C${u}"
    resumo = [
        ("Dias usados no cálculo, m", f"=SUM(C{p}:C{u})", INT),
        ("Eixos inspecionados nos dias usados, Σ nᵢ", f"=SUMIF({col_usar},1,{col_n})", INT),
        ("Eixos defeituosos nos dias usados, Σ Dᵢ", f"=SUMIF({col_usar},1,{col_d})", INT),
        ("Fração defeituosa média, p̄ = Σ Dᵢ / Σ nᵢ", "=B5/B4", "0.00000"),
        ("Tamanho médio da amostra dos dias usados, n̄", "=B4/B3", "0.00"),
        ("Menor min{n·p̄, n(1 − p̄)} entre todos os dias", f"=MIN({col_n})*MIN(B6,1-B6)", "0.00"),
        ("Atende ao mínimo da aproximação normal? (1 = sim)", "=IF(B8>=NP_MIN,1,0)", INT),
        ("n a partir do qual o LIC passa de zero, 9(1 − p̄)/p̄", "=K_SIGMA^2*(1-B6)/B6", "0.00"),
        ("Dias além dos limites (regra 1)", f"=SUM(M{p}:M{u})", INT),
    ]
    for i, (rotulo, formula, fmt) in enumerate(resumo, start=3):
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    _cabecalho(ws, h, ["Dia", "Data", "Usar no cálculo (1/0)", "Inspecionados nᵢ", "Defeituosos Dᵢ", "Fração p̂ᵢ",
                       "LC = p̄", "Desvio-padrão σᵢ", "LIC calculado", "LIC (mínimo 0)", "LSC", "z do dia",
                       "Fora (regra 1)"])
    ws.row_dimensions[h].height = 32
    for i in range(p, u + 1):
        d = i - p + 2  # row in the data sheet
        ws.cell(i, 1, f"=Dados!A{d}")
        ws.cell(i, 2, f"=Dados!B{d}")
        ws.cell(i, 3, 1).number_format = INT
        ws.cell(i, 4, f"=Dados!C{d}").number_format = INT
        ws.cell(i, 5, f"=Dados!D{d}").number_format = INT
        ws.cell(i, 6, f"=E{i}/D{i}").number_format = PCT2
        ws.cell(i, 7, "=$B$6").number_format = PCT2
        ws.cell(i, 8, f"=SQRT(G{i}*(1-G{i})/D{i})").number_format = "0.00000"
        ws.cell(i, 9, f"=G{i}-K_SIGMA*H{i}").number_format = "0.00000"
        ws.cell(i, 10, f"=MAX(0,I{i})").number_format = PCT2
        ws.cell(i, 11, f"=G{i}+K_SIGMA*H{i}").number_format = PCT2
        ws.cell(i, 12, f"=(F{i}-G{i})/H{i}").number_format = Z
        ws.cell(i, 13, f"=IF(OR(F{i}<J{i},F{i}>K{i}),1,0)").number_format = INT
    _u3_entrada_usar(ws, "C", p, u)
    _u2_marcar_sinais(ws, f"F{p}:F{u}", f"$M{p}=1")
    _u2_marcar_sinais(ws, f"M{p}:M{u}", f"M{p}=1")
    ws.cell(u + 2, 1, ("p̄ é o total de defeituosos dividido pelo total de inspecionados dos dias usados, e não a média das frações"
                       " diárias. O LIC calculado pode dar negativo; como uma fração não é negativa, o limite usado é zero."))
    ws.cell(u + 3, 1, ("O dia retirado do cálculo continua na tabela e no gráfico, e é comparado com os limites calculados sem ele."))
    chart = LineChart()
    chart.title = "Gráfico p: fração defeituosa de cada dia"
    chart.x_axis.title = "Dia"
    chart.y_axis.title = "Eixos defeituosos (% dos inspecionados)"
    chart.y_axis.number_format = "0%"
    for col in (6, 7, 10, 11):
        chart.add_data(Reference(ws, min_col=col, min_row=h, max_row=u), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=p, max_row=u))
    _u2_linha_grafico(chart, (("595959", None), ("C00000", "dash"), ("C00000", "dash")))
    chart.height, chart.width = 8, 22
    chart.legend.position = "b"
    _sem_cantos(chart)
    ws.add_chart(chart, "D2")
    ws.freeze_panes = f"A{p}"
    _larguras(ws, {"A": 50, "B": 12, "C": 12, "D": 13, "E": 12, "F": 10, "G": 10, "H": 12, "I": 12, "J": 11,
                   "K": 10, "L": 9, "M": 10})


def _u3_grafico_c(wb: Workbook, m: int) -> None:
    ws = wb.create_sheet("Gráfico c")
    h, p = U3_CABECALHO, U3_PRIMEIRA
    u = p + m - 1
    ws.cell(1, 1, f"Gráfico c: defeitos de superfície por amostra de {D.U3_SHAFTS_PER_SAMPLE} eixos").font = NEGRITO
    ws.cell(2, 1, "Coluna amarela: 1 usa a amostra no cálculo da linha central, 0 retira. Células vermelhas: pontos que dão sinal.")
    resumo = [
        ("Amostras usadas no cálculo, m", f"=SUM(C{p}:C{u})", INT),
        ("Defeitos nas amostras usadas, Σ cᵢ", f"=SUMIF($C${p}:$C${u},1,$D${p}:$D${u})", INT),
        ("Média de defeitos por amostra, c̄ = Σ cᵢ / m", "=B4/B3", "0.00000"),
        ("Desvio-padrão, √c̄", "=SQRT(B5)", "0.00000"),
        ("LSC = c̄ + 3√c̄", "=B5+K_SIGMA*B6", "0.0000"),
        ("LIC calculado = c̄ − 3√c̄", "=B5-K_SIGMA*B6", "0.0000"),
        ("LIC (mínimo 0)", "=MAX(0,B8)", "0.0000"),
        ("c̄ atende ao mínimo da aproximação normal? (1 = sim)", "=IF(B5>=MEDIA_MIN_POISSON,1,0)", INT),
        ("Amostras além dos limites (regra 1)", f"=SUM(I{p}:I{u})", INT),
    ]
    for i, (rotulo, formula, fmt) in enumerate(resumo, start=3):
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    _cabecalho(ws, h, ["Amostra", "Data", "Usar no cálculo (1/0)", "Defeitos cᵢ", "LC = c̄", "LIC", "LSC", "z da amostra",
                       "Fora (regra 1)"])
    ws.row_dimensions[h].height = 32
    for i in range(p, u + 1):
        d = i - p + 2
        ws.cell(i, 1, f"=Dados!F{d}")
        ws.cell(i, 2, f"=Dados!G{d}")
        ws.cell(i, 3, 1).number_format = INT
        ws.cell(i, 4, f"=Dados!H{d}").number_format = INT
        ws.cell(i, 5, "=$B$5").number_format = "0.0000"
        ws.cell(i, 6, "=$B$9").number_format = "0.0000"
        ws.cell(i, 7, "=$B$7").number_format = "0.0000"
        ws.cell(i, 8, f"=(D{i}-E{i})/$B$6").number_format = Z
        ws.cell(i, 9, f"=IF(OR(D{i}<F{i},D{i}>G{i}),1,0)").number_format = INT
    _u3_entrada_usar(ws, "C", p, u)
    _u2_marcar_sinais(ws, f"D{p}:D{u}", f"$I{p}=1")
    _u2_marcar_sinais(ws, f"I{p}:I{u}", f"I{p}=1")
    ws.cell(u + 2, 1, ("As contagens são números inteiros: com LSC não inteiro, uma amostra dá sinal quando o número de defeitos é"
                       " maior que o LSC. Com c̄ abaixo de 9, o LIC calculado é negativo e o limite usado é zero."))
    chart = LineChart()
    chart.title = "Gráfico c: defeitos de cada amostra"
    chart.x_axis.title = "Amostra"
    chart.y_axis.title = "Defeitos na amostra"
    chart.y_axis.number_format = "0"
    for col in (4, 5, 6, 7):
        chart.add_data(Reference(ws, min_col=col, min_row=h, max_row=u), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=p, max_row=u))
    _u2_linha_grafico(chart, (("595959", None), ("C00000", "dash"), ("C00000", "dash")))
    chart.height, chart.width = 8, 22
    chart.legend.position = "b"
    _sem_cantos(chart)
    ws.add_chart(chart, "D2")
    ws.freeze_panes = f"A{p}"
    _larguras(ws, {"A": 52, "B": 12, "C": 12, "D": 12, "E": 10, "F": 10, "G": 10, "H": 12, "I": 12})


def planilha_u3(dias: list[u3.Dia] | None = None, amostras: list[u3.Amostra] | None = None) -> Workbook:
    """Unit 3 workbook: data, p chart with limits for each day, c chart, signal flags."""
    dias = u3.carregar_defeituosos() if dias is None else dias
    amostras = u3.carregar_defeitos() if amostras is None else amostras
    wb = Workbook()
    _u3_leia_me(wb, len(dias), len(amostras))
    _u3_parametros(wb)
    _u3_dados(wb, dias, amostras)
    _u3_grafico_p(wb, len(dias))
    _u3_grafico_c(wb, len(amostras))
    return wb


# --- Unit 4 -------------------------------------------------------------------------

# Layout of the Unit 4 sheets. The tests read the cells through these constants.
U4_EST_CABECALHO, U4_EST_PRIMEIRA = 20, 21  # stability sheet: header row and first subgroup row
U4_E_SE_MEDIA, U4_E_SE_SIGMA = 3, 4  # "E se" sheet: rows of the two inputs
U4_NIVEL_PADRAO = 0.95  # confidence level of the interval for Cpk (NIST/SEMATECH 6.1.6)
# "E se" defaults: the study's mean and sigma on the grid of the page's sliders (cep.u4 and the unit text).
U4_E_SE_MEDIA_PADRAO, U4_E_SE_SIGMA_PADRAO = 25.0074, 0.01176

# (label, cell name, value, number format, origin text, is an input)
U4_PARAMETROS = [
    ("Valor nominal (mm)", "NOMINAL", D.NOMINAL_MM, MM, "Desenho do cliente", True),
    ("Limite inferior de especificação, LIE (mm)", "LIE", D.LSL_MM, MM, "Desenho do cliente", True),
    ("Limite superior de especificação, LSE (mm)", "LSE", D.USL_MM, MM, "Desenho do cliente", True),
    ("Cpk exigido pelo contrato", "CPK_CONTRATO", u4.CPK_CONTRATO, Z,
     "Exigência do caso da unidade (inventada para o curso); 1,33 é um valor de referência que o Minitab diz ser usado por muitas indústrias", True),
    ("Nível de confiança do intervalo do Cpk", "NIVEL", U4_NIVEL_PADRAO, "0.00",
     "NIST/SEMATECH, seção 6.1.6 (aproximação para n ≥ 25)", True),
    ("A₂ (n = 5)", "K_A2", u2.A2, "0.000", "NIST/SEMATECH, seção 6.3.2.1; recalculado nos testes do curso", False),
    ("D₃ (n = 5)", "K_D3", u2.D3, "0.000", "NIST/SEMATECH, seção 6.3.2.1", False),
    ("D₄ (n = 5)", "K_D4", u2.D4, "0.000", f"1 + 3·d₃/d₂ ≈ 2,1145, recalculado nos testes (o NIST imprime {br(u2.D4_NIST, 3)})", False),
    ("d₂ (n = 5)", "K_D2", u2.D2, "0.000", "Média da amplitude de 5 valores normais padrão; recalculado nos testes do curso", False),
]


def _u4_leia_me(wb: Workbook, k: int) -> None:
    ws = wb.active
    ws.title = "Leia-me"
    linhas = [
        ("Controle Estatístico de Processos · Unidade 4: Capacidade do processo (Cp e Cpk)", TITULO),
        ("Planilha de apoio da unidade (sem macros; funciona no Excel e no LibreOffice Calc).", None),
        ("", None),
        ("Para que serve", NEGRITO),
        (("Refazer, com fórmulas visíveis, os cálculos dos Exemplos 1, 2 e 4: verificar a estabilidade do processo com o"
          " gráfico X̄-R, calcular Cp, Cpu, Cpl, Cpk, Pp e Ppk, estimar a fração fora da especificação em ppm com o modelo"
          " normal e o intervalo aproximado do Cpk. Os resultados se atualizam quando você muda um dado ou uma célula amarela."), None),
        ("", None),
        ("De onde vêm os dados", NEGRITO),
        ((f"Diâmetro (mm) dos eixos da Usinagem Horizonte, fábrica fictícia do curso: {k} subgrupos de"
          f" {D.U4_SUBGROUP_SIZE} eixos, um por hora, do estudo de capacidade. Os dados são simulados e são os mesmos do"
          " arquivo dados/u4_capacidade.csv."), None),
        ("", None),
        ("Abas", NEGRITO),
        (("Parâmetros: valor nominal, limites de especificação, Cpk do contrato, nível de confiança e constantes das tabelas."
          " As células em amarelo podem ser alteradas; as cinzas são constantes."), None),
        ("Dados: os diâmetros dos subgrupos (um subgrupo por linha).", None),
        (("Estabilidade: média e amplitude de cada subgrupo, limites do gráfico X̄-R calculados com todos os subgrupos e dois"
          " gráficos. Colunas de sinal: Fora X̄ e Fora R (regra 1) e Regra 2, 3 e 4 (sequências, só para X̄). 1 = sinal."
          " A célula Processo estável? vale 1 quando nenhum subgrupo dá sinal."), None),
        (("Capacidade: Cp, Cpu, Cpl e Cpk com σ̂ = R̄/d₂ (variação dentro dos subgrupos); Pp, Ppu, Ppl e Ppk com o desvio-padrão"
          " s de todos os valores; fração fora da especificação em ppm; intervalo aproximado do Cpk; comparação com o contrato."), None),
        ("E se: digite uma média e um desvio-padrão e veja os índices e os ppm, sem mexer nos dados.", None),
        ("", None),
        ("Atenção", NEGRITO),
        (("Os índices só valem para um processo estável. A planilha calcula os índices mesmo quando a aba Estabilidade mostra"
          " sinais; leia a célula Processo estável? antes de usá-los. A fração em ppm supõe dados normais."), None),
        ("", None),
        ("Experimente", NEGRITO),
        (("Na aba E se, digite 25,000 na média: o Cpk fica igual ao Cp, como no Exemplo 4. Depois, volte a média para 25,0074 e"
          " digite no desvio-padrão o valor da linha Desvio-padrão máximo para o Cpk do contrato (arredondado para baixo, para o"
          " valor mostrado atender ao contrato): o Cpk chega a 1,33, como no Exemplo 4."), None),
        ("", None),
        ("Dica", NEGRITO),
        (("Clique em uma célula calculada para ver a fórmula. No Excel em português, as funções aparecem com os nomes em"
          " português: SOMA, MÉDIA, MÁXIMO, MÍNIMO, ARREDONDAR.PARA.BAIXO, ABS, RAIZ, SE, OU, E, CONT.NÚM, CONT.SE, DESVPAD.A, DIST.NORMP.N"
          " e INV.NORMP.N."), None),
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


def _u4_parametros(wb: Workbook) -> None:
    ws = wb.create_sheet("Parâmetros")
    _cabecalho(ws, 1, ["Parâmetro", "Valor", "Nome da célula", "Origem"])
    for i, (rotulo, nome, valor, fmt, origem, entrada) in enumerate(U4_PARAMETROS, start=2):
        ws.cell(i, 1, rotulo)
        c = ws.cell(i, 2, valor)
        c.number_format = fmt
        c.fill = ENTRADA_FILL if entrada else CONSTANTE_FILL
        ws.cell(i, 3, nome)
        ws.cell(i, 4, origem)
        wb.defined_names[nome] = DefinedName(nome, attr_text=f"'{ws.title}'!$B${i}")
    linha_nivel = 2 + [p[1] for p in U4_PARAMETROS].index("NIVEL")
    validacao = DataValidation(type="decimal", operator="between", formula1="0.5", formula2="0.999", allow_blank=False,
                               showErrorMessage=True, errorTitle="Valor inválido", error="Informe um número de 0,5 a 0,999.")
    ws.add_data_validation(validacao)
    validacao.add(f"B{linha_nivel}")
    nota = len(U4_PARAMETROS) + 3
    notas = [
        (f"Especificação do cliente: {br(D.NOMINAL_MM, 3)} ± {br(D.USL_MM - D.NOMINAL_MM, 3)} mm. Ela vale para cada eixo"
         " e não entra nos limites de controle."),
        "As constantes valem para subgrupos de 5 eixos (gráfico X̄-R).",
        "As outras abas usam estas células pelos nomes da terceira coluna.",
    ]
    for j, texto in enumerate(notas):
        ws.cell(nota + j, 1, texto)
    _larguras(ws, {"A": 46, "B": 12, "C": 16, "D": 100})


def _u4_dados(wb: Workbook, sub: list[u2.Subgrupo]) -> None:
    ws = wb.create_sheet("Dados")
    n = D.U4_SUBGROUP_SIZE
    _cabecalho(ws, 1, ["subgrupo", "data_hora"] + [f"x{j}" for j in range(1, n + 1)])
    for i, s in enumerate(sub, start=2):
        ws.cell(i, 1, s.numero)
        ws.cell(i, 2, s.data_hora)
        for j, v in enumerate(s.valores):
            ws.cell(i, 3 + j, v).number_format = MM
    ws.cell(len(sub) + 3, 1, "x1 a x5: diâmetros (mm) dos cinco eixos do subgrupo, na ordem de produção.")
    ws.freeze_panes = "A2"
    _larguras(ws, {"A": 10, "B": 17, "C": 9, "D": 9, "E": 9, "F": 9, "G": 9})


def _u4_estabilidade(wb: Workbook, k: int) -> None:
    ws = wb.create_sheet("Estabilidade")
    h, p = U4_EST_CABECALHO, U4_EST_PRIMEIRA
    u = p + k - 1
    ws.cell(1, 1, "Estabilidade: gráfico X̄-R com limites calculados com todos os subgrupos do estudo (Fase I)").font = NEGRITO
    ws.cell(2, 1, "Células vermelhas: pontos que dão sinal. Os índices da aba Capacidade só valem se Processo estável? for 1.")
    col_xb, col_r = f"$C${p}:$C${u}", f"$D${p}:$D${u}"
    resumo = [
        ("Subgrupos, k", f"=COUNT(A{p}:A{u})", INT),
        ("Soma das médias, Σ x̄ᵢ (mm)", f"=SUM({col_xb})", MM4),
        ("Soma das amplitudes, Σ Rᵢ (mm)", f"=SUM({col_r})", MM),
        ("Média das médias, x̿ (mm)", "=B4/B3", "0.000000"),
        ("Amplitude média, R̄ (mm)", "=B5/B3", "0.00000"),
        ("Desvio-padrão dos eixos, σ̂ = R̄ / d₂ (mm)", "=B7/K_D2", "0.00000"),
        ("Desvio-padrão das médias, A₂R̄ / 3 (mm)", "=K_A2*B7/3", "0.00000"),
        ("LSC do gráfico X̄ = x̿ + A₂R̄ (mm)", "=B6+K_A2*B7", MM4),
        ("LIC do gráfico X̄ = x̿ − A₂R̄ (mm)", "=B6-K_A2*B7", MM4),
        ("LSC do gráfico R = D₄R̄ (mm)", "=K_D4*B7", MM4),
        ("LIC do gráfico R = D₃R̄ (mm)", "=K_D3*B7", MM4),
        ("Subgrupos além dos limites do gráfico X̄ (regra 1)", f"=SUM(L{p}:L{u})", INT),
        ("Subgrupos além do LSC do gráfico R", f"=SUM(M{p}:M{u})", INT),
        ("Sinais das regras 2, 3 e 4 (gráfico X̄)", f"=SUM(N{p}:P{u})", INT),
        ("Processo estável? (1 = nenhum sinal)", "=IF(B14+B15+B16=0,1,0)", INT),
    ]
    for i, (rotulo, formula, fmt) in enumerate(resumo, start=3):
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    ws.cell(18, 1, "Os limites usam todos os subgrupos: o estudo é uma Fase I de um único período.")
    _cabecalho(ws, h, ["Subgrupo", "Data e hora", "X̄ (mm)", "R (mm)", "LC X̄", "LIC X̄", "LSC X̄", "LC R", "LIC R",
                       "LSC R", "z da média", "Fora X̄ (regra 1)", "Fora R", "Regra 2", "Regra 3", "Regra 4"])
    ws.row_dimensions[h].height = 32
    for i in range(p, u + 1):
        d = i - p + 2  # row in the data sheet
        ws.cell(i, 1, f"=Dados!A{d}")
        ws.cell(i, 2, f"=Dados!B{d}")
        ws.cell(i, 3, f"=AVERAGE(Dados!C{d}:G{d})").number_format = MM4
        ws.cell(i, 4, f"=MAX(Dados!C{d}:G{d})-MIN(Dados!C{d}:G{d})").number_format = MM
        ws.cell(i, 5, "=$B$6").number_format = MM4
        ws.cell(i, 6, "=$B$11").number_format = MM4
        ws.cell(i, 7, "=$B$10").number_format = MM4
        ws.cell(i, 8, "=$B$7").number_format = MM4
        ws.cell(i, 9, "=$B$13").number_format = MM4
        ws.cell(i, 10, "=$B$12").number_format = MM4
        ws.cell(i, 11, f"=(C{i}-$B$6)/$B$9").number_format = Z
        ws.cell(i, 12, f"=IF(OR(C{i}<F{i},C{i}>G{i}),1,0)").number_format = INT
        ws.cell(i, 13, f"=IF(OR(D{i}<I{i},D{i}>J{i}),1,0)").number_format = INT
        for col, f in zip((14, 15, 16), _u2_regras_formulas("K", i, p)):
            ws.cell(i, col, f).number_format = INT
    _u2_marcar_sinais(ws, f"C{p}:C{u}", f"$L{p}=1")
    _u2_marcar_sinais(ws, f"D{p}:D{u}", f"$M{p}=1")
    _u2_marcar_sinais(ws, f"L{p}:P{u}", f"L{p}=1")
    nota = u + 2
    ws.cell(nota, 1, ("Regra 2: dois de três pontos além de 2 desvios-padrão, do mesmo lado. Regra 3: quatro de cinco além de 1"
                      " desvio-padrão, do mesmo lado. Regra 4: oito seguidos do mesmo lado da linha central."))
    ws.cell(nota + 1, 1, ("O desvio-padrão da média é o da coluna z. O sinal vai para o ponto que completa o padrão, e esse ponto"
                          " precisa estar além da linha da regra. As regras 2 a 4 valem só para o gráfico X̄."))
    cats = Reference(ws, min_col=1, min_row=p, max_row=u)
    for ancora, titulo, colunas, eixo in (
        ("D2", "Gráfico X̄: média de cada subgrupo", (3, 5, 6, 7), "Média do subgrupo (mm)"),
        ("K2", "Gráfico R: amplitude de cada subgrupo", (4, 8, 9, 10), "Amplitude (mm)"),
    ):
        chart = LineChart()
        chart.title = titulo
        chart.x_axis.title = "Subgrupo"
        chart.y_axis.title = eixo
        chart.y_axis.number_format = MM
        for col in colunas:
            chart.add_data(Reference(ws, min_col=col, min_row=h, max_row=u), titles_from_data=True)
        chart.set_categories(cats)
        _u2_linha_grafico(chart, (("595959", None), ("C00000", "dash"), ("C00000", "dash")))
        chart.height, chart.width = 7.5, 12.5
        chart.legend.position = "b"
        _sem_cantos(chart)
        ws.add_chart(chart, ancora)
    ws.freeze_panes = f"A{p}"
    _larguras(ws, {"A": 50, "B": 17, **{c: 11 for c in "CDEFGHIJK"}, "L": 13, "M": 9, "N": 9, "O": 9, "P": 9})


# Rows of the capacity sheet: row -> (label, formula, number format); no formula = section heading.
# The stability sheet holds the subgroup statistics; ``{dados}`` is the range of the 125 diameters.
U4_CAP_LINHAS: dict[int, tuple[str, str | None, str]] = {
    4: ("Estimativas", None, ""),
    5: ("Estabilidade: processo estável? (1 = sim)", "=Estabilidade!B17", INT),
    6: ("Número de eixos, n", "=COUNT({dados})", INT),
    7: ("Média geral, x̿ (mm)", "=Estabilidade!B6", "0.000000"),
    8: ("Amplitude média, R̄ (mm)", "=Estabilidade!B7", "0.00000"),
    9: ("σ̂ dentro dos subgrupos = R̄ / d₂ (mm)", "=B8/K_D2", "0.00000"),
    10: ("Desvio-padrão s de todos os valores (mm)", "=_xlfn.STDEV.S({dados})", "0.00000"),
    12: ("Índices com σ̂ = R̄ / d₂", None, ""),
    13: ("Cp = (LSE − LIE) / 6σ̂", "=(LSE-LIE)/(6*B9)", Z),
    14: ("Cpu = (LSE − x̿) / 3σ̂", "=(LSE-B7)/(3*B9)", "0.0000"),
    15: ("Cpl = (x̿ − LIE) / 3σ̂", "=(B7-LIE)/(3*B9)", "0.0000"),
    16: ("Cpk = mín(Cpu, Cpl)", "=MIN(B14,B15)", "0.0000"),
    17: ("k = |centro da especificação − x̿| / (tolerância / 2)", "=ABS((LSE+LIE)/2-B7)/((LSE-LIE)/2)", "0.0000"),
    18: ("Conferência: Cp (1 − k)", "=B13*(1-B17)", "0.0000"),
    19: ("Fração da tolerância ocupada por 6σ̂, 1 / Cp", "=1/B13", PCT2),
    21: ("Fração fora da especificação, modelo normal e σ̂ = R̄ / d₂", None, ""),
    22: ("z acima do LSE = (LSE − x̿) / σ̂", "=(LSE-B7)/B9", Z),
    23: ("z abaixo do LIE = (x̿ − LIE) / σ̂", "=(B7-LIE)/B9", Z),
    24: ("Acima do LSE (ppm)", "=1000000*(1-_xlfn.NORM.S.DIST(B22,TRUE))", "0.00"),
    25: ("Abaixo do LIE (ppm)", "=1000000*_xlfn.NORM.S.DIST(-B23,TRUE)", "0.00"),
    26: ("Total (ppm)", "=B24+B25", "0.00"),
    27: ("Eixos fora esperados entre os n medidos", "=B6*B26/1000000", "0.0000"),
    28: ("Eixos fora da especificação na amostra", '=COUNTIF({dados},"<"&LIE)+COUNTIF({dados},">"&LSE)', INT),
    30: ("Índices de desempenho com o desvio-padrão s de todos os valores", None, ""),
    31: ("Pp = (LSE − LIE) / 6s", "=(LSE-LIE)/(6*B10)", Z),
    32: ("Ppu = (LSE − x̿) / 3s", "=(LSE-B7)/(3*B10)", "0.0000"),
    33: ("Ppl = (x̿ − LIE) / 3s", "=(B7-LIE)/(3*B10)", "0.0000"),
    34: ("Ppk = mín(Ppu, Ppl)", "=MIN(B32,B33)", "0.0000"),
    35: ("Acima do LSE com s (ppm)", "=1000000*(1-_xlfn.NORM.S.DIST(3*B32,TRUE))", "0.00"),
    36: ("Abaixo do LIE com s (ppm)", "=1000000*_xlfn.NORM.S.DIST(-3*B33,TRUE)", "0.00"),
    38: ("Intervalo aproximado do Cpk (NIST/SEMATECH, seção 6.1.6; vale para n ≥ 25)", None, ""),
    39: ("z do nível de confiança", "=_xlfn.NORM.S.INV((1+NIVEL)/2)", "0.0000"),
    40: ("Meia-largura = z · √(1/(9n) + Cpk² / (2(n − 1)))", "=B39*SQRT(1/(9*B6)+B16^2/(2*(B6-1)))", "0.0000"),
    41: ("Limite inferior do Cpk", "=B16-B40", "0.0000"),
    42: ("Limite superior do Cpk", "=B16+B40", "0.0000"),
    44: ("Comparação com o contrato", None, ""),
    45: ("Cp passa do Cpk do contrato? (1 = sim)", "=IF(B13>=CPK_CONTRATO,1,0)", INT),
    46: ("Cpk atinge o do contrato? (1 = sim)", "=IF(B16>=CPK_CONTRATO,1,0)", INT),
    47: ("O valor do contrato está dentro do intervalo? (1 = sim)", "=IF(AND(B41<=CPK_CONTRATO,CPK_CONTRATO<=B42),1,0)", INT),
    48: ("Desvio-padrão máximo para o Cpk do contrato, com a média x̿ (mm; arredondado para baixo na 5ª casa)", "=ROUNDDOWN(MIN(LSE-B7,B7-LIE)/(3*CPK_CONTRATO),5)", "0.00000"),
}


def _u4_capacidade(wb: Workbook, k: int) -> None:
    ws = wb.create_sheet("Capacidade")
    n_dados = f"Dados!$C$2:$G${k + 1}"
    ws.cell(1, 1, "Capacidade: índices com σ̂ = R̄/d₂ (Cp, Cpk) e com o desvio-padrão de todos os valores (Pp, Ppk)").font = NEGRITO
    ws.cell(2, 1, "Só valem se o processo for estável (aba Estabilidade) e, para os ppm, se os dados forem normais.")
    for i, (rotulo, formula, fmt) in U4_CAP_LINHAS.items():
        ws.cell(i, 1, rotulo)
        if formula is not None:
            ws.cell(i, 2, formula.replace("{dados}", n_dados)).number_format = fmt
        else:
            ws.cell(i, 1).font = NEGRITO
    _larguras(ws, {"A": 62, "B": 14})


def _u4_e_se(wb: Workbook) -> None:
    ws = wb.create_sheet("E se")
    ws.cell(1, 1, "E se: índices de um processo normal com a média e o desvio-padrão que você digitar").font = NEGRITO
    ws.cell(2, 1, "Células amarelas: entradas. Os valores iniciais são os do estudo de junho (média e σ̂ = R̄/d₂), com 4 e 5 casas.")
    entradas = [
        (U4_E_SE_MEDIA, "Média do processo, μ (mm)", U4_E_SE_MEDIA_PADRAO, MM4),
        (U4_E_SE_SIGMA, "Desvio-padrão do processo, σ (mm)", U4_E_SE_SIGMA_PADRAO, "0.00000"),
    ]
    for i, rotulo, valor, fmt in entradas:
        ws.cell(i, 1, rotulo)
        c = ws.cell(i, 2, valor)
        c.number_format = fmt
        c.fill = ENTRADA_FILL
    validacao = DataValidation(type="decimal", operator="greaterThan", formula1="0", allow_blank=False,
                               showErrorMessage=True, errorTitle="Valor inválido",
                               error="O desvio-padrão deve ser maior que zero.")
    ws.add_data_validation(validacao)
    validacao.add(f"B{U4_E_SE_SIGMA}")
    saidas = [
        (6, "Cp", "=(LSE-LIE)/(6*B4)", Z),
        (7, "Cpu", "=(LSE-B3)/(3*B4)", "0.0000"),
        (8, "Cpl", "=(B3-LIE)/(3*B4)", "0.0000"),
        (9, "Cpk", "=MIN(B7,B8)", "0.0000"),
        (10, "z acima do LSE", "=(LSE-B3)/B4", Z),
        (11, "z abaixo do LIE", "=(B3-LIE)/B4", Z),
        (12, "Acima do LSE (ppm)", "=1000000*(1-_xlfn.NORM.S.DIST(B10,TRUE))", "0.00"),
        (13, "Abaixo do LIE (ppm)", "=1000000*_xlfn.NORM.S.DIST(-B11,TRUE)", "0.00"),
        (14, "Total (ppm)", "=B12+B13", "0.00"),
        (15, "Fração da tolerância ocupada por 6σ, 1 / Cp", "=1/B6", PCT2),
        (16, "Desvio-padrão máximo para o Cpk do contrato, com esta média (mm; arredondado para baixo na 5ª casa)", "=ROUNDDOWN(MIN(LSE-B3,B3-LIE)/(3*CPK_CONTRATO),5)", "0.00000"),
        (17, "Cpk atinge o do contrato? (1 = sim)", "=IF(B9>=CPK_CONTRATO,1,0)", INT),
    ]
    for i, rotulo, formula, fmt in saidas:
        ws.cell(i, 1, rotulo)
        ws.cell(i, 2, formula).number_format = fmt
    _larguras(ws, {"A": 58, "B": 14})


def planilha_u4(sub: list[u2.Subgrupo] | None = None) -> Workbook:
    """Unit 4 workbook: data, X-bar/R stability check, capacity indices, performance indices, ppm, "E se"."""
    sub = u4.carregar() if sub is None else sub
    wb = Workbook()
    _u4_leia_me(wb, len(sub))
    _u4_parametros(wb)
    _u4_dados(wb, sub)
    _u4_estabilidade(wb, len(sub))
    _u4_capacidade(wb, len(sub))
    _u4_e_se(wb)
    return wb


PLANILHAS = {U1_ARQUIVO: planilha_u1, U2_ARQUIVO: planilha_u2, U3_ARQUIVO: planilha_u3, U4_ARQUIVO: planilha_u4}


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
