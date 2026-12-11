"""Brazilian number formatting for the course text (``1.234,56``)."""


def br(value: float, decimals: int = 2) -> str:
    """Format ``value`` with a decimal comma and dot thousands separator.

    >>> br(1234.5)
    '1.234,50'
    >>> br(25.05, 3)
    '25,050'
    """
    if decimals < 0:
        raise ValueError("decimals must be >= 0")
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def pct(fraction: float, decimals: int = 1) -> str:
    """Format a fraction as a Brazilian percentage: ``0.042`` -> ``'4,2%'``."""
    return f"{br(fraction * 100, decimals)}%"
