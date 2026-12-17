"""Link check for the rendered course (site and PDF in ``_book/``).

Run ``uv run verificar-links`` after ``quarto render``. It checks, without
network access:

- every ``href``/``src`` in the HTML pages: relative links must point to a file
  in ``_book/``, and a ``#fragment`` to an ``id`` in the target page;
- every link in the PDF: no relative URIs (they go nowhere in a PDF), internal
  links resolve to a named destination other than the first page;
- every absolute link to the published site (``book.site-url``), in the HTML
  and in the PDF, is checked against ``_book/``: the file it names will be served
  after the next deploy;
- every formula in the HTML pages: no escaped brace (backslash and brace) inside ``<span class="math ...">``.
  Quarto escapes the braces of a ``{,}`` (decimal comma) that an inline
  ``{python}`` expression puts inside ``$...$``, and the page then shows them
  literally. The formula must be written whole by Python (``cep.fmt`` helpers).

With ``--online``, it also requests every absolute URL (the published site and
external pages) over HTTP. Run that after the GitHub Pages deploy; CI does it in
the ``links-online`` job.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

RAIZ = Path(__file__).resolve().parents[1]
BOOK_DIR = RAIZ / "_book"
QUARTO_YML = RAIZ / "_quarto.yml"
PDF_NOME = "controle-estatistico-de-processos.pdf"
IGNORAR_PASTAS = {"site_libs"}
ESQUEMAS_IGNORADOS = ("mailto:", "javascript:", "data:", "tel:")
# Some sites refuse automated requests; a 403 or 429 means "not verified", not "broken".
STATUS_NAO_VERIFICADO = {401, 403, 429}
USER_AGENT = "Mozilla/5.0 (compatible; course-link-check/1.0)"


def site_url(quarto_yml: Path = QUARTO_YML) -> str:
    """``book.site-url`` from ``_quarto.yml``, with a trailing slash."""
    m = re.search(r"^\s*site-url:\s*(\S+)\s*$", quarto_yml.read_text(encoding="utf-8"), re.M)
    if not m:
        raise ValueError(f"site-url not found in {quarto_yml}")
    return m.group(1).rstrip("/") + "/"


class _Pagina(HTMLParser):
    """Collects the ids and the links of one HTML page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        if tag in ("a", "area") and a.get("href"):
            self.links.append(a["href"])
        elif tag in ("img", "source", "script", "iframe") and a.get("src"):
            self.links.append(a["src"])
        elif tag == "link" and a.get("href") and "stylesheet" in (a.get("rel") or ""):
            self.links.append(a["href"])


def ler_pagina(path: Path) -> _Pagina:
    p = _Pagina()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def formulas_com_chave_escapada(html: str) -> list[str]:
    """The formulas (``<span class="math ...">``) of a page that contain a literal ``\\{``."""
    return [m.group(1)[:80] for m in re.finditer(r'<span class="math [^"]*">(.*?)</span>', html, re.S)
            if "\\{" in m.group(1)]


@dataclass
class Relatorio:
    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    externos: dict[str, set[str]] = field(default_factory=dict)  # url -> where it appears
    do_site: dict[str, set[str]] = field(default_factory=dict)  # absolute site urls -> where
    verificados: int = 0

    def anotar(self, destino: dict[str, set[str]], url: str, origem: str) -> None:
        destino.setdefault(url, set()).add(origem)


class Verificador:
    def __init__(self, book_dir: Path = BOOK_DIR, site: str | None = None) -> None:
        self.book = book_dir.resolve()
        self.site = site or site_url()
        self._paginas: dict[Path, _Pagina] = {}
        self.rel = Relatorio()

    def _pagina(self, path: Path) -> _Pagina:
        if path not in self._paginas:
            self._paginas[path] = ler_pagina(path)
        return self._paginas[path]

    def _local(self, url: str, origem: str, mostrar: str | None = None) -> None:
        """Checks a link that must resolve to a file in ``_book/`` (and an id in it)."""
        self.rel.verificados += 1
        mostrar = mostrar or url
        endereco, fragmento = urldefrag(url)
        caminho = unquote(urlsplit(endereco).path)
        alvo = (self.book / caminho.lstrip("/")).resolve()
        if caminho == "" or caminho.endswith("/"):
            alvo = alvo / "index.html"
        if self.book not in alvo.parents and alvo != self.book:
            self.rel.erros.append(f"{origem}: {mostrar} aponta para fora do site")
            return
        if not alvo.is_file():
            self.rel.erros.append(f"{origem}: {mostrar} -> arquivo inexistente "
                                  f"{alvo.relative_to(self.book).as_posix()}")
            return
        if fragmento and alvo.suffix == ".html":
            ids = self._pagina(alvo).ids
            if fragmento not in ids and unquote(fragmento) not in ids:
                self.rel.erros.append(f"{origem}: {mostrar} -> não há id '{unquote(fragmento)}' em "
                                      f"{alvo.relative_to(self.book).as_posix()}")

    def _absoluto(self, url: str, origem: str) -> None:
        if url.startswith(self.site):
            self.rel.anotar(self.rel.do_site, url, origem)
            self._local(url[len(self.site):], origem, mostrar=url)
        else:
            self.rel.anotar(self.rel.externos, urldefrag(url)[0], origem)

    def html(self) -> None:
        paginas = [p for p in sorted(self.book.rglob("*.html"))
                   if not IGNORAR_PASTAS & set(p.relative_to(self.book).parts)]
        if not paginas:
            self.rel.erros.append(f"nenhuma página HTML em {self.book}; rode quarto render antes")
        for pagina in paginas:
            rel = pagina.relative_to(self.book).as_posix()
            for formula in formulas_com_chave_escapada(pagina.read_text(encoding="utf-8")):
                self.rel.erros.append(f"{rel}: fórmula com chave escapada (\\{{): {formula}")
            for link in self._pagina(pagina).links:
                if link.startswith(ESQUEMAS_IGNORADOS) or link == "#":
                    continue
                if urlsplit(link).scheme in ("http", "https"):
                    self._absoluto(link, rel)
                elif link.startswith("//"):
                    self._absoluto("https:" + link, rel)
                else:
                    # resolve relative to the page, then check it inside _book/
                    self._local(urljoin(rel, link), rel)

    def pdf(self, nome: str = PDF_NOME) -> None:
        from pypdf import PdfReader  # dev dependency, only needed here

        arquivo = self.book / nome
        if not arquivo.is_file():
            self.rel.erros.append(f"PDF {nome} não encontrado; rode quarto render antes")
            return
        leitor = PdfReader(arquivo)
        destinos = leitor.named_destinations
        for n, pagina in enumerate(leitor.pages, start=1):
            origem = f"{nome} p. {n}"
            for anotacao in pagina.get("/Annots") or []:
                anotacao = anotacao.get_object()
                if anotacao.get("/Subtype") != "/Link":
                    continue
                acao = anotacao.get("/A")
                acao = acao.get_object() if acao is not None else {}
                tipo = acao.get("/S")
                if tipo == "/URI":
                    uri = str(acao.get("/URI"))
                    if urlsplit(uri).scheme in ("http", "https"):
                        self._absoluto(uri, origem)
                    elif not uri.startswith(ESQUEMAS_IGNORADOS):
                        self.rel.verificados += 1
                        self.rel.erros.append(f"{origem}: link relativo '{uri}' não leva a lugar nenhum no PDF")
                elif tipo == "/GoTo" or "/Dest" in anotacao:
                    self.rel.verificados += 1
                    destino = acao.get("/D") if tipo == "/GoTo" else anotacao.get("/Dest")
                    if isinstance(destino, str) or hasattr(destino, "encode"):
                        nome_destino = str(destino)
                        if nome_destino not in destinos:
                            self.rel.erros.append(f"{origem}: link interno para destino inexistente '{nome_destino}'")
                        elif nome_destino == "Doc-Start":
                            self.rel.erros.append(f"{origem}: link interno cai na primeira página "
                                                  "(destino sem âncora)")
                elif tipo == "/Launch":
                    self.rel.verificados += 1
                    self.rel.erros.append(f"{origem}: link abre um arquivo local")

    def online(self, tentativas: int = 3, espera: float = 10.0) -> None:
        urls = sorted(set(self.rel.externos) | {urldefrag(u)[0] for u in self.rel.do_site})

        def pedir(url: str) -> tuple[str, int | None, str]:
            erro = ""
            for i in range(tentativas):
                for metodo in ("HEAD", "GET"):
                    req = urllib.request.Request(url, method=metodo, headers={"User-Agent": USER_AGENT})
                    try:
                        with urllib.request.urlopen(req, timeout=30) as resp:
                            return url, resp.status, ""
                    except urllib.error.HTTPError as e:
                        if metodo == "HEAD" and e.code in (403, 404, 405, 501):
                            continue  # some servers do not answer HEAD; try GET
                        if e.code < 500 and e.code != 429:
                            return url, e.code, ""
                        erro = f"HTTP {e.code}"
                    except (urllib.error.URLError, TimeoutError, OSError) as e:
                        erro = str(getattr(e, "reason", e))
                    break
                if i + 1 < tentativas:
                    time.sleep(espera)
            codigo = int(erro[5:]) if erro.startswith("HTTP ") else None
            return url, codigo, erro

        with ThreadPoolExecutor(max_workers=8) as pool:
            for url, codigo, erro in pool.map(pedir, urls):
                self.rel.verificados += 1
                onde = ", ".join(sorted(self.rel.externos.get(url, set())
                                        | {o for u, os_ in self.rel.do_site.items()
                                           if urldefrag(u)[0] == url for o in os_}))
                if codigo is not None and 200 <= codigo < 400:
                    continue
                if codigo in STATUS_NAO_VERIFICADO:
                    self.rel.avisos.append(f"{url}: HTTP {codigo}, não verificado (em {onde})")
                else:
                    self.rel.erros.append(f"{url}: {erro or f'HTTP {codigo}'} (em {onde})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica os links do site e do PDF gerados em _book/.")
    parser.add_argument("--pasta", type=Path, default=BOOK_DIR, help="pasta gerada pelo Quarto")
    parser.add_argument("--online", action="store_true",
                        help="também acessa cada URL absoluta (rode depois da publicação)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    v = Verificador(args.pasta)
    v.html()
    v.pdf()
    if args.online:
        v.online()
    r = v.rel
    for aviso in r.avisos:
        print(f"aviso: {aviso}")
    for erro in r.erros:
        print(f"ERRO: {erro}")
    print(f"{r.verificados} links verificados, {len(r.do_site)} para o site publicado, "
          f"{len(r.externos)} externos{'' if args.online else ' (não acessados; use --online)'}; "
          f"{len(r.erros)} erro(s), {len(r.avisos)} aviso(s).")
    return 1 if r.erros else 0


if __name__ == "__main__":
    sys.exit(main())
