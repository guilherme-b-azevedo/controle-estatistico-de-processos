"""The Unit 3 text quotes numbers in places Python cannot fill in (figure captions, alt text,
LaTeX formulas, the "Para quem programa" box). These tests check them against ``cep.u3`` and the
data, and check the pieces the page must keep (the simulation anchor, the PDF note, the
spreadsheet link, the answer key).

The simulation's logic (limits of a day, exact probability of a signal, the draws) is plain
JavaScript inside the page; ``test_simulation_*`` run it in Node and compare it with ``cep.u3``.
"""

from __future__ import annotations

import ast
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from cep import datasets as D
from cep import fmt, u3

RAIZ = Path(__file__).resolve().parent.parent
QMD = RAIZ / "unidades" / "03-graficos-atributos.qmd"
TEXTO = QMD.read_text(encoding="utf-8")
ESP, ESPC = D.U3_SPECIAL_DAY, D.U3_SPECIAL_SAMPLE


def opcao(label: str, nome: str) -> str:
    """Value of a ``#| nome:`` chunk option of the code cell with ``#| label: <label>``."""
    bloco = re.search(rf"```\{{python\}}\n#\| label: {re.escape(label)}\n(.*?)```", TEXTO, re.S)
    assert bloco, label
    m = re.search(rf'^#\| {nome}: "(.*)"$', bloco.group(1), re.M)
    assert m, f"{label}: no {nome}"
    return m.group(1)


def secao(inicio: str, fim: str) -> str:
    return TEXTO[TEXTO.index(inicio):TEXTO.index(fim)]


FIGURAS = ["fig-u3-p", "fig-u3-c", "fig-u3-poisson"]


@pytest.fixture(scope="module")
def dados():
    dias, amostras = u3.carregar_defeituosos(), u3.carregar_defeitos()
    return dias, amostras, u3.limites_p(dias), u3.limites_p(dias, excluir=[ESP]), u3.limites_c(amostras), \
        u3.limites_c(amostras, excluir=[ESPC])


# --- figures: captions and alt text -------------------------------------------------------


def test_every_figure_has_caption_and_alt_text_and_a_function():
    # cep.figuras needs matplotlib (site dependencies), so look the functions up in its source
    funcoes = set(re.findall(r"^def (\w+)\(", (RAIZ / "cep" / "figuras.py").read_text(encoding="utf-8"), re.M))
    for label in FIGURAS:
        assert len(opcao(label, "fig-cap")) > 40 and len(opcao(label, "fig-alt")) > 80
        nome = "u3_" + label.removeprefix("fig-u3-").replace("-", "_")
        assert nome in funcoes and f"F.{nome}()" in TEXTO


def test_p_chart_caption_and_alt_counts(dados):
    dias, _, p25, _, _, _ = dados
    cap, alt = opcao("fig-u3-p", "fig-cap"), opcao("fig-u3-p", "fig-alt")
    assert f"dos {len(dias)} dias de inspeção" in cap and f"O dia {ESP}, circulado, passa do LSC" in cap
    assert u3.fora_p(dias, p25) == [ESP] and f"exceto o dia {ESP}, circulado" in alt
    zero = [d.numero for d, l in zip(dias, p25.dias) if l.lic_bruto < 0]
    assert zero == [1, 15, 19, 22] and "nos dias 1, 15, 19 e 22" in alt
    # "um pouco mais alta nos dias com menos eixos": the upper limit falls as n grows
    por_n = sorted(zip((d.inspecionados for d in dias), (l.lsc for l in p25.dias)))
    assert all(a[1] >= b[1] for a, b in zip(por_n, por_n[1:]))
    # "todos entre os limites, exceto o dia 14"
    assert all(l.lic <= d.p <= l.lsc for d, l in zip(dias, p25.dias) if d.numero != ESP)


def test_c_chart_caption_and_alt_counts(dados):
    _, amostras, _, _, c30, cr = dados
    cap, alt = opcao("fig-u3-c", "fig-cap"), opcao("fig-u3-c", "fig-alt")
    assert f"em {len(amostras)} amostras" in cap and f"amostras de {D.U3_SHAFTS_PER_SAMPLE} eixos" in cap
    assert f"A amostra {ESPC}, circulada, passa do LSC" in cap and "O LIC fica em zero" in cap
    assert u3.fora_c(amostras, c30) == [ESPC] and c30.lic == 0.0
    outras = [a.defeitos for a in amostras if a.numero != ESPC]
    assert f"entre {min(outras)} e {max(outras)} defeitos" in alt
    assert f"A amostra {ESPC}, circulada, com {amostras[ESPC - 1].defeitos} defeitos" in alt
    ultima = amostras[-1]
    assert f"A última amostra, com {ultima.defeitos} defeitos, fica perto do limite, mas abaixo dele" in alt
    assert max(outras) == ultima.defeitos < c30.lsc < max(outras) + 2


def test_poisson_figure_caption_and_alt(dados):
    _, _, _, _, _, cr = dados
    cap, alt = opcao("fig-u3-poisson", "fig-cap"), opcao("fig-u3-poisson", "fig-alt")
    assert f"amostra de {D.U3_SHAFTS_PER_SAMPLE} eixos" in cap and "média revisada" in cap
    pmf = [u3.poisson_pmf(k, cr.cbar) for k in range(16)]
    dois_maiores = sorted(range(16), key=lambda k: -pmf[k])[:2]
    assert sorted(dois_maiores) == [3, 4] and "máximo em três e quatro defeitos" in alt
    assert "de zero a cerca de quinze" in alt and pmf[15] > 0
    assert "perto de dez defeitos" in alt and round(cr.lsc) == 10 and pmf[10] > 0, "small bars still remain to the right of the UCL"
    assert "só se vê uma barra muito pequena, em dez defeitos" in alt
    assert pmf[10] < 0.01 * 1 and pmf[11] < pmf[10] / 2, "to the right of the UCL one tiny bar at 10 and nothing visible after it"
    assert "avança para valores negativos à esquerda" in alt and cr.cbar - 3 * cr.sigma < 0


# --- constants typed in formulas and prose -------------------------------------------------


def test_constants_typed_in_formulas_and_prose_match_cep_u3():
    formulas = "\n".join(re.findall(r"\$\$(.*?)\$\$", TEXTO, re.S))
    assert u3.K_SIGMA == 3 and len(re.findall(r"3\\sqrt", formulas)) >= 4
    assert not re.findall(r"\d\{,\}\d", formulas), "no decimal is typed in a display formula"
    assert u3.K_SIGMA**2 == u3.C_MINIMO_LIC == 9
    assert "n_i > 9(1-\\bar{p})/\\bar{p}" in TEXTO and "quando $\\bar{c}$ é menor que 9" in TEXTO
    assert "LIC em zero quando $\\bar{c} < 9$" in TEXTO
    resumo = TEXTO[TEXTO.index("## Resumo"):TEXTO.index("## Referências")]
    assert u3.NIST_MINIMO_NP == u3.NIST_MEDIA_MINIMA_POISSON == 5
    assert "de pelo menos 5 e $\\bar{c}$ de pelo menos 5" in resumo
    # every "N eixos" quoted for the inspection unit is the sample size of the data
    for n in re.findall(r"(?:amostras? de|em) (\d+) eixos", TEXTO):
        assert int(n) in (D.U3_SHAFTS_PER_SAMPLE, 8, 12), n  # 8 and 12: the hypothetical u-chart example
    assert "amostras de 8 eixos em alguns dias e de 12 em outros" in TEXTO


def test_the_text_has_no_typed_copy_of_a_computed_number(dados):
    """Limits, fractions and sums are always inline ``{python}``: no rounded copy of them is typed."""
    dias, amostras, p25, pr, c30, cr = dados
    fora_de_codigo = re.sub(r"```.*?```", "", TEXTO, flags=re.S)
    fora_de_codigo = re.sub(r"`\{python\}[^`]*`", "", fora_de_codigo)
    assert not re.findall(r"\d+,\d+", fora_de_codigo), "a decimal is typed in the prose"
    proibidos = {str(v) for v in (p25.total_inspecionados, p25.total_defeituosos, pr.total_inspecionados,
                                  pr.total_defeituosos, c30.total, cr.total)}
    assert not proibidos & set(re.findall(r"\d{3,}", fora_de_codigo)), "a total of the data is typed in the prose"


def test_setup_asserts_that_tie_the_text_to_the_data_are_kept():
    setup = re.search(r"```\{python\}\n(.*?)```", TEXTO, re.S).group(1)
    for trecho in ("assert u3.fora_p(dias, p25) == [ESP]", "assert lic_zero == [1, 15, 19, 22]",
                   "assert fora_nbar == [ESP]", "assert regrasP ==", "assert u3.fora_c(amostras, c30) == [ESPC]",
                   "assert a_max.numero == M", "assert regrasC ==", "assert min(a.defeitos for a in outras) == 1",
                   "assert q2_nbar.lsc < q2_p < q2.lsc and q2.lic_bruto < 0"):
        assert trecho in setup, trecho
    ast.parse(setup)


# --- the questions and the answer key -------------------------------------------------------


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
    assert letras == [("1", "b"), ("2", "c"), ("3", "a"), ("4", "a"), ("5", "b")]
    obj = secao("## Questões objetivas", "## Gabarito")
    q = {int(n): bloco for n, bloco in re.findall(r"\*\*Questão (\d)[^\n]*\n(.*?)(?=\n\*\*Questão |\Z)", obj, re.S)}
    assert len(q) == 5
    assert "b) `{python} q1_c` no gráfico c; `{python} q1_itens` eixos com defeito" in q[1]
    assert "c) LIC = 0 e LSC = `{python} pp(q2.lsc)`; o dia não dá sinal." in q[2]
    assert "a) X̄-R, p, c e I-MR." in q[3]
    assert "a) As asserções I e II são verdadeiras, e a II é uma justificativa correta da I." in q[4]
    assert "Só a amostra `{python} ESPC` passa do LSC" in q[5].split("b) ")[1].split("\nc) ")[0]
    for n, bloco in q.items():  # five options each, a to e
        assert re.findall(r"^([a-e])\) ", bloco, re.M) == list("abcde"), n


def test_question_numbers_work_out_as_the_key_says(dados):
    _, _, _, pr, c30, cr = dados
    # objective 1: three shafts with 2, 2 and 3 defects (typed in the setup cell)
    assert "Q1_DEFEITOS = {2: 2, 5: 2, 9: 3}" in TEXTO
    assert sum({2: 2, 5: 2, 9: 3}.values()) == 7 and len({2: 2, 5: 2, 9: 3}) == 3
    # objective 2: a day of 150 shafts with 13 defective
    n, d = 150, 13
    certo, atalho = u3.limite_p(pr.pbar, n), u3.limite_p(pr.pbar, pr.nbar)
    assert certo.lic_bruto < 0 and certo.lic == 0.0
    assert not d / n > certo.lsc, "key c: no signal with the day's own limits"
    assert d / n > atalho.lsc, "distractor b: the average-n limits would signal"
    assert n * pr.pbar >= u3.NIST_MINIMO_NP
    # objective 5: the distractor limit with sigma taken as cbar, and the false-alarm statement of the key
    _, amostras, *_ = dados
    assert c30.cbar + 3 * c30.cbar > max(a.defeitos for a in amostras), "distractor d: no sample, not even 23, would signal"
    assert u3.prob_poisson_acima(c30.cbar, c30.lsc) > u3.prob_normal_acima(3)
    # self-study 1: n = 5 against the NIST minimum, 2 defective shafts needed to signal
    assert 5 * pr.pbar < u3.NIST_MINIMO_NP and u3.menor_contagem_acima(5, u3.limite_p(pr.pbar, 5).lsc) == 2
    # self-study 3: 9 defects do not signal, 10 do
    assert 9 <= cr.lsc < 10
    assert cr.cbar * 20 / D.U3_SHAFTS_PER_SAMPLE >= u3.NIST_MEDIA_MINIMA_POISSON
    # self-study 2: the days checked are all inside their own revised limits, day 22 with LIC floored
    dias = u3.carregar_defeituosos()
    for k in (6, 11, 22):
        assert pr.do_dia(k).lic <= dias[k - 1].p <= pr.do_dia(k).lsc
    assert pr.do_dia(22).lic_bruto < 0 < pr.do_dia(6).lic_bruto


# --- page structure ---------------------------------------------------------------------


def test_page_structure_and_placeholders_are_gone():
    assert "STUB" not in TEXTO and "Em construção" not in TEXTO and "Em breve" not in TEXTO
    posicoes = [TEXTO.index(f"\n## {t}") for t in (
        "Objetivos de aprendizagem", "Texto", "Exemplos resolvidos", "Simulação {#u3-simulacao}", "Planilha",
        "Questões de autoestudo", "Questões objetivas", "Gabarito comentado", "Resumo", "Referências {.unnumbered}")]
    assert posicoes == sorted(posicoes)
    assert "## Simulação {#u3-simulacao}" in TEXTO
    assert '{{< online "unidades/03-graficos-atributos.html#u3-simulacao" >}}' in TEXTO
    assert '{{< online "planilhas/u3_controle_atributos.xlsx"' in TEXTO and "(../planilhas/u3_controle_atributos.xlsx)" in TEXTO
    assert TEXTO.count("```{ojs}") >= 8 and ".qmd)" not in TEXTO
    assert "## Para quem programa: os cálculos da unidade em Python" in TEXTO
    assert "github.com/guilherme-b-azevedo/controle-estatistico-de-processos/blob/main/cep/u3.py" in TEXTO


def test_no_unverified_book_citations():
    # The course owner does not have Montgomery: no section, page or table of it may be cited.
    assert "[VERIFICAR]" not in TEXTO
    fontes = {
        "unidade": TEXTO[:TEXTO.index("## Referências")],
        "planilhas": (RAIZ / "cep" / "planilhas.py").read_text(encoding="utf-8"),
        "u3": (RAIZ / "cep" / "u3.py").read_text(encoding="utf-8"),
    }
    for nome, texto in fontes.items():
        assert not re.search(r"montgomery[^\n]{0,40}(ap[êe]ndice|appendix|seção|section|p\.)", texto, re.I), nome
        assert not re.search(r"montgomery, 2013[,;)]", texto, re.I), nome
    # the sources it cites are the ones that can be opened
    assert "NIST/SEMATECH, 2012, seção 6.3.3" in TEXTO and "seção 7.2.4" in TEXTO


def test_planilha_section_names_what_the_workbook_has():
    from cep import planilhas as P

    wb = P.planilha_u3()
    caixa = secao("## Planilha", "::: {.callout-tip collapse=\"true\"}\n## Para quem programa")
    for aba in ("Leia-me", "Gráfico p", "Gráfico c", "Parâmetros"):
        assert aba in wb.sheetnames and f"**{aba}**" in caixa, aba
    assert "Usar no cálculo" in caixa and "Fora" in caixa
    usadas = {f for ws in wb.worksheets for row in ws.iter_rows() for c in row
              if isinstance(c.value, str) and c.value.startswith("=") for f in re.findall(r"([A-Z]+)\(", c.value)}
    em_portugues = {"SUM": "SOMA", "SUMIF": "SOMASE", "SQRT": "RAIZ", "MAX": "MÁXIMO", "MIN": "MÍNIMO", "IF": "SE", "OR": "OU"}
    assert usadas == set(em_portugues), usadas
    citadas = set(re.findall(r"`([A-ZÁÍÚ]+)`", caixa))
    assert citadas == set(em_portugues.values()), citadas
    assert "ESP" in caixa and "ESPC" in caixa and P.CREDITO in "\n".join(str(c.value) for c in wb["Leia-me"]["A"])


def test_the_box_for_programmers_runs_with_the_standard_library_and_matches_cep_u3(dados):
    dias, amostras, p25, pr, c30, cr = dados
    caixa = TEXTO[TEXTO.index("## Para quem programa: os cálculos"):TEXTO.index("## Questões de autoestudo")]
    blocos = re.findall(r"```\{python\}\n#\| echo: true\n(.*?)```", caixa, re.S)
    # a listing taller than a page loses its tail in the PDF, so the box is split in cells that fit in a page
    assert len(blocos) == 4 and all(b.count("\n") <= 26 for b in blocos)
    codigo = "\n".join(blocos)
    # in the PDF a code line longer than about 76 characters crosses the border of the box (Unit 2's longest has 74); the limit is set a little under that
    assert [l for l in codigo.splitlines() if len(l) > 72] == []
    imports = {n.names[0].name for n in ast.walk(ast.parse(codigo)) if isinstance(n, ast.Import)}
    assert imports == {"csv", "math"} and not [n for n in ast.walk(ast.parse(codigo)) if isinstance(n, ast.ImportFrom)]
    # the box must not rebind names the rest of the page uses (they share one namespace when rendered)
    setup = re.search(r"```\{python\}\n(.*?)```", TEXTO, re.S).group(1)
    nomes_da_pagina = {t.id for n in ast.walk(ast.parse(setup)) for t in ast.walk(n) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)}
    nomes_da_caixa = {n.id for n in ast.parse(codigo).body for n in ast.walk(n) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    nomes_da_caixa |= {n.name for n in ast.parse(codigo).body if isinstance(n, ast.FunctionDef)}
    # loop variables and function-local names are fine (rebound by the cells that use them); these are the module-level ones
    nivel_modulo = set()
    for no in ast.parse(codigo).body:
        if isinstance(no, ast.Assign):
            nivel_modulo |= {t.id for alvo in no.targets for t in ast.walk(alvo) if isinstance(t, ast.Name)}
        if isinstance(no, ast.FunctionDef):
            nivel_modulo.add(no.name)
    assert not nivel_modulo & nomes_da_pagina, nivel_modulo & nomes_da_pagina
    saida = subprocess.run([sys.executable, "-I", "-c", codigo], cwd=QMD.parent, check=True, capture_output=True,
                           text=True, timeout=60).stdout
    assert f"p-barra = {p25.pbar:.4%}" in saida and f"{statistics_media(dias):.4%}" in saida
    assert f"revisado, sem o dia {ESP}: p-barra = {pr.pbar:.4%}" in saida
    assert saida.count(f"dias além dos limites: [{ESP}]") == 1 and f"dias além dos limites revisados: [{ESP}]" in saida
    for k in (5, 11, 14, 19):
        d, l = dias[k - 1], p25.do_dia(k)
        assert (f"dia {k}: n = {d.inspecionados}  p = {d.p:.4%}  LIC = {l.lic:.4%}  LSC = {l.lsc:.4%}") in saida
    assert f"c-barra = {c30.cbar:.3f}  LIC = {c30.lic:.1f}  LSC = {c30.lsc:.2f}" in saida
    assert f"amostras além dos limites: [{ESPC}]" in saida and f"amostras além dos limites revisados: [{ESPC}]" in saida
    assert f"revisado, sem a amostra {ESPC}: c-barra = {cr.cbar:.3f}  LSC = {cr.lsc:.2f}" in saida


def statistics_media(dias) -> float:
    return sum(d.p for d in dias) / len(dias)


# --- the simulation: JavaScript logic checked in Node --------------------------------------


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
    saida = subprocess.run([node, "-e", script], check=True, capture_output=True, text=True, timeout=60).stdout
    return json.loads(saida)


def _prelude() -> str:
    return "\n".join(f"const {nome} = {corpo};" for nome, corpo in _celulas_puras())


def test_simulation_pure_cells_exist():
    assert [n for n, _ in _celulas_puras()] == ["cercaValor", "limiteP", "probSinalP", "probSinalPFabrica",
                                                "probSinalC", "contagemBinomial", "contagemPoisson"]


def test_simulation_uses_only_values_the_setup_cell_defines():
    definidos = set(re.findall(r"(\w+)=", re.search(r"ojs_define\((.*?)\)\n", TEXTO, re.S).group(1)))
    ojs = "\n".join(re.findall(r"```\{ojs\}\n(.*?)```", TEXTO, re.S))
    usados = set(re.findall(r"\b(?:u3_\w+|sim_\w+)\b", ojs))
    assert usados == definidos, (usados ^ definidos)


def test_simulation_limits_and_signal_probabilities_match_cep_u3(dados):
    _, _, _, pr, _, _ = dados
    casos = [(pr.pbar, n, p) for n, p in ((5, 0.12), (5, pr.pbar), (220, 0.12), (220, pr.pbar), (181, 0.01),
                                          (230, 0.15), (300, 0.15), (260, 0.0405), (50, 0.0), (5, 0.01))]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(casos)}.map(([b, n, p]) => "
                            "[probSinalP(b, n, p), limiteP(b, n)])));")
    for (pbar, n, p), (prob, lim) in zip(casos, js):
        esperado = u3.limite_p(pbar, n)
        assert prob == pytest.approx(u3.prob_sinal_p(pbar, n, p), abs=1e-12), (n, p)
        assert lim["lsc"] == esperado.lsc and lim["lic"] == esperado.lic and lim["sigma"] == esperado.sigma


def test_simulation_factory_and_c_chart_probabilities_match_cep_u3(dados):
    _, _, _, pr, _, cr = dados
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify([[0.12, 0.0406, 0.08].map(p => probSinalPFabrica({pr.pbar}, p, 180, 260)),"
                            f"[8, {cr.cbar}, 13, 1, 3.5].map(m => probSinalC({cr.cbar}, m))]));")
    for p, got in zip((0.12, 0.0406, 0.08), js[0]):
        assert got == pytest.approx(u3.prob_sinal_p_fabrica(pr.pbar, p), abs=1e-12)
    for m, got in zip((8, cr.cbar, 13, 1, 3.5), js[1]):
        assert got == pytest.approx(u3.prob_sinal_c(cr.cbar, m), abs=1e-12)


def test_simulation_draws_are_monotone_and_follow_the_inverse_transform():
    import random

    rng = random.Random(11)
    us = [rng.random() for _ in range(300)]
    casos = [(n, p) for n in (5, 100, 300) for p in (0.0, 0.04, 0.12, 0.15)]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(casos)}.map(([n, p]) => contagemBinomial({json.dumps(us)}, n, p))));")
    for (n, p), got in zip(casos, js):
        assert got == sum(u < p for u in us[:n])
    # more shafts or a higher probability never gives fewer defectives: moving a control reshapes the same sample
    assert js[0 * 4 + 2] <= js[1 * 4 + 2] <= js[2 * 4 + 2] and js[8] <= js[9] <= js[10] <= js[11]
    grade = [(i + 0.37) / 211 for i in range(210)]
    medias = [0.5, 3.86, 8.0, 13.0]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(medias)}.map(m => {json.dumps(grade)}.map(u => contagemPoisson(u, m)))));")
    for m, contagens in zip(medias, js):
        esperado = []
        for u in grade:
            k, acum = 0, u3.poisson_pmf(0, m)
            while acum < u:
                k += 1
                acum += u3.poisson_pmf(k, m)
            esperado.append(k)
        assert contagens == esperado, m
        assert contagens == sorted(contagens), "inverse transform is monotone in u"


def test_simulation_about_values_match_cep_fmt():
    valores = [370.4, 371.65, 216.7, 364.99, 365.0, 105.0, 99.9, 4.5, 7.49, 1000.0, 244.9]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(valores)}.map(cercaValor)));")
    for v, got in zip(valores, js):
        assert got == fmt.cerca_valor(v), v


def test_simulation_wording_edge_cases():
    assert '.replace("-", "\\u2212")' in TEXTO
    assert "em praticamente todo dia" in TEXTO and "continua em" in TEXTO
    assert "Sem mudança no processo" in TEXTO and "todo sinal é um alarme falso" in TEXTO
    assert "inicio <= sim_dias - 8" in TEXTO and "Inputs.range([2, sim_dias - 5]" in TEXTO


def test_guided_answers_are_computed_from_code():
    exploracao = secao("**Para explorar.**", "::: {.content-visible unless-format=\"html\"}")
    assert len(re.findall(r"^\d\. ", exploracao, re.M)) == 3
    assert exploracao.count("*Resposta:*") == 3 and not re.findall(r"\d+,\d+", re.sub(r"`\{python\}[^`]*`", "", exploracao))
    for nome in ("q_sim", "q_5", "sem_sinal_5", "alarme_220", "alarme_5", "alarme_algum_220", "alarme_algum_5", "q_c"):
        assert nome in exploracao, nome


def test_pdf_note_and_help_text_of_the_simulation_section():
    html = secao("## Simulação {#u3-simulacao}", "::: {.content-visible unless-format=\"html\"}")
    assert html.count("::: {.content-visible when-format=\"html\"}") == 1
    assert "limites revisados" in html and "regra 1" in html
    assert "(o controle acima é ignorado)" in html or "o controle acima é ignorado" in html


# --- decimal commas inside math ---------------------------------------------------------------


def _texto_calculado(monkeypatch) -> str:
    """The page as Markdown, with every inline ``{python}`` expression and ``output: asis`` cell evaluated.

    Figures are stubbed (matplotlib is a site dependency, and these tests also run without it).
    """
    import contextlib
    import io
    import types

    matplotlib = types.ModuleType("matplotlib")
    plt = types.ModuleType("matplotlib.pyplot")
    matplotlib.pyplot = plt
    figuras = types.ModuleType("cep.figuras")
    for nome in ("u3_p", "u3_c", "u3_poisson"):
        setattr(figuras, nome, lambda: None)
    monkeypatch.setitem(sys.modules, "matplotlib", matplotlib)
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", plt)
    # IPython is a site dependency too; its Markdown object is replaced by the text it carries
    ipython, display = types.ModuleType("IPython"), types.ModuleType("IPython.display")
    display.Markdown = str
    ipython.display = display
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    monkeypatch.setitem(sys.modules, "cep.figuras", figuras)
    monkeypatch.setattr("cep.figuras", figuras, raising=False)
    celulas = list(re.finditer(r"```\{python\}\n(.*?)```", TEXTO, re.S))
    ns: dict = {}
    exec(celulas[0].group(1), ns)
    saida, pos = [], 0
    for m in celulas:
        saida.append(TEXTO[pos:m.start()])
        corpo = m.group(1)
        if m is not celulas[0] and "#| output: asis" in corpo:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(corpo, ns)
            saida.append(buf.getvalue())
        pos = m.end()
    saida.append(TEXTO[pos:])
    texto = re.sub(r"```.*?```", "", "".join(saida), flags=re.S)  # the other code blocks (OJS, the box) are not prose
    return re.sub(r"`\{python\} ([^`]+)`", lambda mm: str(eval(mm.group(1), ns)), texto)


def test_no_unbraced_decimal_comma_inside_math(monkeypatch):
    """In TeX math a bare comma is punctuation: ``0,0406`` renders as ``0 0406`` or ``0, 0406``. Use ``0{,}0406``."""
    texto = _texto_calculado(monkeypatch)
    assert "{python}" not in texto
    matematica = re.findall(r"\$\$.*?\$\$|\$[^$\n]+?\$", texto, re.S)
    assert len(matematica) > 200
    assert any("{,}" in m for m in matematica), "numbers placed in math are braced"
    ruins = [m for m in matematica if re.search(r"\d,\s?\d", m)]
    assert not ruins, ruins[:5]


def test_braced_numbers_are_never_inline_expressions():
    """Quarto escapes the output of an inline ``{python}`` expression, so ``0{,}0406`` shows up as ``0\\{\\,\\}0406``
    in the page. Braced numbers come from ``print`` in an asis cell or from a whole-span Markdown object
    (``raiz_pq``); ``tests/test_links.py`` checks the rendered pages of every unit."""
    setup = re.search(r"```\{python\}\n(.*?)```", TEXTO, re.S).group(1)
    assert 'return br(v, d).replace(",", "{,}")' in setup
    sem_codigo = re.sub(r"```.*?```", "", TEXTO, flags=re.S)
    assert not re.findall(r"`\{python\} [^`]*\b[bf]m\(", sem_codigo)
    assert len(re.findall(r"`\{python\} raiz_pq\(", sem_codigo)) == 2


def test_dates_are_production_days_not_weekdays():
    """DECISIONS 19: the data include holidays (lot 13 is Good Friday), so nothing says "dia útil"."""
    for caminho in (RAIZ / "cep" / "figuras.py", RAIZ / "cep" / "planilhas.py", RAIZ / "cep" / "u3.py",
                    *sorted((RAIZ / "unidades").glob("0[123]-*.qmd"))):
        assert not re.search(r"dias? úte", caminho.read_text(encoding="utf-8"), re.I), caminho.name
    assert 'set_xlabel("Dia de inspeção (um por dia de produção)")' in (RAIZ / "cep" / "figuras.py").read_text(encoding="utf-8")


def test_simulation_hides_the_grey_band_when_nothing_changes():
    assert TEXTO.count("Plot.rect(semMudanca ? [] : [{x1: inicio - 0.5") == 2  # p and c charts


def test_objective_question_3_lists_the_four_records_one_per_line():
    q = TEXTO[TEXTO.index("**Questão 3.** Marina vai montar gráficos"):TEXTO.index("Os gráficos adequados para I, II")]
    linhas = [l for l in q.splitlines() if l.strip()]
    assert [l.split(" ")[1] for l in linhas[1:]] == ["**I.**", "**II.**", "**III.**", "**IV.**"] and linhas[1].startswith("- ")
    assert "\n\n- **I.**" in q  # a blank line before the list, or markdown joins it to the lead-in


def test_self_study_1c_key_compares_per_sample_and_counts_false_alarms():
    chave = TEXTO[TEXTO.index("**Questão 1** (objetivos 1 e 4)"):]
    chave = chave[:chave.index("**Questão 2**")]
    assert "Por amostra" in chave and "alarme falso" in chave and "N_HORA" in chave and "A proposta não deve ser aceita" in chave
