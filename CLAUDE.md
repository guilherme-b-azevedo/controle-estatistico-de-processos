# Notes for AI-assisted sessions

Public course "Controle Estatístico de Processos" (series "Engenharia com Dados", course 1). Quarto book: one set of `.qmd` sources builds the site (GitHub Pages) and the PDF.

## Language
- Course text, README, site strings: Brazilian Portuguese (pt-BR), native phrasing, `25,050 mm`, `4,2%`, `11/12/2026`.
- Code, comments, commit messages: English. Data identifiers (columns, file names) stay in Portuguese without accents (`diametro_mm`, `u2_subgrupos.csv`).

## Commands
- `uv sync --group site` · `uv run pytest` · `uv run gerar-dados` · `uv run gerar-planilhas` · `uv run quarto render` (site + PDF in `_book/`) · `uv run verificar-links` (links in `_book/`; `--online` also requests every absolute URL).

## Rules
- Every number in the text comes from code: use inline `{python}` expressions and `cep.fmt.br()` for pt-BR formatting; never type a computed number by hand.
- Data are simulated with fixed seeds in `cep/datasets.py`. After changing the generator, run `uv run gerar-dados` and commit the CSVs; the tests fail if they are stale and check each teaching signal.
- Spreadsheets in `planilhas/` are built by `cep/planilhas.py` (openpyxl; formulas only, English function names, no macros or array formulas). After changing the builder or the data, run `uv run gerar-planilhas` and commit the `.xlsx`; the tests recalculate every formula and compare it with `cep/u1.py`.
- Interactive simulations use Observable JS inside `::: {.content-visible when-format="html"}`, with a short note for the PDF in `unless-format="html"`.
- Links between pages: cross-references to the chapter or section id (`[texto](#sec-historia)`, `@sec-variacao`), never `[texto](pagina.qmd)`, which stays a dead relative link in the PDF.
- Links to the published site from text that only appears in the PDF: the `online` shortcode, `{{< online "caminho#ancora" >}}` (shows the URL) or `{{< online "caminho" "texto" >}}`; it prefixes `book.site-url`. HTML text uses relative links (`../planilhas/u1_variacao.xlsx`).
- Each unit's `## Simulação` heading has the id `uN-simulacao` (`{#u1-simulacao}`); the PDF note in that section deep-links to it: `{{< online "unidades/01-variacao.html#u1-simulacao" >}}`.
- Unit pages follow the unit template headings already in `unidades/*.qmd`.
- Credit line (exact): "Curadoria e revisão técnica: Guilherme B. Azevedo · conteúdo produzido com apoio de IA".
- Never invent references, quotes or sources; mark anything unverified `[VERIFICAR]`.
- The course owner does not have Montgomery's book (decided 2026-12-16): never cite a section, page or table of it. Support claims with sources that can be opened (NIST/SEMATECH e-Handbook, papers) or with a calculation the tests check, and soften or drop what has no such support. Montgomery stays in the reference list as further reading.
- Work on a branch and open a PR; `main` deploys the public site.

## Link check (before announcing a unit)
- CI, on every PR: the `build` job runs `verificar-links` on the fresh build. Relative links and anchors must resolve in `_book/`; the PDF may not contain relative links or links that land on page 1; every link to the published site must name a file of the build. Links to the site and to `blob/main/...` on GitHub that are new in a PR only resolve after the merge.
- After the merge: the `links-online` job (after `deploy`) requests every absolute URL of the published site and PDF. It must be green before the unit is announced; if it fails, fix and redeploy.
- Then, by hand: open the published PDF and click the new unit's links (simulation, spreadsheet, data, cross-references); open the unit's page and download the spreadsheet.
