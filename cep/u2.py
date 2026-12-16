"""Numbers behind Unit 2 ("Gráficos de controle para variáveis (X̄-R e I-MR)").

Everything the unit quotes is computed here from ``dados/u2_subgrupos.csv`` and
``dados/u2_individuais.csv``, so the text, the figures, the spreadsheet and the
tests share one source. Only the standard library is used, so the module (and
its tests) run without the site dependencies.

Conventions fixed by the unit text:

- a point is "beyond" a limit when it is strictly outside ``[lic, lsc]``;
- the run rules are the Western Electric rules 1 to 4, as listed in
  NIST/SEMATECH e-Handbook, section 6.3.2, applied on both sides of the centre
  line; a rule signals on the point that completes the pattern, and that point
  must itself be beyond the line the rule counts (rule 4: on the counted side);
- rules 2 to 4 are applied only to the X̄ chart and to the I chart (the unit
  does not apply them to R or MR charts).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from pathlib import Path

from cep import datasets as D

ARQUIVO_SUBGRUPOS = D.DATA_DIR / "u2_subgrupos.csv"
ARQUIVO_INDIVIDUAIS = D.DATA_DIR / "u2_individuais.csv"

# --- Control chart constants ----------------------------------------------------------
# The unit uses subgroups of n = 5 (X-bar/R chart) and a moving range of 2 (I-MR chart),
# so only those two sample sizes are tabulated.
#
# n = 5. Montgomery, Introduction to Statistical Quality Control, 7th ed. (Wiley, 2013),
# Appendix VI (A2, D3, D4, d2) [VERIFICAR page]. NIST/SEMATECH e-Handbook of Statistical
# Methods, section 6.3.2.1, tabulates A2 = 0.577 and D3 = 0, and prints D4 = 2.115.
# D4 = 1 + 3 d3/d2 with the unrounded d2 = 2.32593 and d3 = 0.86408 is 2.1145: the table
# value depends on how it is rounded. The unit follows the Montgomery-style table, D4 = 2.114
# (tests/test_u2.py recomputes d2, d3 and the three factors by numerical integration).
A2, D3, D4, D2 = 0.577, 0.0, 2.114, 2.326
N_SUBGRUPO = 5
# n = 2, moving range of two consecutive values. NIST/SEMATECH 6.3.2.1 (D4 = 3.267) and
# 6.3.2.2 (d2 = 1.128); Montgomery 7th ed., Appendix VI [VERIFICAR page]. The unrounded
# D4 = 1 + 3 d3/d2 is 3.2665, between 3.266 and 3.267; the tables print 3.267.
D2_MR, D4_MR, D3_MR = 1.128, 3.267, 0.0
# 3 / d2 for n = 2, rounded to two decimals as in the usual tables (3 / 1.128 = 2.6596).
E2 = 2.66
# NIST/SEMATECH 6.3.2.1 prints D4 = 2.115 for n = 5 (see above); kept to quote it in the text.
D4_NIST = 2.115
# NIST/SEMATECH 6.3.2: with rule 1 alone a false alarm comes "every 371 points on the average"
# (1 / 0.0027 = 370.4); the unit says "cerca de 370" and quotes this value as NIST's.
ALARME_REGRA1_NIST = 371
# NIST/SEMATECH 6.3.2: with the four Western Electric rules, a false alarm every 91.75 points
# on average (Champ and Woodall, 1987). Cited, not computed here.
ALARME_WECO = 91.75


# --- Data -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Subgrupo:
    numero: int
    data_hora: str
    valores: tuple[float, ...]

    @property
    def media(self) -> float:
        return statistics.fmean(self.valores)

    @property
    def amplitude(self) -> float:
        return max(self.valores) - min(self.valores)


def carregar_subgrupos(path: Path = ARQUIVO_SUBGRUPOS) -> list[Subgrupo]:
    """The subgroups of the X-bar/R file, in collection order."""
    valores: dict[int, list[float]] = {}
    carimbo: dict[int, str] = {}
    for r in D.read_csv(path):
        k = int(r["subgrupo"])
        valores.setdefault(k, []).append(float(r["diametro_mm"]))
        carimbo[k] = r["data_hora"]
    return [Subgrupo(k, carimbo[k], tuple(v)) for k, v in sorted(valores.items())]


def carregar_individuais(path: Path = ARQUIVO_INDIVIDUAIS) -> list[dict]:
    """The lots of the I-MR file: ``lote``, ``data`` (ISO) and ``diametro_mm``."""
    return [
        {"lote": int(r["lote"]), "data": r["data"], "diametro_mm": float(r["diametro_mm"])}
        for r in D.read_csv(path)
    ]


# --- X-bar / R chart --------------------------------------------------------------------


@dataclass(frozen=True)
class LimitesXR:
    """Centre lines and 3-sigma limits of an X-bar/R chart computed from ``k`` subgroups (mm)."""

    k: int
    soma_medias: float
    soma_amplitudes: float
    centro: float  # grand mean, x-double-bar
    rbar: float  # mean range
    lsc: float
    lic: float
    lsc_r: float
    lic_r: float
    sigma: float  # Rbar / d2: standard deviation of single shafts
    sigma_media: float  # A2 Rbar / 3, about sigma / sqrt(n) (A2 is rounded): standard deviation of a subgroup mean


def limites_xbar_r(subgrupos: list[Subgrupo]) -> LimitesXR:
    if any(len(s.valores) != N_SUBGRUPO for s in subgrupos):
        raise ValueError(f"the constants in this module are for subgroups of {N_SUBGRUPO}")
    medias = [s.media for s in subgrupos]
    amplitudes = [s.amplitude for s in subgrupos]
    centro, rbar = statistics.fmean(medias), statistics.fmean(amplitudes)
    return LimitesXR(
        k=len(subgrupos),
        soma_medias=math.fsum(medias),
        soma_amplitudes=math.fsum(amplitudes),
        centro=centro,
        rbar=rbar,
        lsc=centro + A2 * rbar,
        lic=centro - A2 * rbar,
        lsc_r=D4 * rbar,
        lic_r=D3 * rbar,
        sigma=rbar / D2,
        sigma_media=A2 * rbar / 3,
    )


# --- I-MR chart -------------------------------------------------------------------------


def amplitudes_moveis(x) -> list[float]:
    """Moving ranges of two: ``MR_i = |x_i - x_(i-1)|``; one fewer than the values."""
    return [abs(x[i] - x[i - 1]) for i in range(1, len(x))]


@dataclass(frozen=True)
class LimitesIMR:
    """Centre lines and limits of an I-MR chart (mm)."""

    n: int
    soma: float
    media: float
    soma_mr: float
    mrbar: float
    lsc: float
    lic: float
    lsc_mr: float
    lic_mr: float
    sigma: float  # MRbar / d2: standard deviation of single values


def limites_imr(x) -> LimitesIMR:
    mr = amplitudes_moveis(x)
    media, mrbar = statistics.fmean(x), statistics.fmean(mr)
    return LimitesIMR(
        n=len(x),
        soma=math.fsum(x),
        media=media,
        soma_mr=math.fsum(mr),
        mrbar=mrbar,
        lsc=media + E2 * mrbar,
        lic=media - E2 * mrbar,
        lsc_mr=D4_MR * mrbar,
        lic_mr=D3_MR * mrbar,
        sigma=mrbar / D2_MR,
    )


# --- Signals ----------------------------------------------------------------------------


def fora(valores, lic: float, lsc: float) -> list[int]:
    """1-based positions of the values strictly beyond a limit (rule 1)."""
    return [i for i, v in enumerate(valores, start=1) if v < lic or v > lsc]


def escores_z(valores, centro: float, sigma: float) -> list[float]:
    return [(v - centro) / sigma for v in valores]


def regras(valores, centro: float, sigma: float) -> dict[int, list[int]]:
    """Western Electric rules 1 to 4 (NIST/SEMATECH e-Handbook, section 6.3.2).

    ``sigma`` is the standard deviation of the plotted statistic (for the X-bar chart,
    ``sigma_media``). Returns, for each rule, the 1-based positions where it signals.
    A rule signals at point ``i`` when the window ending at ``i`` is complete, point ``i`` is
    itself one of the counted points, and the window holds enough of them on one side:

    1. ``i`` is more than 3 sigma from the centre line;
    2. two of the last three points are more than 2 sigma away, on the same side;
    3. four of the last five points are more than 1 sigma away, on the same side;
    4. the last eight points are on the same side of the centre line.
    """
    z = escores_z(valores, centro, sigma)
    out: dict[int, list[int]] = {1: [], 2: [], 3: [], 4: []}
    for i in range(len(z)):
        for lado in (1, -1):
            zi = lado * z[i]

            def janela(k: int) -> list[float]:
                return [lado * v for v in z[max(0, i - k + 1): i + 1]]

            if zi > 3:
                out[1].append(i + 1)
            if zi > 2 and len(janela(3)) == 3 and sum(v > 2 for v in janela(3)) >= 2:
                out[2].append(i + 1)
            if zi > 1 and len(janela(5)) == 5 and sum(v > 1 for v in janela(5)) >= 4:
                out[3].append(i + 1)
            if len(janela(8)) == 8 and all(v > 0 for v in janela(8)):
                out[4].append(i + 1)
    return out


# --- Expected behaviour of the X-bar/R chart (used by the simulation and its guided questions)


def phi(z: float) -> float:
    """Standard normal cumulative distribution function."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def prob_acima_amplitude(w: float, n: int = N_SUBGRUPO, passos: int = 2000) -> float:
    """P(W > w), W the range of n standard normal values (trapezoidal integration).

    ``P(W <= w) = n * integral phi(x) [Phi(x + w) - Phi(x)]^(n - 1) dx``.
    """
    if w <= 0:
        return 1.0
    a, b = -8.0, 8.0
    h = (b - a) / passos
    soma = 0.0
    for j in range(passos + 1):
        x = a + j * h
        f = math.exp(-x * x / 2) / math.sqrt(2 * math.pi) * (phi(x + w) - phi(x)) ** (n - 1)
        soma += f * (0.5 if j in (0, passos) else 1.0)
    return max(0.0, 1.0 - n * soma * h)


def prob_xbar_fora(lim: LimitesXR, deslocamento: float = 0.0, dispersao: float = 1.0) -> float:
    """P(a subgroup mean falls beyond the limits of ``lim``).

    The process mean moves by ``deslocamento`` standard deviations of single shafts
    (``lim.sigma``) and the standard deviation is multiplied by ``dispersao``.
    """
    media = lim.centro + deslocamento * lim.sigma
    desvio = dispersao * lim.sigma / math.sqrt(N_SUBGRUPO)
    return phi((lim.lic - media) / desvio) + 1.0 - phi((lim.lsc - media) / desvio)


def prob_r_fora(lim: LimitesXR, dispersao: float = 1.0) -> float:
    """P(a subgroup range exceeds the UCL of the R chart of ``lim``)."""
    return prob_acima_amplitude(lim.lsc_r / (dispersao * lim.sigma))


def subgrupos_ate_sinal(p: float) -> float:
    """Average number of subgroups up to and including the first point beyond a limit."""
    return math.inf if p == 0 else 1.0 / p
