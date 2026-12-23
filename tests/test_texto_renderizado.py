"""Checks of the course text that only show up after Quarto and Pandoc have run (Units 1 to 4).

Two ways the text breaks silently:

* a ``$`` that pandoc does not take as the end of a math span (it does not close one before a digit, as in
  ``$-$4,88``), which then shows up literally in the HTML and in the PDF;
* a character the PDF body font does not have (sigma, subscript digits, ...) outside math, which the PDF
  prints as a missing glyph.

The source checks always run; the ones over ``_book/`` run when the course has been rendered (CI renders it
in the build job, then ``verificar-links`` runs; locally run ``uv run quarto render`` first).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
UNIDADES = sorted((RAIZ / "unidades").glob("0[1-4]-*.qmd"))
BOOK = RAIZ / "_book"

# letters and signs that the PDF body font lacks; ² and ³ (Latin-1) are fine and are not listed
FORA_DA_FONTE = re.compile("[\u0370-\u03ff\u2080-\u209f\u1d62-\u1d6a]")


def _prosa(texto: str) -> str:
    """The text of a .qmd that goes to the reader as running text or caption: no HTML-only cells (OJS), no
    listings (``echo: true``, set in a monospaced font), no math spans and no inline code."""
    texto = re.sub(r"```\{ojs\}.*?```", "", texto, flags=re.S)
    texto = re.sub(r"```\{python\}\n#\| echo: true.*?```", "", texto, flags=re.S)
    texto = re.sub(r"\$[^$\n]*\$", "", texto)
    return re.sub(r"`[^`\n]*`", "", texto)


def test_there_are_four_units():
    assert [p.name[:2] for p in UNIDADES] == ["01", "02", "03", "04"]


@pytest.mark.parametrize("unidade", UNIDADES, ids=lambda p: p.name)
def test_prose_and_captions_keep_greek_letters_and_subscripts_inside_math(unidade):
    ruins = [(i, l.strip()[:90]) for i, l in enumerate(_prosa(unidade.read_text(encoding="utf-8")).splitlines(), 1)
             if FORA_DA_FONTE.search(l)]
    assert not ruins, "write these as math ($2\\sigma$, $d_2$), the PDF font has no such glyphs:\n" + "\n".join(map(str, ruins))


@pytest.mark.parametrize("unidade", UNIDADES, ids=lambda p: p.name)
def test_no_dollar_sign_sits_right_before_inline_code(unidade):
    """``$-$`{python} x` `` gives ``$-$4,88`` once the code runs, and pandoc does not close math before a digit."""
    texto = unidade.read_text(encoding="utf-8")
    ruins = [m.group(0) for m in re.finditer(r"\$`\{python\}[^`]*`", texto)]
    assert not ruins, ruins


class _TextoVisivel(HTMLParser):
    """Text of an HTML page outside scripts, styles, code and math."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self._pilha: list[bool] = []  # one entry per open element: does it hide its text?

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "hr", "img", "meta", "link", "input", "source", "col", "wbr", "area", "base"}:
            return
        classes = (dict(attrs).get("class") or "").split()
        oculta = tag in {"script", "style", "code", "pre", "textarea", "annotation", "title"} or "math" in classes
        self._pilha.append(oculta)

    def handle_endtag(self, tag):
        if self._pilha:
            self._pilha.pop()

    def handle_data(self, data):
        if not any(self._pilha):
            self.partes.append(data)


def _paginas_html() -> list[Path]:
    paginas = sorted((BOOK / "unidades").glob("0[1-4]-*.html"))
    if len(paginas) < 4:
        pytest.skip("_book/ not rendered")
    return paginas


def test_rendered_html_has_no_literal_dollar_sign_in_the_text():
    ruins = {}
    for pagina in _paginas_html():
        leitor = _TextoVisivel()
        leitor.feed(pagina.read_text(encoding="utf-8"))
        texto = "".join(leitor.partes)
        achados = [texto[max(0, m.start() - 25): m.end() + 25].replace("\n", " ") for m in re.finditer(r"\$", texto)]
        if achados:
            ruins[pagina.name] = achados[:5]
    assert not ruins, ruins


def test_rendered_pdf_has_no_literal_dollar_sign_and_no_missing_glyph():
    pdf = next(iter(BOOK.glob("*.pdf")), None)
    if pdf is None:
        pytest.skip("PDF not rendered")
    pdftotext = shutil.which("pdftotext")
    if pdftotext is None:
        pytest.skip("pdftotext not installed")
    texto = subprocess.run([pdftotext, str(pdf), "-"], check=True, capture_output=True, text=True, timeout=120).stdout
    ruins = [texto[max(0, m.start() - 25): m.end() + 25].replace("\n", " ") for m in re.finditer(r"\$|\ufffd", texto)]
    assert not ruins, ruins[:8]


def test_the_book_author_carries_the_exact_credit_line_and_no_pilot_notice_is_left():
    from cep.planilhas import CREDITO

    quarto = (RAIZ / "_quarto.yml").read_text(encoding="utf-8")
    assert f'author: "{CREDITO}"' in quarto
    for nome in ("README.md", "index.qmd"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert CREDITO.replace("Guilherme B. Azevedo", "**Guilherme B. Azevedo**") in texto, nome
        assert "piloto" not in texto.lower(), nome
