"""The Unit 4 text quotes numbers in places Python cannot fill in (figure captions, alt text, LaTeX
formulas, the "Para quem programa" box). These tests check them against ``cep.u4`` and the data, and
check the pieces the page must keep (the simulation anchor, the PDF note, the spreadsheet link, the
answer key, the asserts of the setup cell).

The simulation's logic (normal tail areas, the indices, the Cpk estimated from draws, percentiles) is
plain JavaScript inside the page; ``test_simulation_*`` run it in Node and compare it with ``cep.u4``.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import math
import random
import re
import shutil
import statistics
import subprocess
import sys
import types
from pathlib import Path

import pytest

from cep import datasets as D
from cep import fmt, u2, u4

RAIZ = Path(__file__).resolve().parent.parent
QMD = RAIZ / "unidades" / "04-capacidade.qmd"
TEXTO = QMD.read_text(encoding="utf-8")


def opcao(label: str, nome: str) -> str:
    """Value of a ``#| nome:`` chunk option of the code cell with ``#| label: <label>``."""
    bloco = re.search(rf"```\{{python\}}\n#\| label: {re.escape(label)}\n(.*?)```", TEXTO, re.S)
    assert bloco, label
    m = re.search(rf"^#\| {nome}: (?:\"(.*)\"|'(.*)')$", bloco.group(1), re.M)
    assert m, f"{label}: no {nome}"
    return m.group(1) if m.group(1) is not None else m.group(2)


def secao(inicio: str, fim: str) -> str:
    return TEXTO[TEXTO.index(inicio):TEXTO.index(fim)]


def celulas_python() -> list[str]:
    return re.findall(r"```\{python\}\n(.*?)```", TEXTO, re.S)


FIGURAS = ["fig-u4-xbar-r", "fig-u4-cp-cpk", "fig-u4-histograma"]


@pytest.fixture(scope="module")
def est():
    return u4.estudo(u4.carregar())


# --- figures: captions and alt text ----------------------------------------------------------


def test_every_figure_has_caption_and_alt_text_and_a_function():
    # cep.figuras needs matplotlib (site dependencies), so look the functions up in its source
    funcoes = set(re.findall(r"^def (\w+)\(", (RAIZ / "cep" / "figuras.py").read_text(encoding="utf-8"), re.M))
    for label in FIGURAS:
        assert len(opcao(label, "fig-cap")) > 40 and len(opcao(label, "fig-alt")) > 80
        nome = "u4_" + label.removeprefix("fig-u4-").replace("-", "_")
        assert nome in funcoes and f"F.{nome}()" in TEXTO


def test_control_chart_caption_and_alt_text_facts(est):
    cap, alt = opcao("fig-u4-xbar-r", "fig-cap"), opcao("fig-u4-xbar-r", "fig-alt")
    assert f"dos {est.lim.k} subgrupos do estudo" in cap and f"com os {est.lim.k} subgrupos" in cap
    assert est.fora_x == [] and est.fora_r == [] and est.regras == {1: [], 2: [], 3: [], 4: []}
    assert "Nenhum ponto passa dos limites" in cap and "as regras de sequência não dão sinal" in cap
    medias = est.medias
    assert "de 1 a 25" in alt and len(medias) == 25
    assert f"a mais alta é a do subgrupo {medias.index(max(medias)) + 1}" in alt
    assert f"a mais baixa, logo em seguida, a do subgrupo {medias.index(min(medias)) + 1}" in alt
    assert medias.index(min(medias)) == medias.index(max(medias)) + 1
    assert "todas entre os limites de controle" in alt and "todas abaixo dele" in alt


def test_cp_cpk_caption_and_alt_text_facts(est):
    cap, alt = opcao("fig-u4-cp-cpk", "fig-cap"), opcao("fig-u4-cp-cpk", "fig-alt")
    cen = u4.indices(D.NOMINAL_MM, est.lim.sigma)
    assert fmt.br(cen.cpk, 2) == "1,42" and fmt.br(est.dentro.cp, 2) == "1,42" and fmt.br(est.dentro.cpk, 2) == "1,21"
    assert "Cp e Cpk iguais, cerca de 1,42" in alt and "Cp de cerca de 1,42 e Cpk de cerca de 1,21" in alt
    assert "mais perto do LSE" in alt and est.dentro.cpu < est.dentro.cpl and est.lim.centro > D.NOMINAL_MM
    assert "centrado no nominal: Cp = Cpk" in cap and "o Cpk cai" in cap


def test_histogram_caption_and_alt_text_facts(est):
    cap, alt = opcao("fig-u4-histograma", "fig-cap"), opcao("fig-u4-histograma", "fig-alt")
    x = u4.valores(list(est.subgrupos))
    assert f"dos {len(x)} diâmetros" in cap and r"\bar{R}/d_2" in cap
    assert fmt.br(min(x), 3) == "24,986" and fmt.br(max(x), 3) == "25,038"
    assert "entre 24,986 e 25,038 mm" in alt and "de cerca de 24,94 a 25,06 mm" in alt
    # the bars sit a little to the right of the nominal, and nearer the LSE than the LIE
    assert est.lim.centro > D.NOMINAL_MM
    assert D.USL_MM - max(x) == pytest.approx(0.012) and min(x) - D.LSL_MM == pytest.approx(0.036)


def test_figure_source_uses_the_axis_range_the_alt_text_describes():
    fonte = (RAIZ / "cep" / "figuras.py").read_text(encoding="utf-8")
    f = fonte[fonte.index("def u4_histograma"):]
    assert "xx = np.linspace(24.94, 25.06, 600)" in f and "ax.set_xlim(xx[0], xx[-1])" in f


# --- the setup cell ties the text to the data -----------------------------------------------------


def test_setup_asserts_that_tie_the_text_to_the_data_are_kept():
    setup = celulas_python()[0]
    for trecho in ("assert est.fora_x == [] and est.fora_r == []", "assert est.regras == {1: [], 2: [], 3: [], 4: []}",
                   "assert est.fora_espec == []", "assert cap.cpu < cap.cpl", "assert cap.cpk < CONTRATO < cap.cp",
                   "assert est.s < lim.sigma and perf.cpk > cap.cpk", "assert (alto.numero, baixo.numero) == (19, 20)",
                   "assert regras_mar[1] == [19] and regras_mar[4]", "assert mar_cap.cpk > CONTRATO",
                   "assert ic[0] < CONTRATO < ic[1]", "assert N >= u4.NIST_N_ESTUDO", "assert cen.cpk > CONTRATO and 0.05 < reducao < 0.15",
                   'assert (br(cen.cpk, 2), br(cap.cpk, 2)) == ("1,42", "1,21")',
                   'assert (br(min(x), 3), br(max(x), 3)) == ("24,986", "25,038")',
                   "assert 6.5 < cap.ppm_total / cen.ppm_total < 7.5", "assert len(dias_estudo) == 2",
                   "assert len(c_estudo) == 2 and amostras[c_estudo[-1].numero] is a23"):
        assert trecho in setup, trecho
    ast.parse(setup)
    sim = next(c for c in celulas_python() if "SIM_MEDIA, SIM_SIGMA" in c)
    for trecho in ("assert (ix(sim.cp), ix(sim.cpk), cerca(sim.ppm_total)) == (ix(cap.cp), ix(cap.cpk), cerca(cap.ppm_total))",
                   "assert mm(sig_sim, 4) == mm(sig_req, 4)", "assert 0.05 < acima_k < acima_q3 < 0.5"):
        assert trecho in sim, trecho


def test_the_text_has_no_typed_copy_of_a_computed_number(est):
    """Limits, indices and sums are always inline ``{python}``: only a definition and a formula constant are typed."""
    fora_de_codigo = re.sub(r"```.*?```", "", TEXTO, flags=re.S)
    fora_de_codigo = re.sub(r"`\{python\}[^`]*`", "", fora_de_codigo)
    assert sorted(re.findall(r"\d+,\d+", fora_de_codigo)) == ["0,01", "1,96"], "a decimal is typed in the prose"
    assert "0,01% = 100 ppm" in TEXTO and round(u4.Z95, 2) == 1.96
    assert TEXTO.count(r"\pm 1{,}96\sqrt") == 1 and "1,96 ×" in TEXTO
    permitidos = {"2012", "2013", "2005", "2026", "100", "898"}  # reference years, "100 ppm" and the NIST URL
    assert set(re.findall(r"\d{3,}", fora_de_codigo)) <= permitidos
    proibidos = {str(est.n), f"{est.lim.rbar:.5f}", "1207", "1417"}
    assert not proibidos & set(re.findall(r"\d{3,}", fora_de_codigo))


# --- the table of rejects --------------------------------------------------------------------------


def test_table_of_rejects_formatting_matches_the_nist_rows():
    celula = next(c for c in celulas_python() if "#| output: asis" in c and "NIST_TABELA_LARGURAS" not in c and "TAB:" in c)
    ns = {"pct": fmt.pct, "br": fmt.br, "u4": u4, "TAB": [(w, w / 6, u4.rejeitos_centrado(w / 6)) for w in u4.NIST_TABELA_LARGURAS]}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(celula, ns)
    linhas = [l for l in buf.getvalue().splitlines() if l.startswith("| $")]
    assert [l.split("|")[3].strip() for l in linhas] == ["0,27%", "63,3 ppm", "0,6 ppm", "2 ppb"]
    assert [l.split("|")[2].strip() for l in linhas] == ["1,00", "1,33", "1,67", "2,00"]
    assert [l.split("|")[4].strip() for l in linhas] == ["100%", "75%", "60%", "50%"]
    # NIST rounds 10/6 down to 1.66 and prints 1.33; the caption of the table says so with numbers from u4
    assert "u4.NIST_TABELA_CP[2]" in buf.getvalue() or "1,66" in buf.getvalue()
    assert "64 ppm" in buf.getvalue()


# --- the questions and the answer key ----------------------------------------------------------------


def test_questions_counts_and_types():
    assert "4 horas" in TEXTO
    auto = secao("## Questões de autoestudo", "## Questões objetivas")
    obj = secao("## Questões objetivas", "## Gabarito")
    assert len(re.findall(r"^\*\*Questão \d\.", auto, re.M)) == 3
    assert len(re.findall(r"^\*\*Questão \d[ .(]", obj, re.M)) == 5
    assert "**Questão 4 (asserção e razão).**" in obj and "PORQUE" in obj


def test_answer_key_letters_and_the_option_they_point_to():
    chave = secao("### Questões objetivas", "## Resumo")
    letras = re.findall(r"^\*\*Questão (\d)\*\* \(objetivo[s]? [^)]*\)\. \*\*Resposta: (\w)\.\*\*", chave, re.M)
    assert letras == [("1", "b"), ("2", "a"), ("3", "a"), ("4", "c"), ("5", "c")]
    obj = secao("## Questões objetivas", "## Gabarito")
    q = {int(n): bloco for n, bloco in re.findall(r"\*\*Questão (\d)[^\n]*\n(.*?)(?=\n\*\*Questão |\Z)", obj, re.S)}
    assert len(q) == 5
    for n, bloco in q.items():  # five options each, a to e
        assert re.findall(r"^([a-e])\) ", bloco, re.M) == list("abcde"), n
    assert "b) `{python} ix(cap.cpk)`." in q[1] and "a) `{python} cerca(cap.ppm_acima)` ppm." in q[2]
    assert "a) Centralizar a média no nominal" in q[3] and "c) A asserção I é verdadeira, e a II é falsa." in q[4]
    assert "c) Nenhum dos dois descreve a capacidade do processo" in q[5]
    for n, bloco in q.items():  # the keyed option is the one marked correct in the commentary
        letra = dict((a, b) for a, b in letras)[str(n)]
        comentario = re.search(rf"\*\*Questão {n}\*\* \(objetivo[s]? [^)]*\)\. \*\*Resposta: {letra}\.\*\*(.*?)(?=\n\*\*Questão |\n### |\n## |\Z)", chave, re.S)
        assert comentario and re.findall(r"^- (\w)\) \*\*Correta\.\*\*", comentario.group(1), re.M) == [letra], n


def test_question_numbers_work_out_as_the_key_says(est):
    c, lim = est.dentro, est.lim
    # objective 3: option b (5% less sigma) does not reach the contract value; centring does
    assert u4.indices(lim.centro, 0.95 * lim.sigma).cpk < u4.CPK_CONTRATO < u4.indices(D.NOMINAL_MM, lim.sigma).cpk
    assert "Q3_RED = 0.05" in TEXTO
    # objective 2: the distractors are the centred Cp = 1 figure, the centred total, and Rbar used as sigma
    assert 1e6 * u4.rejeitos_centrado(1.0) > c.ppm_acima > u4.indices(D.NOMINAL_MM, lim.sigma).ppm_total
    # objective 1: only one option is the Cpk
    opcoes = [c.cp, c.cpk, c.cpl, (u4.LSE - lim.centro) / (6 * lim.sigma), (u4.LSE - lim.centro) / (3 * lim.rbar)]
    assert len({round(v, 2) for v in opcoes}) == 5
    # self-study 3: the small study has the minimum size for the NIST approximation but not the recommended one
    assert u4.NIST_N_APROX <= 6 * u4.N_SUBGRUPO < u4.NIST_N_ESTUDO if hasattr(u4, "N_SUBGRUPO") else True
    assert 6 * u2.N_SUBGRUPO == 30 >= u4.NIST_N_APROX and 30 < u4.NIST_N_ESTUDO
    # self-study 2: the one-sided index and the roughness numbers are typed in the setup cell
    assert "RA_MEDIA, RA_S, RA_LSE = 0.9, 0.15, 1.6" in TEXTO and "T2_MEDIA, T2_SIGMA = 25.030, 0.010" in TEXTO
    assert "Q3_K, Q3_CPK = 6, 1.40" in TEXTO


def test_hypothetical_numbers_are_marked_as_such_in_the_setup_cell():
    setup = celulas_python()[1]
    for trecho in ("(hypothetical)", "lathe 2 after maintenance"):
        assert trecho in setup, trecho
    assert "assert t2c.ppm_total < 1" in setup and "assert cpk25 > CONTRATO > ppk25" in setup


# --- page structure ---------------------------------------------------------------------------------------


def test_page_structure_and_placeholders_are_gone():
    assert "STUB" not in TEXTO and "ENGINEER" not in TEXTO and "Em construção" not in TEXTO and "Em breve" not in TEXTO
    posicoes = [TEXTO.index(f"\n## {t}") for t in (
        "Objetivos de aprendizagem", "Texto", "Exemplos resolvidos", "Simulação {#u4-simulacao}", "Planilha",
        "Questões de autoestudo", "Questões objetivas", "Gabarito comentado", "Resumo", "Referências {.unnumbered}")]
    assert posicoes == sorted(posicoes)
    assert "## Simulação {#u4-simulacao}" in TEXTO
    assert '{{< online "unidades/04-capacidade.html#u4-simulacao" >}}' in TEXTO
    assert '{{< online "planilhas/u4_capacidade.xlsx"' in TEXTO and "(../planilhas/u4_capacidade.xlsx)" in TEXTO
    assert TEXTO.count("```{ojs}") >= 8 and ".qmd)" not in TEXTO
    assert "## Para quem programa: os cálculos da unidade em Python" in TEXTO
    for arquivo in ("u4", "u2", "figuras"):
        assert f"github.com/guilherme-b-azevedo/controle-estatistico-de-processos/blob/main/cep/{arquivo}.py" in TEXTO
    assert "**O que vem depois.**" in TEXTO and "gage R&R" in TEXTO
    depois = TEXTO[TEXTO.index("**O que vem depois.**"):TEXTO.index("## Referências")]
    assert not re.search(r"\b20\d\d\b|semana|mês|meses|em breve", depois, re.I), "no dates or promises"


def test_the_story_does_not_claim_the_c_chart_period_had_ended():
    """DECISIONS 20 and 22: the study ran in parallel with Unit 3's daily c-chart sample."""
    assert "Nos mesmos dois dias, a amostra diária do gráfico c da Unidade 3" in TEXTO
    assert "só apareceria no dia seguinte" in TEXTO


def test_pdf_note_and_help_text_of_the_simulation_section():
    html = secao("## Simulação {#u4-simulacao}", '::: {.content-visible unless-format="html"}')
    assert html.count('::: {.content-visible when-format="html"}') == 1
    assert "barras vermelhas" in html and "só o botão sorteia novas amostras" in html
    assert "Inputs.range([sim_media_min, sim_media_max]" in html and "Inputs.range([sim_sigma_min, sim_sigma_max]" in html
    assert 'replace("-", "\\u2212")' in html


def test_guided_answers_are_computed_from_code():
    exploracao = secao("**Para explorar.**", '::: {.content-visible unless-format="html"}')
    assert len(re.findall(r"^\d\. ", exploracao, re.M)) == 3
    assert exploracao.count("*Resposta:*") == 3 and not re.findall(r"\d+,\d+", re.sub(r"`\{python\}[^`]*`", "", exploracao))
    for nome in ("faixa_k", "faixa_q3", "acima_k", "acima_q3", "sig_req", "cen.cpk", "reducao"):
        assert nome in exploracao, nome


def test_planilha_section_names_what_the_workbook_has():
    from cep import planilhas as P

    wb = P.planilha_u4()
    caixa = secao("## Planilha", '::: {.callout-tip collapse="true"}\n## Para quem programa')
    for aba in ("Leia-me", "Parâmetros", "Dados", "Estabilidade", "Capacidade", "E se"):
        assert aba in wb.sheetnames and f"**{aba}**" in caixa, aba
    assert "Processo estável?" in caixa and "Desvio-padrão máximo para o Cpk do contrato" in caixa
    leia = "\n".join(str(c.value) for c in wb["Leia-me"]["A"] if c.value)
    assert "Processo estável?" in leia and "Desvio-padrão máximo para o Cpk do contrato" in leia and P.CREDITO in leia
    assert any(c.value == "Processo estável? (1 = nenhum sinal)" for c in wb["Estabilidade"]["A"])
    assert any(str(c.value).startswith("Desvio-padrão máximo para o Cpk do contrato") for c in wb["E se"]["A"])
    usadas = {f for ws in wb.worksheets for row in ws.iter_rows() for c in row
              if isinstance(c.value, str) and c.value.startswith("=") for f in re.findall(r"([A-Za-z_][A-Za-z0-9_.]*)\(", c.value)}
    em_portugues = {"SUM": "SOMA", "AVERAGE": "MÉDIA", "MAX": "MÁXIMO", "MIN": "MÍNIMO", "ABS": "ABS", "SQRT": "RAIZ", "IF": "SE",
                    "OR": "OU", "AND": "E", "COUNT": "CONT.NÚM", "COUNTIF": "CONT.SE", "_xlfn.STDEV.S": "DESVPAD.A",
                    "_xlfn.NORM.S.DIST": "DIST.NORMP.N", "_xlfn.NORM.S.INV": "INV.NORMP.N", "ROUNDDOWN": "ARREDONDAR.PARA.BAIXO"}
    assert usadas == set(em_portugues), usadas
    citadas = set(re.findall(r"`([A-ZÁÉÍÓÚ.]+)`", caixa))
    assert citadas == set(em_portugues.values()), citadas


# --- the box for programmers ------------------------------------------------------------------------------


def _caixa() -> str:
    return TEXTO[TEXTO.index("## Para quem programa: os cálculos"):TEXTO.index("## Questões de autoestudo")]


def test_the_box_for_programmers_runs_with_the_standard_library_and_matches_cep_u4(est):
    blocos = re.findall(r"```\{python\}\n#\| echo: true\n(.*?)```", _caixa(), re.S)
    # a listing taller than a page loses its tail in the PDF: cells of 13 to 34 lines, lines of at most 72 characters
    assert len(blocos) == 4 and all(13 <= b.count("\n") <= 34 for b in blocos), [b.count("\n") for b in blocos]
    codigo = "\n".join(blocos)
    assert [l for l in codigo.splitlines() if len(l) > 72] == []
    arvore = ast.parse(codigo)
    imports = {n.names[0].name for n in ast.walk(arvore) if isinstance(n, ast.Import)}
    assert imports == {"csv", "math", "statistics"} and not [n for n in ast.walk(arvore) if isinstance(n, ast.ImportFrom)]
    # the box shares one kernel with the page: it must not rebind a name the page's other cells define
    def nomes_de_nivel_modulo(corpo: str) -> set[str]:
        """Names bound at module level (comprehension variables and function bodies are local; imports of a
        module the page also imports are harmless, so they are left out)."""
        nomes: set[str] = set()

        def visita(no):
            if isinstance(no, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda)):
                return
            if isinstance(no, (ast.FunctionDef, ast.ClassDef)):
                nomes.add(no.name)
                return
            if isinstance(no, ast.Name) and isinstance(no.ctx, ast.Store):
                nomes.add(no.id)
            for filho in ast.iter_child_nodes(no):
                visita(filho)

        for no in ast.parse(corpo).body:
            visita(no)
        return nomes

    caixa = _caixa()
    pagina = [c for c in celulas_python() if "#| echo: true" not in c]
    nomes_da_pagina = set().union(*(nomes_de_nivel_modulo(c) for c in pagina))
    comuns = nomes_de_nivel_modulo(codigo) & nomes_da_pagina
    assert not comuns, comuns
    saida = subprocess.run([sys.executable, "-I", "-c", codigo], cwd=QMD.parent, check=True, capture_output=True,
                           text=True, timeout=60).stdout
    lim, c, t = est.lim, est.dentro, est.total
    assert "25 subgrupos de 5 eixos" in saida
    assert f"x-barra-barra = {lim.centro:.5f}  R-barra = {lim.rbar:.5f}" in saida
    assert f"X-barra: LIC = {lim.lic:.4f}  LSC = {lim.lsc:.4f}" in saida and f"R: LSC = {lim.lsc_r:.4f}" in saida
    assert "médias fora dos limites: []" in saida and "amplitudes fora do LSE: []".replace("LSE", "LSC") in saida
    assert f"sigma = {lim.sigma:.5f}  Cp = {c.cp:.2f}" in saida
    assert f"Cpu = {c.cpu:.2f}  Cpl = {c.cpl:.2f}  Cpk = {c.cpk:.2f}" in saida
    assert (f"acima do LSE: {c.ppm_acima:.1f} ppm  abaixo do LIE: {c.ppm_abaixo:.1f} ppm  total: {c.ppm_total:.1f} ppm") in saida
    assert f"s = {est.s:.5f}  Pp = {t.cp:.2f}  Ppk = {t.cpk:.2f}" in saida
    lo, hi = u4.intervalo_cpk(c.cpk, est.n)
    assert f"Cpk entre {lo:.2f} e {hi:.2f}" in saida
    cen = u4.indices(D.NOMINAL_MM, lim.sigma)
    sigma_max = math.floor(u4.sigma_para_cpk(lim.centro, u4.CPK_CONTRATO) * 1e5) / 1e5
    assert f"centrado: Cpk = {cen.cpk:.2f}  sigma máximo com a média atual = {sigma_max:.5f}" in saida
    assert u4.indices(lim.centro, sigma_max).cpk >= u4.CPK_CONTRATO  # the printed value meets the contract
    # the constants typed in the box are the ones of the module
    assert "0.577, 2.326, 2.114" in codigo and (u2.A2, u2.D2, u2.D4) == (0.577, 2.326, 2.114)
    assert "24.950, 25.050, 25.000" in codigo and "cpk_contrato = 1.33" in codigo


# --- sources -------------------------------------------------------------------------------------------------


def test_no_unverified_book_citations_and_no_leftovers():
    # The course owner does not have Montgomery: no section, page or table of it may be cited.
    assert "[VERIFICAR]" not in TEXTO
    fontes = {
        "unidade": TEXTO[:TEXTO.index("## Referências")],
        "planilhas": (RAIZ / "cep" / "planilhas.py").read_text(encoding="utf-8"),
        "u4": (RAIZ / "cep" / "u4.py").read_text(encoding="utf-8"),
        "figuras": (RAIZ / "cep" / "figuras.py").read_text(encoding="utf-8"),
    }
    for nome, texto in fontes.items():
        assert not re.search(r"montgomery[^\n]{0,60}(ap[êe]ndice|appendix|seção|section|cap[ií]tulo|chapter|tabela|table|p\.|pp\.|pág)", texto, re.I), nome
        assert not re.search(r"montgomery, 2013[,;)]", texto, re.I), nome
        assert not re.search(r"\(montgomery[^)]*\d", texto, re.I) or nome == "unidade" and "Montgomery (2013)" in texto, nome
    assert not re.search(r"montgomery", fontes["u4"], re.I) or "never" in fontes["u4"].lower()
    # Montgomery stays only as further reading
    assert TEXTO.count("Montgomery (2013)") == 1 and "MONTGOMERY, D. C." in TEXTO
    # the sources it cites are the ones that can be opened
    for secao_nist in ("seção 6.1.5", "seção 6.1.6", "seção 6.3.2.1"):
        assert f"NIST/SEMATECH, 2012, {secao_nist}" in TEXTO, secao_nist
    assert "(MINITAB, c2026a)" in TEXTO and "(MINITAB, c2026a, c2026b)" in TEXTO
    for arquivo in ("u4", "planilhas"):
        assert "6.1.6" in fontes[arquivo]


def test_dates_are_production_days_not_weekdays():
    """DECISIONS 19: the data include holidays, so nothing says "dia útil"."""
    for caminho in (RAIZ / "cep" / "figuras.py", RAIZ / "cep" / "planilhas.py", RAIZ / "cep" / "u4.py", QMD):
        assert not re.search(r"dias? úte", caminho.read_text(encoding="utf-8"), re.I), caminho.name
    assert "dois dias de produção" in TEXTO and "mais dias de produção" in TEXTO


# --- the simulation: JavaScript logic checked in Node --------------------------------------------------------


def _celulas_puras() -> list[tuple[str, str]]:
    """(name, code) of the OJS cells marked ``// pure-js``, in page order."""
    out = []
    for bloco in re.findall(r"```\{ojs\}\n(.*?)```", TEXTO, re.S):
        if "// pure-js" not in bloco:
            continue
        codigo = "\n".join(l for l in bloco.splitlines() if not l.lstrip().startswith("//"))
        nome, corpo = codigo.split("=", 1)
        out.append((nome.strip(), corpo.strip()))
    return out


def _node(script: str):
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js not installed")
    saida = subprocess.run([node, "-e", script], check=True, capture_output=True, text=True, timeout=120).stdout
    return json.loads(saida)


def _prelude() -> str:
    return "\n".join(f"const {nome} = {corpo};" for nome, corpo in _celulas_puras())


def test_simulation_pure_cells_exist():
    assert [n for n, _ in _celulas_puras()] == ["cercaValor", "cpkMostrado", "atendeContrato", "erfc", "phi", "indicesNormais", "cpkDeZ", "percentil"]


def test_simulation_uses_only_values_the_setup_cell_defines():
    definidos = set(re.findall(r"(\w+)=", re.search(r"ojs_define\((.*?)\)\n", TEXTO, re.S).group(1)))
    ojs = "\n".join(re.findall(r"```\{ojs\}\n(.*?)```", TEXTO, re.S))
    usados = set(re.findall(r"\b(?:u4_\w+|sim_\w+)\b", ojs))
    assert usados == definidos, (usados ^ definidos)


def test_simulation_normal_cdf_matches_the_standard_library():
    zs = [-8, -6.5, -5, -4.25, -3.62, -3, -2.1, -1.96, -1, -0.3, 0, 0.5, 1.2, 1.96, 2.5, 3.0, 3.99, 4.88, 6, 8]
    erros = [x / 3 for x in range(-30, 31)]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify([{json.dumps(zs)}.map(phi), {json.dumps(erros)}.map(erfc)]));")
    for z, got in zip(zs, js[0]):
        assert got == pytest.approx(0.5 * math.erfc(-z / math.sqrt(2)), rel=1e-9, abs=1e-300), z
        assert got == pytest.approx(u4.phi(z), rel=1e-12, abs=1e-300), z
    for x, got in zip(erros, js[1]):
        assert got == pytest.approx(math.erfc(x), rel=1e-9), x


def test_simulation_indices_and_ppm_match_cep_u4(est):
    casos = [(est.lim.centro, est.lim.sigma), (25.0074, 0.01176), (25.0, 0.01176), (25.030, 0.010), (24.98, 0.02),
             (25.03, 0.005), (24.99, 0.0107), (25.0, 0.005), (25.0125, 0.0185)]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(casos)}.map(([m, s]) => indicesNormais(m, s, {u4.LIE}, {u4.LSE}))));")
    for (m, s), got in zip(casos, js):
        esperado = u4.indices(m, s)
        for campo in ("cp", "cpu", "cpl", "cpk", "ppm_acima", "ppm_abaixo", "ppm_total"):
            nome = {"ppm_acima": "ppmAcima", "ppm_abaixo": "ppmAbaixo", "ppm_total": "ppmTotal"}.get(campo, campo)
            assert got[nome] == pytest.approx(getattr(esperado, campo), rel=1e-9, abs=1e-12), (m, s, campo)


def test_simulation_cpk_estimate_from_draws_matches_cep_u4():
    rnd = random.Random(2027)
    k, n, estudos = 7, 5, 3
    z = [rnd.gauss(0, 1) for _ in range(estudos * 50 * n)]
    casos = [(25.0074, 0.01176), (25.0, 0.009), (24.99, 0.02)]
    js = _node(_prelude() + f"\nconst z = {json.dumps(z)};\nconsole.log(JSON.stringify({json.dumps(casos)}.map(([m, s]) => "
                            f"[0, 1, 2].map(e => cpkDeZ(z, e * 50 * {n}, {k}, {n}, m, s, {u4.LIE}, {u4.LSE}, {u2.D2})))));")
    for (m, s), por_estudo in zip(casos, js):
        for e, got in enumerate(por_estudo):
            base = e * 50 * n
            grupos = [[m + s * z[base + g * n + j] for j in range(n)] for g in range(k)]
            assert got["cpk"] == pytest.approx(u4.cpk_estimado(grupos), rel=1e-9)
            assert got["media"] == pytest.approx(statistics.fmean(statistics.fmean(g) for g in grupos), abs=1e-9)
            assert got["sigma"] == pytest.approx(statistics.fmean(max(g) - min(g) for g in grupos) / u2.D2, rel=1e-9)


def test_simulation_percentile_matches_cep_u4():
    rnd = random.Random(5)
    v = [rnd.gauss(1.2, 0.1) for _ in range(2000)]
    ps = [0, 0.025, 0.5, 0.995, 0.975, 1]
    js = _node(_prelude() + f"\nconst v = {json.dumps(v)};\nconsole.log(JSON.stringify({json.dumps(ps)}.map(p => percentil(v, p))));")
    for p, got in zip(ps, js):
        assert got == pytest.approx(u4.percentil(v, p), rel=1e-12)


def test_simulation_about_values_match_cep_fmt():
    valores = [370.4, 371.65, 216.7, 364.99, 365.0, 105.0, 99.9, 4.5, 7.49, 1000.0, 244.9, 147.54, 146.1]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(valores)}.map(cercaValor)));")
    for v, got in zip(valores, js):
        assert got == fmt.cerca_valor(v), v


def test_simulation_compares_the_contract_with_the_value_the_reader_sees():
    """Near 1,33 the readout shows 1,33; the verdict must agree with that (no '1,33' next to 'not met')."""
    pares = [(1.3296, 1.33), (1.3251, 1.33), (1.3249, 1.33), (1.3304, 1.33), (1.2065, 1.33), (1.4169, 1.33), (1.33, 1.33)]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(pares)}.map(([c, k]) => [cpkMostrado(c), atendeContrato(c, k)])));")
    for (c, k), (mostrado, atende) in zip(pares, js):
        assert mostrado == pytest.approx(round(c, 2))
        assert atende == (round(c, 2) >= round(k, 2)), (c, k)


def test_simulation_notes_only_when_they_are_true():
    """The 'embora' note of the second readout needs a share above zero and a contract shown as not met."""
    assert "const nota = !atendeContrato(teo.cpk, u4_contrato) && Math.round(acima * 100) > 0 ?" in TEXTO
    assert "const atende = atendeContrato(teo.cpk, u4_contrato);" in TEXTO
    assert "teo.cpk >= u4_contrato" not in TEXTO and "teo.cpk < u4_contrato" not in TEXTO


def test_simulation_starting_values_show_the_numbers_of_the_text(est):
    """The sliders start at the study's values on their grids; the readouts there round to what the text quotes."""
    media, sigma = round(est.lim.centro, 4), round(est.lim.sigma, 5)
    assert (media, sigma) == (25.0074, 0.01176)
    # on the grid of the sliders (min + whole number of steps)
    assert round((media - 24.980) / 0.0001, 6) == int(round((media - 24.980) / 0.0001))
    assert round((sigma - 0.005) / 0.00001, 6) == int(round((sigma - 0.005) / 0.00001))
    sim, cap = u4.indices(media, sigma), est.dentro
    assert [fmt.br(v, 2) for v in (sim.cp, sim.cpu, sim.cpk)] == [fmt.br(v, 2) for v in (cap.cp, cap.cpu, cap.cpk)]
    assert fmt.cerca(sim.ppm_total) == fmt.cerca(cap.ppm_total) == "150"


def test_simulation_wording_edge_cases():
    assert "Sortear outras amostras" in TEXTO and "reduce: v => v + 1" in TEXTO
    assert "limite mais próximo" in TEXTO and "menos de 0,1" in TEXTO and "embora o Cp atinja esse valor (o problema é a posição da média)" in TEXTO
    assert "embora o Cpk verdadeiro esteja abaixo desse valor" in TEXTO
    assert "d3.randomNormal.source(d3.randomLcg(semente))" in TEXTO


# --- decimal commas inside math -----------------------------------------------------------------------------


def _texto_calculado(monkeypatch) -> str:
    """The page as Markdown, with every inline ``{python}`` expression and ``output: asis`` cell evaluated.

    Figures are stubbed (matplotlib is a site dependency, and these tests also run without it).
    """
    matplotlib = types.ModuleType("matplotlib")
    plt = types.ModuleType("matplotlib.pyplot")
    matplotlib.pyplot = plt
    figuras = types.ModuleType("cep.figuras")
    for nome in ("u4_xbar_r", "u4_cp_cpk", "u4_histograma"):
        setattr(figuras, nome, lambda: None)
    monkeypatch.setitem(sys.modules, "matplotlib", matplotlib)
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", plt)
    ipython, display = types.ModuleType("IPython"), types.ModuleType("IPython.display")
    display.Markdown = str
    ipython.display = display
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    monkeypatch.setitem(sys.modules, "cep.figuras", figuras)
    monkeypatch.setattr("cep.figuras", figuras, raising=False)
    celulas = list(re.finditer(r"```\{python\}\n(.*?)```", TEXTO, re.S))
    ns: dict = {"ojs_define": lambda **k: None}
    saida, pos = [], 0
    for m in celulas:
        saida.append(TEXTO[pos:m.start()])
        corpo = m.group(1)
        if "#| echo: true" in corpo:  # the box for programmers: shown, not part of the prose
            pass
        elif "#| output: asis" in corpo:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(corpo, ns)
            saida.append(buf.getvalue())
        elif "#| label: fig" not in corpo:
            exec(corpo, ns)
        pos = m.end()
    saida.append(TEXTO[pos:])
    texto = re.sub(r"```.*?```", "", "".join(saida), flags=re.S)  # the other code blocks (OJS, the box) are not prose
    return re.sub(r"`\{python\} ([^`]+)`", lambda mm: str(eval(mm.group(1), ns)), texto)


def test_no_unbraced_decimal_comma_inside_math(monkeypatch):
    """In TeX math a bare comma is punctuation: ``0,0406`` renders as ``0 0406``. Use ``0{,}0406``."""
    texto = _texto_calculado(monkeypatch)
    assert "{python}" not in texto
    matematica = re.findall(r"\$\$.*?\$\$|\$[^$\n]+?\$", texto, re.S)
    assert len(matematica) > 150
    assert any("{,}" in m for m in matematica), "numbers placed in math are braced"
    ruins = [m for m in matematica if re.search(r"\d,\s?\d", m)]
    assert not ruins, ruins[:5]


def test_braced_numbers_are_never_inline_expressions():
    """Quarto escapes the output of an inline ``{python}`` expression, so ``0{,}0406`` shows up as ``0\\{\\,\\}0406``
    in the page. Braced numbers come from ``print`` in an asis cell or from a whole-span Markdown object
    (``cp_frac``, ``formula_z``); ``tests/test_links.py`` checks the rendered pages of every unit."""
    sem_codigo = re.sub(r"```.*?```", "", TEXTO, flags=re.S)
    assert not re.findall(r"`\{python\} [^`]*\bbm\(", sem_codigo)
    for expr in re.findall(r"`\{python\} ([^`]+)`", sem_codigo):
        assert "{,}" not in expr and ".replace(" not in expr, expr
    # no inline expression sits inside a math span (the commas of a number there need braces)
    assert not [m for m in re.findall(r"\$[^$\n]*\$", sem_codigo) if "{python}" in m]
    setup = celulas_python()[0]
    assert "def bm" in celulas_python()[1] and 'replace(",", "{,}")' in celulas_python()[1]
    assert "cp_frac = Markdown(" in setup and sem_codigo.count("`{python} cp_frac`") == 1
