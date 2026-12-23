"""Simulated datasets for the course, all from one fictional machining line.

The line turns steel shafts; the critical characteristic is the diameter of
the section where a bushing is fitted, specified as 25.000 +/- 0.050 mm.

Run ``uv run gerar-dados`` to (re)write the CSV files in ``dados/``.

Every dataset has its own fixed seed, so changing one never changes another.
The seeds were chosen so that each teaching signal is clean (for example,
only the intended point falls outside the control limits); ``tests/`` checks
those properties, and that the committed CSV files match this generator.

Files use a comma as separator and a dot as decimal mark (the format most
software reads by default); the course text shows numbers the Brazilian way.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

# Specification of the shaft diameter (mm), set by the fictional customer.
NOMINAL_MM = 25.000
LSL_MM = 24.950  # LIE: limite inferior de especificação
USL_MM = 25.050  # LSE: limite superior de especificação
DECIMALS = 3  # digital micrometer resolution: 0.001 mm

DATA_DIR = Path(__file__).resolve().parent.parent / "dados"

Row = list[str | int | float]
Table = tuple[list[str], list[Row]]


def _mm(value: float) -> float:
    return round(float(value), DECIMALS)


def _weekdays(start: date, count: int) -> list[str]:
    days: list[str] = []
    current = start
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current.isoformat())
        current += timedelta(days=1)
    return days


# The line runs two shifts on weekdays: A from 06:00 to 14:00, B from 14:00 to 22:00.
FIRST_HOUR, LAST_HOUR = 6, 21


def _production_hours(start: date, count: int) -> list[str]:
    """Hourly sampling times (06:00 to 21:00) on weekdays, from ``start`` on."""
    stamps: list[str] = []
    for day in _weekdays(start, count):
        for hour in range(FIRST_HOUR, LAST_HOUR + 1):
            stamps.append(f"{day} {hour:02d}:00")
            if len(stamps) == count:
                return stamps
    return stamps


# --- Unit 1: variation --------------------------------------------------------
# 60 consecutive shafts from each shift; shift B runs a little high and wider.
U1_PER_SHIFT = 60
U1_SHIFTS = {"A": (25.002, 0.010), "B": (25.012, 0.015)}


def u1_diametros(rng: np.random.Generator) -> Table:
    rows: list[Row] = []
    part = 0
    for shift, (mean, sd) in U1_SHIFTS.items():
        for value in rng.normal(mean, sd, U1_PER_SHIFT):
            part += 1
            rows.append([part, shift, _mm(value)])
    return ["peca", "turno", "diametro_mm"], rows


# --- Unit 2: control charts for variables -------------------------------------
# X-bar/R: 25 hourly subgroups of 5; the mean moves up from subgroup 19 on.
U2_SUBGROUPS = 25
U2_SUBGROUP_SIZE = 5
U2_MEAN, U2_SD = 25.000, 0.010
U2_SHIFT_FROM, U2_SHIFT_MM = 19, 0.015

# I-MR: one shaft per small lot, 30 lots; lot 17 is a special cause.
U2_LOTS = 30
U2_IND_MEAN, U2_IND_SD = 25.003, 0.010
U2_SPECIAL_LOT, U2_SPECIAL_MM = 17, 0.050


def u2_subgrupos(rng: np.random.Generator) -> Table:
    rows: list[Row] = []
    stamps = _production_hours(date(2027, 3, 1), U2_SUBGROUPS)
    for k, stamp in enumerate(stamps, start=1):
        mean = U2_MEAN + (U2_SHIFT_MM if k >= U2_SHIFT_FROM else 0.0)
        for j, value in enumerate(rng.normal(mean, U2_SD, U2_SUBGROUP_SIZE), start=1):
            rows.append([k, stamp, j, _mm(value)])
    return ["subgrupo", "data_hora", "amostra", "diametro_mm"], rows


def u2_individuais(rng: np.random.Generator) -> Table:
    values = rng.normal(U2_IND_MEAN, U2_IND_SD, U2_LOTS)
    values[U2_SPECIAL_LOT - 1] += U2_SPECIAL_MM
    days = _weekdays(date(2027, 3, 8), U2_LOTS)
    rows: list[Row] = [[i, d, _mm(v)] for i, (d, v) in enumerate(zip(days, values), start=1)]
    return ["lote", "data", "diametro_mm"], rows


# --- Unit 3: control charts for attributes ------------------------------------
# p chart: daily visual inspection; day 14 used a batch of oxidised bar stock.
U3_DAYS = 25
U3_INSPECTED = (180, 260)  # inclusive range of shafts inspected per day
U3_P, U3_SPECIAL_DAY, U3_SPECIAL_P = 0.04, 14, 0.12

# c chart: surface defects counted on samples of 10 shafts; sample 23 is special.
U3_SAMPLES = 30
U3_SHAFTS_PER_SAMPLE = 10
U3_LAMBDA, U3_SPECIAL_SAMPLE, U3_SPECIAL_LAMBDA = 4.0, 23, 13.0


def u3_defeituosos(rng: np.random.Generator) -> Table:
    inspected = rng.integers(U3_INSPECTED[0], U3_INSPECTED[1] + 1, U3_DAYS)
    p = np.full(U3_DAYS, U3_P)
    p[U3_SPECIAL_DAY - 1] = U3_SPECIAL_P
    defective = rng.binomial(inspected, p)
    days = _weekdays(date(2027, 4, 5), U3_DAYS)
    rows: list[Row] = [
        [i, d, int(n), int(x)]
        for i, (d, n, x) in enumerate(zip(days, inspected, defective), start=1)
    ]
    return ["dia", "data", "inspecionados", "defeituosos"], rows


def u3_defeitos(rng: np.random.Generator) -> Table:
    lam = np.full(U3_SAMPLES, U3_LAMBDA)
    lam[U3_SPECIAL_SAMPLE - 1] = U3_SPECIAL_LAMBDA
    counts = rng.poisson(lam)
    days = _weekdays(date(2027, 5, 10), U3_SAMPLES)
    rows: list[Row] = [[i, d, int(c)] for i, (d, c) in enumerate(zip(days, counts), start=1)]
    return ["amostra", "data", "defeitos"], rows


# --- Unit 4: process capability -----------------------------------------------
# After the improvements: stable process, a little above the nominal.
U4_SUBGROUPS = 25
U4_SUBGROUP_SIZE = 5
U4_MEAN, U4_SD = 25.008, 0.011


def u4_capacidade(rng: np.random.Generator) -> Table:
    rows: list[Row] = []
    stamps = _production_hours(date(2027, 6, 7), U4_SUBGROUPS)
    for k, stamp in enumerate(stamps, start=1):
        for j, value in enumerate(rng.normal(U4_MEAN, U4_SD, U4_SUBGROUP_SIZE), start=1):
            rows.append([k, stamp, j, _mm(value)])
    return ["subgrupo", "data_hora", "amostra", "diametro_mm"], rows


@dataclass(frozen=True)
class Dataset:
    """One CSV file of the course. ``descricao`` is shown to readers (pt-BR)."""

    arquivo: str
    unidade: int
    descricao: str
    seed: int
    build: Callable[[np.random.Generator], Table]

    def table(self) -> Table:
        return self.build(np.random.default_rng(self.seed))


DATASETS: tuple[Dataset, ...] = (
    Dataset(
        "u1_diametros.csv", 1,
        "Diâmetro de 60 eixos consecutivos de cada turno (A e B)",
        20270104, u1_diametros,
    ),
    Dataset(
        "u2_subgrupos.csv", 2,
        "25 subgrupos de 5 eixos, um subgrupo por hora",
        20270201, u2_subgrupos,
    ),
    Dataset(
        "u2_individuais.csv", 2,
        "Um eixo medido por lote, em 30 lotes pequenos",
        20270203, u2_individuais,
    ),
    Dataset(
        "u3_defeituosos.csv", 3,
        "Eixos inspecionados e eixos reprovados na inspeção final, por dia, em 25 dias",
        20270301, u3_defeituosos,
    ),
    Dataset(
        "u3_defeitos.csv", 3,
        "Número de defeitos de superfície em amostras de 10 eixos, em 30 amostras",
        20270302, u3_defeitos,
    ),
    Dataset(
        "u4_capacidade.csv", 4,
        "25 subgrupos de 5 eixos depois das melhorias no processo",
        20270402, u4_capacidade,
    ),
)


def _cell(value: str | int | float) -> str:
    if isinstance(value, float):
        return f"{value:.{DECIMALS}f}"
    return str(value)


def to_csv(table: Table) -> str:
    """Render a table as CSV text with stable formatting and ``\\n`` line ends."""
    header, rows = table
    lines = [",".join(header)]
    lines += [",".join(_cell(v) for v in row) for row in rows]
    return "\n".join(lines) + "\n"


def write_all(out_dir: Path = DATA_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for ds in DATASETS:
        path = out_dir / ds.arquivo
        path.write_text(to_csv(ds.table()), encoding="utf-8", newline="")
        written.append(path)
    return written


def read_csv(path: Path) -> list[dict[str, str]]:
    """Read one of the course CSV files as a list of dicts (values as text)."""
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Gera os dados simulados do curso em dados/.")
    parser.add_argument("--saida", type=Path, default=DATA_DIR, help="pasta de saída")
    args = parser.parse_args(argv)
    for path in write_all(args.saida):
        print(path)


if __name__ == "__main__":
    main()
