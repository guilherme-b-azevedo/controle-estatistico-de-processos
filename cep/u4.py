"""Numbers behind Unit 4 ("Capacidade do processo (Cp e Cpk)").

Everything the unit quotes is computed here from ``dados/u4_capacidade.csv`` (25 hourly
subgroups of 5 shafts) and, for the "antes e depois" and the questions, from the Unit 1 and
Unit 2 data, so the text, the figures, the spreadsheet, the simulation and the tests share
one source. Only the standard library is used (plus ``cep.u2``, which uses it too), so the
module and its tests run without the site dependencies.

Conventions fixed by the unit text:

- the stability check is the X-bar/R chart of ``cep.u2`` with the limits computed from all
  25 subgroups (Phase I) and the Western Electric rules 1 to 4 (``cep.u2.regras``) on the
  X-bar chart; capability is computed only after it shows no signal;
- Cp, Cpk, Cpu and Cpl use the within-subgroup estimate ``sigma = Rbar / d2`` (NIST/SEMATECH
  6.3.2.1) and the grand mean; Pp, Ppk, Ppu and Ppl use the same formulas with the overall
  sample standard deviation ``s`` of all the values (divisor ``n - 1``) and the overall mean.
  The "P" names are a course convention, as in Minitab's support pages (potential/within
  versus overall); NIST/SEMATECH 6.1.6 writes its estimators with ``s`` and calls them Cp and
  Cpk;
- fractions out of specification come from the normal model with the given mean and sigma
  ("ppm" = parts per million);
- the approximate 95% interval for Cpk is the one NIST/SEMATECH 6.1.6 says is "commonly used
  in practice": ``Cpk +/- z sqrt(1/(9n) + Cpk^2/(2(n - 1)))``, valid for ``n >= 25``; it is
  presented with estimates that use ``s``, so with ``Rbar / d2`` the real spread is a little
  wider (``simular_cpk`` and the tests show it).

Sources (all open pages): NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.1.5
(why capability, improvement order), 6.1.6 (definitions, Cp = (Cpu + Cpl)/2, the k form, the
table of rejects for a centred process, sample size advice, the interval for Cpk, non-normal
data) and 6.3.2.1 (sigma = Rbar / d2); Minitab support, "Interpret the key results for Normal
Capability Analysis" (within versus overall, the 1.33 benchmark many industries use, Ppk close
to Cpk when the process is in control) and "Methods and formulas for methods used in Normal
Capability Analysis" (overall sigma is S).
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass
from pathlib import Path

from cep import datasets as D
from cep import u2

ARQUIVO = D.DATA_DIR / "u4_capacidade.csv"
LIE, LSE, NOMINAL = D.LSL_MM, D.USL_MM, D.NOMINAL_MM

# --- Constants -------------------------------------------------------------------------
# Story (invented for teaching, DECISIONS.md 22): the customer's contract asks for Cpk >= 1.33.
# 1.33 is also the benchmark Minitab's "Interpret the key results" page says many industries use.
CPK_CONTRATO = 1.33
# NIST/SEMATECH 6.1.6: "Large enough is generally thought to be about 50 independent data values."
NIST_N_GRANDE = 50
# NIST/SEMATECH 6.1.6: "the sample size should be at least 25 before these approximations are valid"
NIST_N_APROX = 25
# NIST/SEMATECH 6.1.6: "In general, however, we need n >= 100 for capability studies."
NIST_N_ESTUDO = 100
# NIST/SEMATECH 6.1.6, table "Translating capability into rejects" (centred process), as printed:
# Cp 1.00 -> 0.27 %, 1.33 -> 64 ppm, 1.66 -> 0.6 ppm, 2.00 -> 2 ppb; the columns are USL - LSL of
# 6, 8, 10 and 12 sigma (Cp = width / 6). The table rounds 8/6 = 1.3333 to 1.33 and 10/6 to 1.66;
# the exact reject fractions are 2 (1 - Phi(3 Cp)): 63.3 ppm for 8 sigma.
NIST_TABELA_CP = (1.00, 1.33, 1.66, 2.00)
NIST_TABELA_LARGURAS = (6, 8, 10, 12)  # USL - LSL in sigmas
NIST_TABELA_PPM_133 = 64  # printed for 8 sigma
# NIST/SEMATECH 6.1.6, worked example: "We would like to have Cpk at least 1.0".
NIST_CPK_EXEMPLO = 1.0
# z(0.975), for the 95% interval of NIST/SEMATECH 6.1.6 (1.96 rounded).
Z95 = statistics.NormalDist().inv_cdf(0.975)
# Simulation of the Cpk estimates: number of studies and seed behind the sentences of the unit
# (the page's own simulation draws fewer, ``SIM_ESTUDOS_PAGINA``, with its own generator).
SIM_REPETICOES = 10_000
SIM_SEMENTE = 4
SIM_ESTUDOS_PAGINA = 2_000


def phi(z: float) -> float:
    """Standard normal cumulative distribution function (through ``erfc``, so the tails keep their precision)."""
    return 0.5 * math.erfc(-z / math.sqrt(2))


# --- Data -----------------------------------------------------------------------------


def carregar(path: Path = ARQUIVO) -> list[u2.Subgrupo]:
    """The 25 subgroups of the capability study, in collection order."""
    return u2.carregar_subgrupos(path)


def valores(subgrupos: list[u2.Subgrupo]) -> list[float]:
    """Every shaft of the subgroups, in collection order."""
    return [v for s in subgrupos for v in s.valores]


# --- Indices --------------------------------------------------------------------------


@dataclass(frozen=True)
class Indices:
    """Capability indices of a normal process with mean ``media`` and standard deviation ``sigma`` (mm)."""

    media: float
    sigma: float
    lie: float = LIE
    lse: float = LSE

    @property
    def cp(self) -> float:
        return (self.lse - self.lie) / (6 * self.sigma)

    @property
    def cpu(self) -> float:
        return (self.lse - self.media) / (3 * self.sigma)

    @property
    def cpl(self) -> float:
        return (self.media - self.lie) / (3 * self.sigma)

    @property
    def cpk(self) -> float:
        return min(self.cpu, self.cpl)

    @property
    def centro_espec(self) -> float:
        return (self.lse + self.lie) / 2

    @property
    def k(self) -> float:
        """NIST/SEMATECH 6.1.6: |m - mu| / ((USL - LSL)/2), the scaled distance to the centre; Cpk = Cp (1 - k)."""
        return abs(self.centro_espec - self.media) / ((self.lse - self.lie) / 2)

    @property
    def z_acima(self) -> float:
        """Standard deviations from the mean to the upper limit (3 Cpu)."""
        return (self.lse - self.media) / self.sigma

    @property
    def z_abaixo(self) -> float:
        """Standard deviations from the mean to the lower limit (3 Cpl)."""
        return (self.media - self.lie) / self.sigma

    @property
    def fracao_acima(self) -> float:
        return phi(-self.z_acima)

    @property
    def fracao_abaixo(self) -> float:
        return phi(-self.z_abaixo)

    @property
    def ppm_acima(self) -> float:
        return 1e6 * self.fracao_acima

    @property
    def ppm_abaixo(self) -> float:
        return 1e6 * self.fracao_abaixo

    @property
    def ppm_total(self) -> float:
        return self.ppm_acima + self.ppm_abaixo

    @property
    def fracao_usada(self) -> float:
        """Share of the tolerance taken by 6 sigma (1 / Cp); NIST/SEMATECH 6.1.6 "% of spec used"."""
        return 1 / self.cp


def indices(media: float, sigma: float, lie: float = LIE, lse: float = LSE) -> Indices:
    return Indices(media, sigma, lie, lse)


# --- The study ------------------------------------------------------------------------


@dataclass(frozen=True)
class Estudo:
    subgrupos: tuple[u2.Subgrupo, ...]
    lim: u2.LimitesXR  # X-bar/R limits from all subgroups (Phase I)
    s: float  # overall sample standard deviation of all the values (divisor n - 1)
    media_total: float  # mean of all the values (equals lim.centro when the subgroups have equal sizes)
    n: int  # number of values

    @property
    def dentro(self) -> Indices:
        """Cp, Cpk, Cpu, Cpl: sigma estimated within the subgroups, ``Rbar / d2``."""
        return indices(self.lim.centro, self.lim.sigma)

    @property
    def total(self) -> Indices:
        """Pp, Ppk, Ppu, Ppl: the overall ``s``, with the overall mean."""
        return indices(self.media_total, self.s)

    @property
    def medias(self) -> list[float]:
        return [s.media for s in self.subgrupos]

    @property
    def amplitudes(self) -> list[float]:
        return [s.amplitude for s in self.subgrupos]

    @property
    def fora_x(self) -> list[int]:
        """Subgroups whose mean is beyond the X-bar limits (rule 1)."""
        return u2.fora(self.medias, self.lim.lic, self.lim.lsc)

    @property
    def fora_r(self) -> list[int]:
        """Subgroups whose range is beyond the R chart limits."""
        return u2.fora(self.amplitudes, self.lim.lic_r, self.lim.lsc_r)

    @property
    def regras(self) -> dict[int, list[int]]:
        """Western Electric rules 1 to 4 on the subgroup means (``cep.u2.regras``)."""
        return u2.regras(self.medias, self.lim.centro, self.lim.sigma_media)

    @property
    def fora_espec(self) -> list[float]:
        """The shafts outside ``[LIE, LSE]``."""
        return [v for v in valores(list(self.subgrupos)) if not LIE <= v <= LSE]


def estudo(subgrupos: list[u2.Subgrupo]) -> Estudo:
    x = valores(subgrupos)
    return Estudo(tuple(subgrupos), u2.limites_xbar_r(subgrupos), statistics.stdev(x), statistics.fmean(x), len(x))


# --- Uncertainty ------------------------------------------------------------------------


def meia_largura_cpk(cpk: float, n: int, z: float = Z95) -> float:
    """Half-width of the NIST/SEMATECH 6.1.6 approximate interval for Cpk (valid for n >= 25)."""
    return z * math.sqrt(1 / (9 * n) + cpk**2 / (2 * (n - 1)))


def intervalo_cpk(cpk: float, n: int, z: float = Z95) -> tuple[float, float]:
    h = meia_largura_cpk(cpk, n, z)
    return cpk - h, cpk + h


def cpk_estimado(grupos, lie: float = LIE, lse: float = LSE, d2: float = u2.D2) -> float:
    """Cpk of a study: grand mean and ``Rbar / d2`` of ``grupos`` (lists of values, equal sizes).

    The same calculation as ``estudo(...).dentro.cpk``, on plain lists; the page's simulation
    repeats it in JavaScript (``cpkEstimado``) and a test compares the two.
    """
    xbb = statistics.fmean(statistics.fmean(g) for g in grupos)
    sigma = statistics.fmean(max(g) - min(g) for g in grupos) / d2
    return min(lse - xbb, xbb - lie) / (3 * sigma)


def simular_cpk(media: float, sigma: float, k: int = 25, n: int = u2.N_SUBGRUPO,
                repeticoes: int = SIM_REPETICOES, semente: int = SIM_SEMENTE) -> list[float]:
    """Cpk estimates (``Rbar / d2``) of ``repeticoes`` simulated studies of ``k`` subgroups of ``n`` shafts.

    The shafts are normal with the given mean and sigma. Fixed seed, so the sentences that quote
    the spread of the estimates (and the one that says the NIST interval is a little narrow for
    ``Rbar / d2``) can be checked.
    """
    rnd = random.Random(semente)
    saida = []
    for _ in range(repeticoes):
        grupos = [[rnd.gauss(media, sigma) for _ in range(n)] for _ in range(k)]
        saida.append(cpk_estimado(grupos))
    return saida


def percentil(valores_, p: float) -> float:
    """Percentile ``p`` (0 to 1) with linear interpolation between order statistics (as NumPy's default)."""
    v = sorted(valores_)
    h = (len(v) - 1) * p
    i = math.floor(h)
    return v[i] if i + 1 >= len(v) else v[i] + (h - i) * (v[i + 1] - v[i])


# --- Improvement options ------------------------------------------------------------------


def sigma_para_cpk(media: float, alvo: float, lie: float = LIE, lse: float = LSE) -> float:
    """Largest sigma that gives ``Cpk = alvo`` with the mean kept at ``media``."""
    return min(lse - media, media - lie) / (3 * alvo)


def rejeitos_centrado(cp: float) -> float:
    """Fraction out of specification of a centred normal process: ``2 (1 - Phi(3 Cp))``."""
    return 2 * phi(-3 * cp)


def momentos(x) -> tuple[float, float]:
    """Sample skewness and kurtosis (moment estimates; a normal distribution has 0 and 3)."""
    m, s = statistics.fmean(x), statistics.stdev(x)
    a = statistics.fmean([(v - m) ** 3 for v in x]) / s**3
    c = statistics.fmean([(v - m) ** 4 for v in x]) / s**4
    return a, c
