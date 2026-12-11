"""Numbers behind Unit 1 ("Variação e por que ela importa").

Everything the unit text quotes is computed here from ``dados/u1_diametros.csv``,
so the text, the figures and the tests share one source. Only numpy and the
standard library are used, so the tests run without the site dependencies.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cep import datasets as D

ARQUIVO = D.DATA_DIR / "u1_diametros.csv"
TURNOS = ("A", "B")


def carregar(path: Path = ARQUIVO) -> list[dict]:
    """Rows of the Unit 1 file with typed values, in production order."""
    return [
        {"peca": int(r["peca"]), "turno": r["turno"], "diametro_mm": float(r["diametro_mm"])}
        for r in D.read_csv(path)
    ]


def por_turno(rows: list[dict]) -> dict[str, np.ndarray]:
    """Diameters of each shift, in production order."""
    return {t: np.array([r["diametro_mm"] for r in rows if r["turno"] == t]) for t in TURNOS}


@dataclass(frozen=True)
class Resumo:
    """Location and dispersion of one set of measurements (mm)."""

    n: int
    media: float
    mediana: float
    minimo: float
    maximo: float
    amplitude: float
    desvio: float  # sample standard deviation, divisor n - 1

    @property
    def inferior_3s(self) -> float:
        return self.media - 3 * self.desvio

    @property
    def superior_3s(self) -> float:
        return self.media + 3 * self.desvio

    @property
    def largura_6s(self) -> float:
        return 6 * self.desvio


def resumir(x) -> Resumo:
    values = [float(v) for v in x]
    return Resumo(
        n=len(values),
        media=statistics.fmean(values),
        mediana=statistics.median(values),
        minimo=min(values),
        maximo=max(values),
        amplitude=max(values) - min(values),
        desvio=statistics.stdev(values),
    )


@dataclass(frozen=True)
class PassoDesvio:
    """Hand calculation of the sample standard deviation, step by step."""

    valores: tuple[float, ...]
    media: float
    desvios: tuple[float, ...]  # x_i - mean
    quadrados: tuple[float, ...]  # (x_i - mean)^2
    soma_quadrados: float
    variancia: float  # sum / (n - 1)
    desvio: float


def passo_a_passo(x) -> PassoDesvio:
    values = tuple(float(v) for v in x)
    mean = statistics.fmean(values)
    dev = tuple(v - mean for v in values)
    sq = tuple(d * d for d in dev)
    ss = math.fsum(sq)
    var = ss / (len(values) - 1)
    return PassoDesvio(values, mean, dev, sq, ss, var, math.sqrt(var))


def fora_da_especificacao(rows: list[dict]) -> list[dict]:
    return [r for r in rows if not D.LSL_MM <= r["diametro_mm"] <= D.USL_MM]


# --- Normal distribution ---------------------------------------------------------


def phi(z: float) -> float:
    """Standard normal cumulative distribution function."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def dentro_de_k_sigmas(k: float) -> float:
    """Fraction of a normal population within mean +/- k standard deviations."""
    return math.erf(k / math.sqrt(2.0))


def fracao_acima(limite: float, media: float, desvio: float) -> float:
    return 1.0 - phi((limite - media) / desvio)


def fracao_abaixo(limite: float, media: float, desvio: float) -> float:
    return phi((limite - media) / desvio)


def z(limite: float, media: float, desvio: float) -> float:
    return (limite - media) / desvio
