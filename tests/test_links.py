"""The link checker finds the broken links it is meant to find."""

from pathlib import Path

import pytest

from cep.links import Verificador, formulas_com_chave_escapada, site_url

SITE = "https://exemplo.github.io/curso/"


def _site(tmp_path: Path, paginas: dict[str, str]) -> Path:
    for nome, corpo in paginas.items():
        arquivo = tmp_path / nome
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(f"<html><body>{corpo}</body></html>", encoding="utf-8")
    return tmp_path


def _erros_html(book: Path) -> list[str]:
    v = Verificador(book, site=SITE)
    v.html()
    return v.rel.erros


def test_valid_links_pass(tmp_path):
    book = _site(tmp_path, {
        "index.html": '<a href="./historia.html">h</a> <a href="unidades/u1.html#u1-simulacao">s</a>'
                      f' <a href="{SITE}planilhas/u1.xlsx">p</a> <a href="https://example.org/">e</a>'
                      ' <a href="#topo">t</a> <span id="topo"></span> <a href="mailto:x@example.org">m</a>',
        "historia.html": '<a href="./">início</a>',
        "unidades/u1.html": '<section id="u1-simulacao"></section><a href="../planilhas/u1.xlsx">p</a>',
    })
    (book / "planilhas").mkdir()
    (book / "planilhas" / "u1.xlsx").write_bytes(b"x")
    v = Verificador(book, site=SITE)
    v.html()
    assert v.rel.erros == []
    assert set(v.rel.externos) == {"https://example.org/"}
    assert set(v.rel.do_site) == {f"{SITE}planilhas/u1.xlsx"}


def test_missing_file_and_missing_anchor(tmp_path):
    book = _site(tmp_path, {
        "index.html": '<a href="historia.qmd">a fábrica</a> <a href="u1.html#simulacao">s</a>',
        "u1.html": '<section id="u1-simulacao"></section>',
    })
    erros = _erros_html(book)
    assert len(erros) == 2
    assert "historia.qmd" in erros[0] and "inexistente" in erros[0]
    assert "não há id 'simulacao'" in erros[1]


def test_site_url_must_exist_in_the_build(tmp_path):
    book = _site(tmp_path, {"index.html": f'<a href="{SITE}planilhas/u1.xlsx">p</a>'})
    erros = _erros_html(book)
    assert len(erros) == 1 and f"{SITE}planilhas/u1.xlsx" in erros[0]


def test_accented_anchor(tmp_path):
    book = _site(tmp_path, {"index.html": '<a href="#simula%C3%A7%C3%A3o">s</a><h2 id="simulação"></h2>'})
    assert _erros_html(book) == []


def test_pdf_relative_and_site_links(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from pypdf.annotations import Link

    book = _site(tmp_path, {"index.html": ""})
    escritor = pypdf.PdfWriter()
    escritor.add_blank_page(width=200, height=200)
    for i, url in enumerate(["historia.qmd", f"{SITE}index.html", f"{SITE}planilhas/u9.xlsx"]):
        escritor.add_annotation(0, Link(rect=(10, 10 + 30 * i, 100, 30 + 30 * i), url=url))
    with open(book / "curso.pdf", "wb") as f:
        escritor.write(f)

    v = Verificador(book, site=SITE)
    v.pdf("curso.pdf")
    assert len(v.rel.erros) == 2
    assert any("link relativo 'historia.qmd'" in e for e in v.rel.erros)
    assert any("planilhas/u9.xlsx" in e for e in v.rel.erros)


def test_site_url_read_from_quarto_yml():
    assert site_url() == "https://guilherme-b-azevedo.github.io/controle-estatistico-de-processos/"


def test_formula_with_an_escaped_brace_is_an_error(tmp_path):
    book = _site(tmp_path, {
        "ok.html": r'<span class="math inline">\(\sqrt{0{,}0406 / 5}\)</span>',
        "ruim.html": r'<span class="math inline">\(\sqrt{0\{,\}0406 / 5}\)</span>',
    })
    erros = _erros_html(book)
    assert len(erros) == 1 and erros[0].startswith("ruim.html: fórmula com chave escapada")


def test_the_rendered_course_has_no_escaped_brace_in_formulas():
    """Over the real _book/ (Units 1 to 3 and the rest), when it has been rendered; CI runs this check in
    the build job through ``verificar-links``, which does the same."""
    book = Path(__file__).resolve().parent.parent / "_book"
    paginas = sorted((book / "unidades").glob("*.html"))
    if not paginas:
        pytest.skip("_book/ not rendered")
    assert {p.name for p in paginas} >= {"01-variacao.html", "02-graficos-variaveis.html", "03-graficos-atributos.html", "04-capacidade.html"}
    ruins = {p.name: formulas_com_chave_escapada(p.read_text(encoding="utf-8")) for p in paginas}
    assert not {k: v for k, v in ruins.items() if v}
