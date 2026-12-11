"""Tests for the simulated datasets.

Three kinds of checks:
- reproducibility: same seed, same bytes; committed CSVs match the generator;
- shape: columns, row counts, value types;
- story: each teaching signal is there, and only where intended.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from cep import datasets as D

# Shewhart constants for subgroups of n = 5 (standard SPC tables).
A2, D3, D4, d2_5 = 0.577, 0.0, 2.114, 2.326
# Individuals chart: d2 for moving ranges of 2.
d2_2 = 1.128

BY_NAME = {ds.arquivo: ds for ds in D.DATASETS}


def table(name: str):
    return BY_NAME[name].table()


def column(name: str, col: str) -> list:
    header, rows = table(name)
    i = header.index(col)
    return [row[i] for row in rows]


def subgroups(name: str) -> np.ndarray:
    """Return a (k, n) array of diameters ordered by subgroup and sample."""
    header, rows = table(name)
    k = max(r[header.index("subgrupo")] for r in rows)
    values = np.array([r[header.index("diametro_mm")] for r in rows])
    return values.reshape(k, -1)


def xbar_r_limits(x: np.ndarray):
    xbar, r = x.mean(axis=1), np.ptp(x, axis=1)
    xbb, rbar = xbar.mean(), r.mean()
    return xbar, r, (xbb - A2 * rbar, xbb + A2 * rbar), (D3 * rbar, D4 * rbar)


# --- reproducibility ------------------------------------------------------------


@pytest.mark.parametrize("ds", D.DATASETS, ids=lambda d: d.arquivo)
def test_same_seed_same_output(ds):
    assert D.to_csv(ds.table()) == D.to_csv(ds.table())


@pytest.mark.parametrize("ds", D.DATASETS, ids=lambda d: d.arquivo)
def test_committed_csv_matches_generator(ds):
    path = D.DATA_DIR / ds.arquivo
    assert path.exists(), f"missing {path}; run: uv run gerar-dados"
    committed = path.read_bytes().decode("utf-8")
    assert committed == D.to_csv(ds.table()), f"{ds.arquivo} is stale; run: uv run gerar-dados"


def test_seeds_are_unique():
    seeds = [ds.seed for ds in D.DATASETS]
    assert len(seeds) == len(set(seeds))


def test_write_all_and_read_back(tmp_path: Path):
    paths = D.write_all(tmp_path)
    assert sorted(p.name for p in paths) == sorted(BY_NAME)
    rows = D.read_csv(tmp_path / "u1_diametros.csv")
    assert rows[0].keys() == {"peca", "turno", "diametro_mm"}
    assert len(rows) == 2 * D.U1_PER_SHIFT


def test_main_writes_to_given_folder(tmp_path: Path, capsys):
    D.main(["--saida", str(tmp_path)])
    assert len(list(tmp_path.glob("*.csv"))) == len(D.DATASETS)
    assert "u4_capacidade.csv" in capsys.readouterr().out


# --- shape ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "name, header, n_rows",
    [
        ("u1_diametros.csv", ["peca", "turno", "diametro_mm"], 120),
        ("u2_subgrupos.csv", ["subgrupo", "data_hora", "amostra", "diametro_mm"], 125),
        ("u2_individuais.csv", ["lote", "data", "diametro_mm"], 30),
        ("u3_defeituosos.csv", ["dia", "data", "inspecionados", "defeituosos"], 25),
        ("u3_defeitos.csv", ["amostra", "data", "defeitos"], 30),
        ("u4_capacidade.csv", ["subgrupo", "data_hora", "amostra", "diametro_mm"], 125),
    ],
)
def test_shape(name, header, n_rows):
    got_header, rows = table(name)
    assert got_header == header
    assert len(rows) == n_rows
    assert all(len(r) == len(header) for r in rows)


WITH_DIAMETER = [ds for ds in D.DATASETS if "diametro_mm" in ds.table()[0]]


@pytest.mark.parametrize("ds", WITH_DIAMETER, ids=lambda d: d.arquivo)
def test_diameters_are_plausible_and_at_micrometer_resolution(ds):
    header, rows = ds.table()
    for value in (r[header.index("diametro_mm")] for r in rows):
        assert 24.85 < value < 25.15
        assert value == round(value, D.DECIMALS)


def test_dates_are_weekdays():
    from datetime import date

    for name, col in [("u2_individuais.csv", "data"), ("u3_defeituosos.csv", "data"),
                      ("u3_defeitos.csv", "data")]:
        assert all(date.fromisoformat(d).weekday() < 5 for d in column(name, col))


@pytest.mark.parametrize("name", ["u2_subgrupos.csv", "u4_capacidade.csv"])
def test_subgroups_are_taken_hourly_during_the_two_shifts(name):
    from datetime import datetime

    stamps = sorted(set(column(name, "data_hora")))
    assert len(stamps) == len(set(column(name, "subgrupo")))
    for s in stamps:
        t = datetime.strptime(s, "%Y-%m-%d %H:%M")
        assert t.weekday() < 5 and D.FIRST_HOUR <= t.hour <= D.LAST_HOUR


def test_to_csv_format():
    text = D.to_csv((["a", "b"], [[1, 25.0], [2, 24.9876]]))
    assert text == "a,b\n1,25.000\n2,24.988\n"


# --- story: unit 1 ---------------------------------------------------------------


def test_u1_shift_b_runs_higher_and_wider():
    header, rows = table("u1_diametros.csv")
    by_shift = {s: np.array([r[2] for r in rows if r[1] == s]) for s in "AB"}
    a, b = by_shift["A"], by_shift["B"]
    assert len(a) == len(b) == D.U1_PER_SHIFT
    assert b.mean() - a.mean() > 0.005
    assert b.std(ddof=1) > a.std(ddof=1)


def test_u1_only_shift_b_has_oversized_parts():
    # The story: some bushings do not fit, so the bad shafts are too large.
    header, rows = table("u1_diametros.csv")
    out = [r for r in rows if not D.LSL_MM <= r[2] <= D.USL_MM]
    assert 1 <= len(out) <= 3
    assert {r[1] for r in out} == {"B"}
    assert all(r[2] > D.USL_MM for r in out)


# --- story: unit 2 ---------------------------------------------------------------


def test_u2_xbar_r_phase1_in_control_then_mean_shift_signals():
    x = subgroups("u2_subgrupos.csv")
    base = x[: D.U2_SHIFT_FROM - 1]
    _, _, (lcl, ucl), (r_lcl, r_ucl) = xbar_r_limits(base)
    xbar, r = x.mean(axis=1), np.ptp(x, axis=1)
    before, after = xbar[: D.U2_SHIFT_FROM - 1], xbar[D.U2_SHIFT_FROM - 1 :]
    assert np.all((before > lcl) & (before < ucl))
    assert np.sum(after > ucl) >= 2
    assert np.all(after > lcl)
    assert np.all((r >= r_lcl) & (r < r_ucl)), "range chart should stay in control"


def test_u2_individuals_only_the_special_lot_is_out():
    x = np.array(column("u2_individuais.csv", "diametro_mm"))
    mr_bar = np.abs(np.diff(x)).mean()
    sigma = mr_bar / d2_2
    lcl, ucl = x.mean() - 3 * sigma, x.mean() + 3 * sigma
    out = [i + 1 for i, v in enumerate(x) if not lcl < v < ucl]
    assert out == [D.U2_SPECIAL_LOT]


# --- story: unit 3 ---------------------------------------------------------------


def test_u3_p_chart_only_the_special_day_is_out():
    n = np.array(column("u3_defeituosos.csv", "inspecionados"))
    d = np.array(column("u3_defeituosos.csv", "defeituosos"))
    lo, hi = D.U3_INSPECTED
    assert np.all((n >= lo) & (n <= hi))
    assert np.all(d <= n)
    p_bar = d.sum() / n.sum()
    sigma = np.sqrt(p_bar * (1 - p_bar) / n)
    p = d / n
    out = [i + 1 for i in range(len(p)) if not (p_bar - 3 * sigma[i] < p[i] < p_bar + 3 * sigma[i])]
    assert out == [D.U3_SPECIAL_DAY]


def test_u3_c_chart_only_the_special_sample_is_out():
    c = np.array(column("u3_defeitos.csv", "defeitos"))
    c_bar = c.mean()
    ucl = c_bar + 3 * math.sqrt(c_bar)
    assert c_bar - 3 * math.sqrt(c_bar) < 0  # LCL is zero: nothing can fall below
    out = [i + 1 for i, v in enumerate(c) if v > ucl]
    assert out == [D.U3_SPECIAL_SAMPLE]


# --- story: unit 4 ---------------------------------------------------------------


def test_u4_stable_and_within_spec():
    x = subgroups("u4_capacidade.csv")
    xbar, r, (lcl, ucl), (r_lcl, r_ucl) = xbar_r_limits(x)
    assert np.all((xbar > lcl) & (xbar < ucl))
    assert np.all((r >= r_lcl) & (r < r_ucl))
    assert np.all((x >= D.LSL_MM) & (x <= D.USL_MM))


def test_u4_capable_on_paper_but_off_centre():
    x = subgroups("u4_capacidade.csv")
    sigma = np.ptp(x, axis=1).mean() / d2_5
    mean = x.mean()
    cp = (D.USL_MM - D.LSL_MM) / (6 * sigma)
    cpk = min(D.USL_MM - mean, mean - D.LSL_MM) / (3 * sigma)
    assert mean > D.NOMINAL_MM
    assert cp >= 1.33
    assert 1.0 <= cpk < 1.33
