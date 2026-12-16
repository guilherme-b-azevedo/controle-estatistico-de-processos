"""Numbers behind Unit 3 ("Gráficos de controle para atributos (p e c)").

Everything the unit quotes is computed here from ``dados/u3_defeituosos.csv`` and
``dados/u3_defeitos.csv``, so the text, the figures, the spreadsheet and the tests
share one source. Only the standard library is used, so the module (and its tests)
run without the site dependencies.

Conventions fixed by the unit text:

- p chart with varying sample size: ``pbar`` is the total of defective shafts over the
  total of inspected shafts of the days used (not the mean of the daily fractions); each
  day has its own limits ``pbar ± 3 sqrt(pbar (1 - pbar) / n_i)``, and a negative lower
  limit is replaced by 0;
- c chart: ``cbar ± 3 sqrt(cbar)``, with a negative lower limit replaced by 0;
- a point is "beyond" a limit when it is strictly outside ``[lic, lsc]``;
- ``excluir`` removes days or samples from the centre-line estimate (Phase I revision),
  but the limits are still returned for every day or sample, so the excluded one can be
  plotted against them;
- the run rules are ``cep.u2.regras`` applied to standardized values (centre 0, sigma 1).

Sources: NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.3.3 (attribute
charts; the u chart is named there), 6.3.3.1 (c chart: Poisson, negative lower limit means
no lower limit, normal approximation adequate when the mean is at least 5), 6.3.3.2
(p chart: binomial, mean p and variance p(1 - p)/n for the fraction) and 7.2.4 (normal
approximation to the binomial: min{Np, N(1 - p)} >= 5).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from cep import datasets as D

ARQUIVO_DEFEITUOSOS = D.DATA_DIR / "u3_defeituosos.csv"
ARQUIVO_DEFEITOS = D.DATA_DIR / "u3_defeitos.csv"

# --- Constants -------------------------------------------------------------------------
K_SIGMA = 3  # width of the limits, in standard deviations of the plotted statistic
# NIST/SEMATECH 6.3.3.1: the normal approximation to the Poisson is adequate when the mean is
# at least 5.
NIST_MEDIA_MINIMA_POISSON = 5
# NIST/SEMATECH 7.2.4: normal approximation to the binomial when min{Np, N(1 - p)} >= 5.
NIST_MINIMO_NP = 5
# NIST/SEMATECH 6.3.3.1: with cbar below 9 the 3-sigma method gives no lower limit, because
# cbar - 3 sqrt(cbar) is positive only when cbar > 9.
C_MINIMO_LIC = K_SIGMA**2
# Sample sizes of the factory (shafts inspected a day), as in the generator.
N_FABRICA = D.U3_INSPECTED


# --- Data -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Dia:
    """One day of final inspection: shafts inspected and shafts rejected."""

    numero: int
    data: str  # ISO date
    inspecionados: int
    defeituosos: int

    @property
    def p(self) -> float:
        return self.defeituosos / self.inspecionados


@dataclass(frozen=True)
class Amostra:
    """One sample of ``U3_SHAFTS_PER_SAMPLE`` shafts and the surface defects counted in it."""

    numero: int
    data: str
    defeitos: int


def carregar_defeituosos(path: Path = ARQUIVO_DEFEITUOSOS) -> list[Dia]:
    """The days of the p-chart file, in order."""
    return [
        Dia(int(r["dia"]), r["data"], int(r["inspecionados"]), int(r["defeituosos"]))
        for r in D.read_csv(path)
    ]


def carregar_defeitos(path: Path = ARQUIVO_DEFEITOS) -> list[Amostra]:
    """The samples of the c-chart file, in order."""
    return [Amostra(int(r["amostra"]), r["data"], int(r["defeitos"])) for r in D.read_csv(path)]


# --- p chart ----------------------------------------------------------------------------


@dataclass(frozen=True)
class LimiteDia:
    """Limits of one day of the p chart (fractions, not percentages)."""

    n: int
    sigma: float  # sqrt(pbar (1 - pbar) / n)
    lsc: float
    lic_bruto: float  # pbar - 3 sigma, may be negative
    lic: float  # max(0, lic_bruto)


def limite_p(pbar: float, n: float) -> LimiteDia:
    """Limits for a sample of ``n`` items when the centre line is ``pbar``."""
    s = math.sqrt(pbar * (1 - pbar) / n)
    bruto = pbar - K_SIGMA * s
    return LimiteDia(n=n, sigma=s, lsc=pbar + K_SIGMA * s, lic_bruto=bruto, lic=max(0.0, bruto))


@dataclass(frozen=True)
class LimitesP:
    """Centre line and daily limits of a p chart."""

    usados: tuple[int, ...]  # day numbers used in pbar
    total_inspecionados: int
    total_defeituosos: int
    pbar: float
    nbar: float  # mean sample size of the days used
    dias: tuple[LimiteDia, ...]  # one entry per day of the list given (excluded days included)

    def do_dia(self, numero: int) -> LimiteDia:
        return self.dias[numero - 1]


def limites_p(dias: list[Dia], excluir=()) -> LimitesP:
    """pbar from the days not in ``excluir`` (total over total) and the limits of every day."""
    fora = set(excluir)
    usados = [d for d in dias if d.numero not in fora]
    ni = sum(d.inspecionados for d in usados)
    di = sum(d.defeituosos for d in usados)
    pbar = di / ni
    return LimitesP(
        usados=tuple(d.numero for d in usados),
        total_inspecionados=ni,
        total_defeituosos=di,
        pbar=pbar,
        nbar=ni / len(usados),
        dias=tuple(limite_p(pbar, d.inspecionados) for d in dias),
    )


def n_minimo_lic(pbar: float) -> float:
    """The lower limit is above zero only when n exceeds 9 (1 - pbar) / pbar."""
    return K_SIGMA**2 * (1 - pbar) / pbar


def fora_p(dias: list[Dia], lim: LimitesP) -> list[int]:
    """Numbers of the days strictly beyond their own limits (rule 1)."""
    return [d.numero for d, l in zip(dias, lim.dias) if d.p > l.lsc or d.p < l.lic]


def escores_z_p(dias: list[Dia], lim: LimitesP) -> list[float]:
    """Each day's fraction in standard deviations of that day's own limits (for the run rules)."""
    return [(d.p - lim.pbar) / l.sigma for d, l in zip(dias, lim.dias)]


# --- c chart ----------------------------------------------------------------------------


@dataclass(frozen=True)
class LimitesC:
    """Centre line and limits of a c chart (defects per sample)."""

    usados: tuple[int, ...]
    total: int
    cbar: float
    sigma: float  # sqrt(cbar)
    lsc: float
    lic_bruto: float
    lic: float


def limites_c(amostras: list[Amostra], excluir=()) -> LimitesC:
    """cbar from the samples not in ``excluir`` and the limits ``cbar ± 3 sqrt(cbar)``."""
    fora = set(excluir)
    usados = [a for a in amostras if a.numero not in fora]
    total = sum(a.defeitos for a in usados)
    cbar = total / len(usados)
    s = math.sqrt(cbar)
    bruto = cbar - K_SIGMA * s
    return LimitesC(
        tuple(a.numero for a in usados), total, cbar, s, cbar + K_SIGMA * s, bruto, max(0.0, bruto)
    )


def fora_c(amostras: list[Amostra], lim: LimitesC) -> list[int]:
    """Numbers of the samples strictly beyond the limits (rule 1)."""
    return [a.numero for a in amostras if a.defeitos > lim.lsc or a.defeitos < lim.lic]


def escores_z_c(amostras: list[Amostra], lim: LimitesC) -> list[float]:
    return [(a.defeitos - lim.cbar) / lim.sigma for a in amostras]


# --- Exact distributions (the normal-approximation section, the questions, the simulation) ---


def binomial_pmf(k: int, n: int, p: float) -> float:
    return math.comb(n, k) * p**k * (1 - p) ** (n - k)


def menor_contagem_acima(n: int, limite: float) -> int:
    """Smallest number of defectives in a sample of ``n`` whose fraction is beyond ``limite``.

    Uses the same comparison as the chart (``k / n > limite``), so a day with that many
    defectives is exactly a day that signals.
    """
    k = max(0, math.floor(n * limite) - 1)
    while k / n <= limite:
        k += 1
    return k


def prob_binomial_acima(n: int, p: float, limite: float) -> float:
    """P(D / n > limite), D ~ Binomial(n, p)."""
    k0 = menor_contagem_acima(n, limite)
    return math.fsum(binomial_pmf(k, n, p) for k in range(k0, n + 1))


def prob_binomial_abaixo(n: int, p: float, limite: float) -> float:
    """P(D / n < limite)."""
    return math.fsum(binomial_pmf(k, n, p) for k in range(n + 1) if k / n < limite)


def poisson_pmf(k: int, media: float) -> float:
    return math.exp(-media) * media**k / math.factorial(k)


def prob_poisson_acima(media: float, limite: float) -> float:
    """P(C > limite), C ~ Poisson(media)."""
    return 1.0 - math.fsum(poisson_pmf(k, media) for k in range(math.floor(limite) + 1))


def prob_poisson_abaixo(media: float, limite: float) -> float:
    """P(C < limite)."""
    if limite <= 0:
        return 0.0
    return math.fsum(poisson_pmf(k, media) for k in range(math.ceil(limite)) if k < limite)


def prob_normal_acima(k: float = K_SIGMA) -> float:
    """P(Z > k) for a standard normal Z (0.00135 for k = 3)."""
    return 0.5 * (1.0 - math.erf(k / math.sqrt(2.0)))


def pontos_ate_sinal(p: float) -> float:
    """Average number of points up to and including the first signal, when each point signals with probability ``p``."""
    return math.inf if p == 0 else 1.0 / p


# --- Expected behaviour of the charts (the simulation and its guided questions) -----------


def prob_sinal_p(pbar: float, n: int, p: float) -> float:
    """P(a day with ``n`` shafts signals) on a p chart centred at ``pbar``, when the true fraction is ``p``."""
    lim = limite_p(pbar, n)
    return prob_binomial_acima(n, p, lim.lsc) + prob_binomial_abaixo(n, p, lim.lic)


def prob_sinal_p_fabrica(pbar: float, p: float) -> float:
    """Same as :func:`prob_sinal_p` when ``n`` is drawn uniformly from the factory range (180 to 260)."""
    ns = range(N_FABRICA[0], N_FABRICA[1] + 1)
    return math.fsum(prob_sinal_p(pbar, n, p) for n in ns) / len(ns)


def prob_sinal_c(cbar: float, media: float) -> float:
    """P(a sample signals) on a c chart centred at ``cbar``, when the true mean is ``media``."""
    s = math.sqrt(cbar)
    lsc, lic = cbar + K_SIGMA * s, max(0.0, cbar - K_SIGMA * s)
    return prob_poisson_acima(media, lsc) + prob_poisson_abaixo(media, lic)
