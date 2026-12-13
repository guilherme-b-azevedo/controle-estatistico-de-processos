# Notes for AI-assisted sessions

Public course "Controle Estatístico de Processos" (series "Engenharia com Dados", course 1). Quarto book: one set of `.qmd` sources builds the site (GitHub Pages) and the PDF.

## Language
- Course text, README, site strings: Brazilian Portuguese (pt-BR), native phrasing, `25,050 mm`, `4,2%`, `11/12/2026`.
- Code, comments, commit messages: English. Data identifiers (columns, file names) stay in Portuguese without accents (`diametro_mm`, `u2_subgrupos.csv`).

## Commands
- `uv sync --group site` · `uv run pytest` · `uv run gerar-dados` · `uv run gerar-planilhas` · `uv run quarto render` (site + PDF in `_book/`).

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
- Work on a branch and open a PR; `main` deploys the public site.
