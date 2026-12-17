import pytest

from cep.fmt import br, pct, saida_html


@pytest.mark.parametrize(
    "value, decimals, expected",
    [
        (1234.56, 2, "1.234,56"),
        (25.05, 3, "25,050"),
        (0.0, 2, "0,00"),
        (-1234567.891, 1, "\u22121.234.567,9"),
        (-0.0004, 3, "0,000"),
        (-0.0006, 3, "\u22120,001"),
        (12, 0, "12"),
    ],
)
def test_br(value, decimals, expected):
    assert br(value, decimals) == expected


def test_br_rejects_negative_decimals():
    with pytest.raises(ValueError):
        br(1.0, -1)


def test_pct():
    assert pct(0.1346, 2) == "13,46%"
    assert pct(-0.021, 1) == "\u22122,1%"
    assert pct(0.04) == "4,0%"


@pytest.mark.parametrize("to, expected", [("html", True), ("html5", True), ("pdf", False), ("latex", False)])
def test_saida_html_reads_the_format_quarto_is_rendering(tmp_path, monkeypatch, to, expected):
    info = tmp_path / "info.json"
    info.write_text('{"format": {"pandoc": {"to": "%s"}}}' % to, encoding="utf-8")
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(info))
    assert saida_html() is expected


def test_saida_html_is_false_outside_quarto(monkeypatch, tmp_path):
    monkeypatch.delenv("QUARTO_EXECUTE_INFO", raising=False)
    assert saida_html() is False
    monkeypatch.setenv("QUARTO_EXECUTE_INFO", str(tmp_path / "missing.json"))
    assert saida_html() is False
