-- {{< online "path#anchor" ["link text"] >}}
-- Absolute link to a page or file of the published site: book.site-url + path.
-- Use it in text that only appears in the PDF (`unless-format="html"`), where a
-- relative link cannot work. Without link text, the URL itself is shown.
return {
  ["online"] = function(args, kwargs, meta)
    if #args < 1 then
      error("online shortcode: missing path")
    end
    local base = meta["book"] and meta["book"]["site-url"]
    if base == nil then
      error("online shortcode: book.site-url is not set in _quarto.yml")
    end
    base = (pandoc.utils.stringify(base):gsub("/+$", ""))
    local path = (pandoc.utils.stringify(args[1]):gsub("^/+", ""))
    local url = base .. "/" .. path
    if #args >= 2 then
      return pandoc.Link(pandoc.utils.stringify(args[2]), url)
    end
    return pandoc.Link(url, url, "", {class = "uri"})
  end
}
