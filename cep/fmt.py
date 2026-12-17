"""Brazilian number formatting for the course text (``1.234,56``)."""

import math

MINUS = "\u2212"  # typographic minus sign


def br(value: float, decimals: int = 2) -> str:
    """Format ``value`` with a decimal comma and dot thousands separator.

    >>> br(1234.5)
    '1.234,50'
    >>> br(25.05, 3)
    '25,050'

    Negative values take the minus sign (U+2212), not a hyphen; a value that
    rounds to zero takes no sign.

    >>> br(-4.5, 1)
    '\u22124,5'
    >>> br(-0.0004, 3)
    '0,000'
    """
    if decimals < 0:
        raise ValueError("decimals must be >= 0")
    text = f"{abs(value):,.{decimals}f}"
    text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    if value < 0 and text.strip("0,.") != "":
        text = MINUS + text
    return text


def cerca(value: float) -> str:
    """Format an "about" figure: values of 100 or more go to the nearest 10, smaller ones keep one decimal.

    Used after "cerca de" for averages such as the 370.4 subgroups between false alarms. The
    simulation page does the same in JavaScript (``cercaValor``), and a test compares the two.

    >>> cerca(370.4)
    '370'
    >>> cerca(371.65)
    '370'
    >>> cerca(216.7)
    '220'
    >>> cerca(4.5015)
    '4,5'
    """
    return br(cerca_valor(value), 0 if value >= 100 else 1)


def cerca_valor(value: float) -> float:
    """The number behind :func:`cerca` (rounding half up, like JavaScript's ``Math.floor(v + 0.5)``)."""
    return math.floor(value / 10 + 0.5) * 10 if value >= 100 else value


def pct(fraction: float, decimals: int = 1) -> str:
    """Format a fraction as a Brazilian percentage: ``0.042`` -> ``'4,2%'``."""
    return f"{br(fraction * 100, decimals)}%"


def saida_html() -> bool:
    """True when Quarto is rendering an HTML format, where ``ojs_define`` is useful.

    Quarto defines ``ojs_define`` in every format, but outside HTML it prints the
    text ``<IPython.core.display.HTML object>`` at the top of the chapter. Outside
    Quarto (tests, scripts) there is no render, so the answer is False.
    """
    import json
    import os

    try:
        with open(os.environ["QUARTO_EXECUTE_INFO"], encoding="utf-8") as f:
            info = json.load(f)
        return str(info["format"]["pandoc"]["to"]).startswith("html")
    except (KeyError, OSError, ValueError):
        return False
