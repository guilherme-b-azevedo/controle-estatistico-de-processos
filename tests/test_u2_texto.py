"""The Unit 2 text quotes numbers in places Python cannot fill in (figure captions, alt text,
LaTeX formulas). These tests check them against ``cep.u2`` and the data, and check the pieces
the page must keep (the simulation anchor, the PDF note, the spreadsheet link).

The simulation's logic (run rules, normal CDF, expected behaviour) is plain JavaScript inside
the page; ``test_simulation_*`` run it in Node and compare it with ``cep.u2``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cep import datasets as D
from cep import fmt, u2

QMD = Path(__file__).resolve().parent.parent / "unidades" / "02-graficos-variaveis.qmd"
TEXTO = QMD.read_text(encoding="utf-8")
BASE = D.U2_SHIFT_FROM - 1


def opcao(label: str, nome: str) -> str:
    """Value of a ``#| nome:`` chunk option of the code cell with ``#| label: <label>``."""
    bloco = re.search(rf"```\{{python\}}\n#\| label: {re.escape(label)}\n(.*?)```", TEXTO, re.S)
    assert bloco, label
    m = re.search(rf'^#\| {nome}: "(.*)"$', bloco.group(1), re.M)
    assert m, f"{label}: no {nome}"
    return m.group(1)


FIGURAS = ["fig-u2-subgrupos", "fig-u2-xbar-r", "fig-u2-imr", "fig-u2-regras", "fig-u2-especificacao"]


@pytest.fixture(scope="module")
def dados():
    sub = u2.carregar_subgrupos()
    ind = u2.carregar_individuais()
    f = u2.limites_xbar_r(sub[:BASE])
    x = [r["diametro_mm"] for r in ind]
    xb = [s.media for s in sub]
    return sub, ind, f, u2.limites_imr(x), u2.regras(xb, f.centro, f.sigma_media)


def numeros(texto: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", texto)]


# --- figures: captions and alt text -------------------------------------------------------


def test_every_figure_has_caption_and_alt_text_and_a_function():
    # cep.figuras needs matplotlib (site dependencies), so look the functions up in its source
    funcoes = set(re.findall(r"^def (\w+)\(", (QMD.parent.parent / "cep" / "figuras.py").read_text(encoding="utf-8"), re.M))
    for label in FIGURAS:
        assert len(opcao(label, "fig-cap")) > 40 and len(opcao(label, "fig-alt")) > 80
        assert "u2_" + label.removeprefix("fig-u2-").replace("-", "_") in funcoes
        assert f"F.u2_{label.removeprefix('fig-u2-').replace('-', '_')}()" in TEXTO


def test_xbar_r_caption_and_alt_counts(dados):
    sub, _, f, _, regras = dados
    cap, alt = opcao("fig-u2-xbar-r", "fig-cap"), opcao("fig-u2-xbar-r", "fig-alt")
    assert f"dos {len(sub)} subgrupos" in cap and f"{BASE} primeiros" in cap
    assert f"até o subgrupo {BASE}" in alt and f"a partir do {BASE + 1}" in alt
    assert D.U2_SHIFT_FROM == BASE + 1
    assert "três deles" in alt and len(u2.fora([s.media for s in sub], f.lic, f.lsc)) == 3
    # "todos ficam acima da linha central" from the shift on
    assert all(s.media > f.centro for s in sub[BASE:])


def test_imr_caption_and_alt_counts(dados):
    _, ind, _, li, _ = dados
    cap, alt = opcao("fig-u2-imr", "fig-cap"), opcao("fig-u2-imr", "fig-alt")
    x = [r["diametro_mm"] for r in ind]
    assert f"em {len(ind)} lotes" in cap
    assert f"lote {D.U2_SPECIAL_LOT} passa" in cap and f"lote {D.U2_SPECIAL_LOT}, circulado" in alt
    assert u2.fora(x, li.lic, li.lsc) == [D.U2_SPECIAL_LOT]
    mr = u2.amplitudes_moveis(x)
    fora_mr = [j + 1 for j in u2.fora(mr, li.lic_mr, li.lsc_mr)]
    assert "duas amplitudes móveis" in cap and "duas seguidas" in alt
    assert fora_mr == [D.U2_SPECIAL_LOT, D.U2_SPECIAL_LOT + 1]
    assert f"nos lotes {fora_mr[0]} e {fora_mr[1]}" in alt


def test_regras_caption_and_alt(dados):
    sub, _, f, _, regras = dados
    cap, alt = opcao("fig-u2-regras", "fig-cap"), opcao("fig-u2-regras", "fig-alt")
    assert f"a partir do {D.U2_SHIFT_FROM}" in cap and f"subgrupo {BASE}" in alt and f"Do {D.U2_SHIFT_FROM} em diante" in alt
    xb = [s.media for s in sub]
    # "do 19 em diante, todas ficam acima da linha de um desvio-padrão"
    assert all(v > f.centro + f.sigma_media for v in xb[BASE:])
    # every rule signal is in the shaded region, so the labels start at subgroup 19
    assert min(i for pontos in regras.values() for i in pontos) >= D.U2_SHIFT_FROM


def test_subgroup_and_specification_figures(dados):
    sub, _, f, _, _ = dados
    assert f"dos {len(sub)} subgrupos" in opcao("fig-u2-especificacao", "fig-cap")
    assert all(D.LSL_MM <= v <= D.USL_MM for s in sub for v in s.valores), "alt text: todos entre os limites"
    medias = [s.media for s in sub]
    assert sum(medias[:BASE]) / BASE < sum(medias[BASE:]) / (len(sub) - BASE), "alt text: médias mais altas no fim"
    assert "cinco pontos" in opcao("fig-u2-subgrupos", "fig-alt") and D.U2_SUBGROUP_SIZE == 5


# --- constants typed in formulas and tables -----------------------------------------------


def test_constants_typed_in_formulas_match_cep_u2():
    c = lambda v, d: fmt.br(v, d).replace(",", "{,}")  # noqa: E731  (LaTeX form: 1{,}128)
    for valor in (c(u2.D2_MR, 3), c(u2.E2, 2), c(u2.D4_MR, 3)):
        assert valor in TEXTO, valor
    # the only decimals typed inside display formulas are the three constants of the I-MR chart
    formulas = "\n".join(re.findall(r"\$\$(.*?)\$\$", TEXTO, re.S))
    assert set(re.findall(r"\d\{,\}\d+", formulas)) == {c(u2.D2_MR, 3), c(u2.E2, 2), c(u2.D4_MR, 3)}
    resumo = TEXTO[TEXTO.index("## Resumo"):]
    assert c(u2.E2, 2) in resumo and c(u2.D4_MR, 3) in resumo
    assert u2.E2 == round(3 / u2.D2_MR, 2)


def test_the_text_has_no_typed_copy_of_a_computed_limit(dados):
    """Limits and sums are always inline ``{python}``: no rounded copy of them is typed."""
    _, _, f, li, _ = dados
    fora_de_codigo = re.sub(r"```.*?```", "", TEXTO, flags=re.S)
    fora_de_codigo = re.sub(r"`\{python\}[^`]*`", "", fora_de_codigo)
    digitados = set(re.findall(r"\d+,\d+", fora_de_codigo))
    calculados = {fmt.br(v, d) for v in (f.centro, f.lic, f.lsc, f.lsc_r, f.rbar, li.media, li.lic, li.lsc,
                                         li.lsc_mr, li.mrbar) for d in (3, 4, 5)}
    assert not digitados & calculados, digitados & calculados


# --- page structure ---------------------------------------------------------------------


def test_page_structure_and_placeholders_are_gone():
    assert "STUB" not in TEXTO and "Em construção" not in TEXTO and "Em breve" not in TEXTO
    # the unit-template headings, in order (callout titles are also "## " lines, so look each one up)
    posicoes = [TEXTO.index(f"\n## {t}") for t in (
        "Objetivos de aprendizagem", "Texto", "Exemplos resolvidos", "Simulação {#u2-simulacao}", "Planilha",
        "Questões de autoestudo", "Questões objetivas", "Gabarito comentado", "Resumo", "Referências {.unnumbered}")]
    assert posicoes == sorted(posicoes)
    assert "## Simulação {#u2-simulacao}" in TEXTO
    assert '{{< online "unidades/02-graficos-variaveis.html#u2-simulacao" >}}' in TEXTO
    assert '{{< online "planilhas/u2_controle_variaveis.xlsx"' in TEXTO and "(../planilhas/u2_controle_variaveis.xlsx)" in TEXTO
    assert TEXTO.count("```{ojs}") >= 5 and ".qmd)" not in TEXTO


def test_the_unit_mentions_the_workload_and_questions():
    assert "4 horas" in TEXTO
    assert len(re.findall(r"^\*\*Questão \d\.", TEXTO[TEXTO.index("## Questões de autoestudo"):TEXTO.index("## Questões objetivas")], re.M)) == 3
    assert len(re.findall(r"^\*\*Questão \d[ .(]", TEXTO[TEXTO.index("## Questões objetivas"):TEXTO.index("## Gabarito")], re.M)) == 5


def test_no_unverified_book_citations():
    # The course owner does not have Montgomery: no section or page of it may be cited.
    assert "[VERIFICAR]" not in TEXTO
    raiz = QMD.parent.parent
    fontes = {"unidade": TEXTO[:TEXTO.index("## Referências")], "planilhas": (raiz / "cep" / "planilhas.py").read_text(encoding="utf-8"), "u2": (raiz / "cep" / "u2.py").read_text(encoding="utf-8")}
    for nome, texto in fontes.items():
        assert not re.search(r"montgomery[^\n]{0,40}(ap[êe]ndice|appendix|seção|section|p\.)", texto, re.I), nome
        assert not re.search(r"montgomery, 2013[,;)]", texto, re.I), nome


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


def _node(script: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js not installed")
    saida = subprocess.run([node, "-e", script], check=True, capture_output=True, text=True, timeout=60).stdout
    return json.loads(saida)


def _prelude() -> str:
    return "\n".join(f"const {nome} = {corpo};" for nome, corpo in _celulas_puras())


def test_simulation_pure_cells_exist():
    assert [n for n, _ in _celulas_puras()] == ["regrasWE", "Phi", "cercaValor", "probAcimaAmplitude", "probFora"]


def test_simulation_run_rules_match_cep_u2(dados):
    sub, ind, f, li, _ = dados
    casos = [([s.media for s in sub], f.centro, f.sigma_media),
             ([s.media for s in sub], u2.limites_xbar_r(sub).centro, u2.limites_xbar_r(sub).sigma_media),
             ([r["diametro_mm"] for r in ind], li.media, li.sigma)]
    import random

    rng = random.Random(3)
    for _ in range(30):  # random series, rich in signals
        casos.append(([rng.gauss(0.3, 1.2) for _ in range(40)], 0.0, 1.0))
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(casos)}.map(c => regrasWE(...c))));")
    for (v, c, s), got in zip(casos, js):
        assert {int(k): w for k, w in got.items()} == u2.regras(v, c, s)


def test_simulation_expected_behaviour_matches_cep_u2(dados):
    sub, _, f, _, _ = dados
    lim = {"centro": f.centro, "lic": f.lic, "lsc": f.lsc, "lsc_r": f.lsc_r, "sigma": f.sigma}
    casos = [(0.0, 1.0), (1.0, 1.0), (-1.0, 1.0), (0.0, 2.0), (2.0, 1.5), (0.0, 0.5), (3.0, 3.0)]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(casos)}.map(([d, s]) => "
                           f"probFora({json.dumps(lim)}, 5, d, s))));")
    for (d, s), got in zip(casos, js):
        assert got["xbar"] == pytest.approx(u2.prob_xbar_fora(f, d, s), abs=2e-6), (d, s)
        assert got["r"] == pytest.approx(u2.prob_r_fora(f, s), abs=5e-6), (d, s)


def test_simulation_about_values_match_cep_fmt():
    valores = [370.4, 371.65, 216.7, 364.99, 365.0, 105.0, 99.9, 4.5, 7.49, 1000.0]
    js = _node(_prelude() + f"\nconsole.log(JSON.stringify({json.dumps(valores)}.map(cercaValor)));")
    for v, got in zip(valores, js):
        assert got == fmt.cerca_valor(v), v


# --- review fixes: the false-alarm figure and the NIST citations ---------------------------


def test_false_alarm_figure_is_about_370_everywhere(dados):
    assert fmt.cerca(1 / (1 - u1_dentro_de_3_sigmas())) == "370"
    sub = u2.carregar_subgrupos()
    assert fmt.cerca(u2.subgrupos_ate_sinal(u2.prob_xbar_fora(u2.limites_xbar_r(sub[:BASE])))) == "370", \
        "with the rounded A2 the exact value is 371.65, shown as 'cerca de 370' like the 370.4 of the text"
    assert "`{python} br(arl_regra1, 0)`" not in TEXTO and "arl_x_calmo, 0" not in TEXTO
    assert TEXTO.count("cerca de `{python} cerca(arl_regra1)`") == 2
    assert u2.ALARME_REGRA1_NIST == 371 and "u2.ALARME_REGRA1_NIST" in TEXTO


def u1_dentro_de_3_sigmas():
    from cep import u1

    return u1.dentro_de_k_sigmas(3)


def test_constants_table_caption_cites_nist_only_for_a2_and_d3():
    cap = TEXTO[TEXTO.index("Constantes para gráficos X̄-R"):TEXTO.index("{{#tbl-u2-constantes}}")]
    assert "NIST/SEMATECH (2012, seção 6.3.2.1) confere $A_2$ e $D_3$" in cap and "br(u2.D4_NIST, 3)" in cap
    assert "[VERIFICAR]" not in cap and "MONTGOMERY" not in cap
    assert u2.D4_NIST == 2.115 and u2.D4 == 2.114


def test_rule_3_text_matches_the_data(dados):
    _, _, _, _, regras = dados
    assert regras[3] == [22, 23, 24, 25]
    assert "a regra 3 dá sinal a partir do subgrupo `{python} regras1[3][0]` (nos subgrupos `{python} regras1[3][0]` a `{python} regras1[3][-1]`)" in TEXTO
    assert "ficaram a mais de 1 desvio-padrão abaixo da linha central" in TEXTO


def test_review_wording():
    assert "sob controle" in TEXTO and "como o turno B da Unidade 1" not in TEXTO
    assert "Para responder, consulte o diário de bordo" in TEXTO and "Ajude a resposta" not in TEXTO
    assert "um lote por dia de produção" in TEXTO and "5 eixos" not in TEXTO.replace("# subgrupos de 5 eixos", "")
    assert "seção 5.3.6" not in TEXTO
    assert r"\hat{\sigma}/\sqrt{n} \approx A_2\bar{R}/3" in TEXTO
    assert "tests/test_u2_simulacao.py" not in TEXTO and "tests/test_u2_texto.py" in TEXTO


def test_simulation_wording_edge_cases():
    assert '.replace("-", "\\u2212")' in TEXTO
    assert "em praticamente todo subgrupo" in TEXTO and "continua em" in TEXTO
    assert "Sem mudança no processo" in TEXTO and "inicio <= sim_subgrupos - 8" in TEXTO
