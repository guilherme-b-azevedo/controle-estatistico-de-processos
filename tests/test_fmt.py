import pytest

from cep.fmt import br, pct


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
