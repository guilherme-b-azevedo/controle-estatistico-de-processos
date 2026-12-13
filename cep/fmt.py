"""Brazilian number formatting for the course text (``1.234,56``)."""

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


def pct(fraction: float, decimals: int = 1) -> str:
    """Format a fraction as a Brazilian percentage: ``0.042`` -> ``'4,2%'``."""
    return f"{br(fraction * 100, decimals)}%"
