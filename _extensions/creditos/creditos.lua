-- Breaks the credit line of the cover (book.author) between its two phrases, never
-- inside "Guilherme B. Azevedo" and never leaving the "·" hanging at the end of a line.
-- The author in _quarto.yml stays the exact credit line (also in the page and PDF metadata):
-- only its rendering in the title block changes. The HTML keeps the "·" in the text,
-- visually hidden (styles.css); in the PDF the line break takes its place.
local SEP = " · "

local function bloco(texto)
  -- "Role: Name" -> the name does not wrap
  local papel, nome = texto:match("^(.-: )(.+)$")
  local conteudo = papel
    and {pandoc.Str(papel), pandoc.Span(pandoc.Str(nome), {class = "credito-nome"})}
    or {pandoc.Str(texto)}
  return pandoc.Span(conteudo, {class = "credito-parte"})
end

function Meta(meta)
  -- the HTML title block reads `by-author`; the PDF cover reads `authors`
  local lista = quarto.doc.is_format("html") and meta["by-author"] or meta["authors"]
  for _, autor in ipairs(lista or {}) do
    local linha = pandoc.utils.stringify(autor.name.literal)
    local i, f = linha:find(SEP, 1, true)
    if i then
      local antes, depois = linha:sub(1, i - 1), linha:sub(f + 1)
      if quarto.doc.is_format("html") then
        autor.name.literal = pandoc.Inlines({
          bloco(antes), pandoc.Span(pandoc.Str(SEP), {class = "credito-sep"}), bloco(depois)
        })
      elseif quarto.doc.is_format("latex") then
        autor.name.literal = pandoc.Inlines({
          pandoc.Str(antes), pandoc.RawInline("latex", "\\\\ "), pandoc.Str(depois)
        })
      end
    end
  end
  return meta
end
