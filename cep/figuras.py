"""Figures for the course text, drawn at build time with matplotlib.

Each function returns a matplotlib Figure built from the course data (or, where
the caption says so, from a seeded illustration). Labels are in pt-BR and use a
decimal comma. Colours: shift A and shift B take the first two slots of a
colour-blind-checked categorical palette; limits and text use neutral inks.
"""

from __future__ import annotations

import math

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MultipleLocator

from cep import datasets as D
from cep import u1
from cep.fmt import br, pct

COR = {"A": "#257de0", "B": "#f47230"}
TINTA = "#191919"
TINTA_2 = "#666666"
GRADE = "#e6e6e6"
DESTAQUE = "#dc3c3d"  # status "critical": always paired with a text label

plt.rcParams.update({
    "font.size": 10,
    "axes.edgecolor": TINTA_2,
    "axes.labelcolor": TINTA,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRADE,
    "grid.linewidth": 0.8,
    "xtick.color": TINTA_2,
    "ytick.color": TINTA_2,
    "legend.frameon": False,
})


def _virgula(decimais: int) -> FuncFormatter:
    return FuncFormatter(lambda v, _pos: br(v, decimais))


def _limites_especificacao(ax, orient: str = "h", rotulos: bool = True, lado: str = "direita") -> None:
    """Draw LIE and LSE as dashed lines in text ink, labelled."""
    for valor, nome in ((D.LSL_MM, "LIE"), (D.USL_MM, "LSE")):
        if orient == "h":
            ax.axhline(valor, color=TINTA, lw=1.4, ls=(0, (5, 3)), zorder=1)
            if rotulos:
                esquerda = lado == "esquerda"
                ax.annotate(f"{nome} = {br(valor, 3)} mm", xy=(0 if esquerda else 1, valor),
                            xycoords=("axes fraction", "data"),
                            xytext=(4 if esquerda else -4, 4 if nome == "LSE" else -12),
                            textcoords="offset points", ha="left" if esquerda else "right",
                            fontsize=9, color=TINTA)
        else:
            ax.axvline(valor, color=TINTA, lw=1.4, ls=(0, (5, 3)), zorder=1)
            if rotulos:
                ax.annotate(nome, xy=(valor, 1), xycoords=("data", "axes fraction"),
                            xytext=(0, 2), textcoords="offset points",
                            ha="center", va="bottom", fontsize=9, color=TINTA)


# --- 1. No two shafts are alike -------------------------------------------------


def dez_eixos():
    rows = u1.carregar()[:10]
    pecas = [r["peca"] for r in rows]
    x = [r["diametro_mm"] for r in rows]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.axhline(D.NOMINAL_MM, color=TINTA_2, lw=1, ls=":", zorder=1)
    ax.annotate(f"nominal = {br(D.NOMINAL_MM, 3)} mm", xy=(0, D.NOMINAL_MM),
                xycoords=("axes fraction", "data"), xytext=(4, 4), textcoords="offset points",
                ha="left", fontsize=9, color=TINTA_2)
    ax.vlines(pecas, D.NOMINAL_MM, x, color=COR["A"], lw=2, alpha=0.5, zorder=2)
    ax.scatter(pecas, x, s=46, color=COR["A"], edgecolor="white", linewidth=1.5, zorder=3)
    for p, v in zip(pecas, x):
        ax.annotate(br(v, 3), (p, v), xytext=(0, 8 if v >= D.NOMINAL_MM else -14),
                    textcoords="offset points", ha="center", fontsize=8, color=TINTA)
    ax.set_xticks(pecas)
    ax.set_xlabel("Eixo (ordem de produção, turno A)")
    ax.set_ylabel("Diâmetro (mm)")
    ax.yaxis.set_major_formatter(_virgula(3))
    lo, hi = min(x), max(x)
    margem = 0.004
    ax.set_ylim(min(lo, D.NOMINAL_MM) - margem, max(hi, D.NOMINAL_MM) + margem)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return fig


# --- 2. Cause-and-effect (Ishikawa) diagram, 6M --------------------------------

ISHIKAWA_6M = {
    "Máquina": ["folga no eixo-árvore", "aquecimento do torno"],
    "Método": ["programa CNC", "ajuste de setup"],
    "Material": ["dureza da barra", "diâmetro da barra bruta"],
    "Mão de obra": ["troca da pastilha", "correção do offset"],
    "Medição": ["micrômetro e calibração", "peça medida ainda quente"],
    "Meio ambiente": ["temperatura do galpão", "vibração do piso"],
}


def ishikawa():
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.set_xlim(0, 13.8)
    ax.set_ylim(-3.1, 3.1)
    ax.axis("off")
    # spine and head
    ax.annotate("", xy=(11.6, 0), xytext=(0.3, 0),
                arrowprops=dict(arrowstyle="-|>", lw=2.2, color=TINTA, mutation_scale=18))
    ax.text(11.7, 0, "Variação do\ndiâmetro\ndo eixo", va="center", ha="left", fontsize=10.5,
            fontweight="bold", color=TINTA,
            bbox=dict(boxstyle="round,pad=0.4", fc="#eef4fc", ec=COR["A"], lw=1.4))
    nomes = list(ISHIKAWA_6M)
    xs = [3.4, 7.0, 10.6]
    for i, nome in enumerate(nomes):
        col, topo = i % 3, i < 3
        x_esp = xs[col]
        y0 = 2.55 if topo else -2.55
        x0 = x_esp - 1.3
        ax.plot([x0, x_esp], [y0, 0], color=TINTA_2, lw=1.6)
        ax.text(x0, y0 + (0.22 if topo else -0.22), nome, ha="center",
                va="bottom" if topo else "top", fontsize=10, fontweight="bold", color=TINTA)
        for j, causa in enumerate(ISHIKAWA_6M[nome]):
            frac = 0.35 + 0.35 * j
            yy = y0 * (1 - frac)
            xx = x0 + (x_esp - x0) * frac
            ax.plot([xx - 0.55, xx], [yy, yy], color=TINTA_2, lw=1)
            ax.text(xx - 0.6, yy, causa, ha="right", va="center", fontsize=8.5, color=TINTA)
    fig.tight_layout()
    return fig


# --- 3. Common vs special causes (seeded illustration) -------------------------

ILUSTRACAO_SEMENTE = 20261211
ILUSTRACAO_N = 40
ILUSTRACAO_DEGRAU_EM = 26  # from this shaft on, the mean moves up
ILUSTRACAO_DEGRAU_MM = 0.020


def ilustracao_causas() -> tuple[np.ndarray, np.ndarray]:
    """Two series from the same stable process; the second gets a step change."""
    rng = np.random.default_rng(ILUSTRACAO_SEMENTE)
    base = rng.normal(25.000, 0.006, ILUSTRACAO_N)
    estavel = np.round(base, 3)
    especial = base.copy()
    especial[ILUSTRACAO_DEGRAU_EM - 1:] += ILUSTRACAO_DEGRAU_MM
    return estavel, np.round(especial, 3)


def causas_comuns_especiais():
    estavel, especial = ilustracao_causas()
    k = np.arange(1, ILUSTRACAO_N + 1)
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.3), sharey=True)
    for ax, serie, titulo in ((axes[0], estavel, "Só causas comuns"),
                              (axes[1], especial, "Causas comuns + uma causa especial")):
        ax.plot(k, serie, color=TINTA_2, lw=1, zorder=2)
        ax.scatter(k, serie, s=22, color=COR["A"], edgecolor="white", linewidth=1, zorder=3)
        ax.set_title(titulo)
        ax.set_xlabel("Eixo (ordem de produção)")
        ax.yaxis.set_major_formatter(_virgula(2))
    axes[0].set_ylabel("Diâmetro (mm)")
    ax = axes[1]
    ax.axvspan(ILUSTRACAO_DEGRAU_EM - 0.5, ILUSTRACAO_N + 0.5, color="#fde3d6", zorder=0)
    ax.annotate("troca de pastilha\nmal ajustada", xy=(ILUSTRACAO_DEGRAU_EM, especial[ILUSTRACAO_DEGRAU_EM - 1]),
                xytext=(6, especial.max() + 0.002), fontsize=8.5, color=TINTA,
                arrowprops=dict(arrowstyle="->", color=TINTA, lw=1))
    lo, hi = min(estavel.min(), especial.min()), max(estavel.max(), especial.max())
    for a in axes:
        a.set_ylim(lo - 0.006, hi + 0.008)
    fig.text(0.99, 0.01, "Ilustração com dados simulados", ha="right", fontsize=8, color=TINTA_2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    return fig


# --- 4. Histograms by shift ----------------------------------------------------


def histogramas():
    dados = u1.por_turno(u1.carregar())
    bordas = np.arange(24.940, 25.0701, 0.005)
    fig, axes = plt.subplots(2, 1, figsize=(7.6, 4.8), sharex=True, sharey=True)
    for ax, t in zip(axes, u1.TURNOS):
        x = dados[t]
        r = u1.resumir(x)
        ax.hist(x, bins=bordas, color=COR[t], edgecolor="white", linewidth=1.5, zorder=2)
        ax.axvline(r.media, color=TINTA, lw=1.6, zorder=3)
        ax.annotate(f"média = {br(r.media, 3)} mm", xy=(r.media, 1), xycoords=("data", "axes fraction"),
                    xytext=(5, -12), textcoords="offset points", fontsize=8.5, color=TINTA)
        _limites_especificacao(ax, orient="v")
        ax.set_title(f"Turno {t} ({r.n} eixos)", pad=14)
        ax.set_ylabel("Nº de eixos")
        ax.yaxis.set_major_locator(MultipleLocator(5))
        ax.set_ylim(0, 17)
        ax.grid(axis="x", visible=False)
    axes[1].set_xlabel("Diâmetro (mm)")
    axes[1].xaxis.set_major_locator(MultipleLocator(0.01))
    axes[1].xaxis.set_major_formatter(_virgula(2))
    axes[1].set_xlim(bordas[0] - 0.003, bordas[-1] + 0.003)
    fig.tight_layout()
    return fig


# --- 5. Run chart by shift -------------------------------------------------------


def sequencia():
    rows = u1.carregar()
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    for t in u1.TURNOS:
        pts = [r for r in rows if r["turno"] == t]
        p = [r["peca"] for r in pts]
        x = [r["diametro_mm"] for r in pts]
        ax.plot(p, x, color=COR[t], lw=1, alpha=0.6, zorder=2)
        ax.scatter(p, x, s=18, color=COR[t], edgecolor="white", linewidth=0.8, zorder=3,
                   label=f"Turno {t}")
        med = float(np.median(x))
        ax.hlines(med, p[0], p[-1], color=COR[t], lw=2.5, zorder=2,
                  label=f"Mediana do turno {t} ({br(med, 3)} mm)")
    _limites_especificacao(ax, orient="h", lado="esquerda")
    for r in u1.fora_da_especificacao(rows):
        ax.scatter([r["peca"]], [r["diametro_mm"]], s=110, facecolor="none", edgecolor=DESTAQUE,
                   linewidth=2, zorder=4)
        ax.annotate(f"eixo {r['peca']}: {br(r['diametro_mm'], 3)} mm\n(fora da especificação)",
                    xy=(r["peca"], r["diametro_mm"]), xytext=(-14, 0), textcoords="offset points",
                    ha="right", va="center", fontsize=8.5, color=TINTA)
    meio = u1.carregar()[D.U1_PER_SHIFT - 1]["peca"] + 0.5
    ax.axvline(meio, color=TINTA_2, lw=0.8)
    ax.set_xlabel("Eixo (ordem de produção)")
    ax.set_ylabel("Diâmetro (mm)")
    ax.yaxis.set_major_formatter(_virgula(2))
    ax.set_ylim(D.LSL_MM - 0.012, D.USL_MM + 0.024)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=4, fontsize=8.5, handlelength=1.6)
    fig.tight_layout()
    return fig


# --- 6. Normal curve and the 1, 2, 3 sigma intervals ----------------------------


def curva_normal():
    zz = np.linspace(-4, 4, 801)
    dens = np.exp(-zz ** 2 / 2) / math.sqrt(2 * math.pi)
    fig, ax = plt.subplots(figsize=(7.6, 3.6))
    tons = {3: "#d3e5fa", 2: "#a6caf4", 1: "#6aa6ec"}
    for k in (3, 2, 1):
        m = np.abs(zz) <= k
        ax.fill_between(zz[m], dens[m], color=tons[k], lw=0, zorder=1)
    ax.plot(zz, dens, color=TINTA, lw=1.6, zorder=2)
    alturas = {1: 0.43, 2: 0.47, 3: 0.51}
    for k in (1, 2, 3):
        y = alturas[k]
        ax.annotate("", xy=(-k, y), xytext=(k, y),
                    arrowprops=dict(arrowstyle="<->", color=TINTA, lw=1))
        ax.text(0, y + 0.004, f"μ ± {k}σ: {u1_pct(u1.dentro_de_k_sigmas(k))}", ha="center",
                va="bottom", fontsize=9, color=TINTA, bbox=dict(fc="white", ec="none", pad=0.5))
    ax.set_xticks(range(-3, 4))
    ax.set_xticklabels(["μ − 3σ", "μ − 2σ", "μ − σ", "μ", "μ + σ", "μ + 2σ", "μ + 3σ"])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    ax.set_ylim(0, 0.56)
    ax.set_xlim(-4, 4)
    fig.tight_layout()
    return fig


def u1_pct(fracao: float) -> str:
    return f"{br(100 * fracao, 2)}%"


# --- 7. Specification vs natural variation of each shift -------------------------


def especificacao_vs_processo():
    dados = u1.por_turno(u1.carregar())
    xx = np.linspace(24.92, 25.09, 700)
    fig, ax = plt.subplots(figsize=(8.2, 4.0))
    ax.axvspan(D.LSL_MM, D.USL_MM, color="#f2f2f2", zorder=0)
    ax.text(D.NOMINAL_MM, 0.985, "faixa da especificação", transform=ax.get_xaxis_transform(),
            ha="center", va="top", fontsize=8.5, color=TINTA_2)
    _limites_especificacao(ax, orient="v")
    topo = 0
    for t in u1.TURNOS:
        r = u1.resumir(dados[t])
        dens = np.exp(-0.5 * ((xx - r.media) / r.desvio) ** 2) / (r.desvio * math.sqrt(2 * math.pi))
        topo = max(topo, dens.max())
        ax.plot(xx, dens, color=COR[t], lw=2, label=f"Turno {t}", zorder=3)
        if t == "B":
            m = xx >= D.USL_MM
            ax.fill_between(xx[m], dens[m], color=COR[t], alpha=0.45, lw=0, zorder=2)
            acima = u1.fracao_acima(D.USL_MM, r.media, r.desvio)
            alvo = D.USL_MM + 0.003
            y_alvo = float(np.interp(alvo, xx, dens)) * 0.5
            ax.annotate(f"≈ {pct(acima, 1)} acima do LSE", xy=(alvo, y_alvo),
                        xytext=(D.USL_MM + 0.008, 0.45 * dens.max()), fontsize=8.5, color=TINTA,
                        arrowprops=dict(arrowstyle="->", color=TINTA, lw=1), zorder=5)
    # natural variation bars (mean +/- 3s)
    for i, t in enumerate(u1.TURNOS):
        r = u1.resumir(dados[t])
        y = -0.10 * topo - i * 0.10 * topo
        ax.plot([r.inferior_3s, r.superior_3s], [y, y], color=COR[t], lw=5, solid_capstyle="butt", zorder=3)
        ax.plot([r.media], [y], marker="|", ms=14, mew=2, color=TINTA, zorder=4)
        ax.text(xx[0] + 0.002, y, f"{t}: média ± 3s", va="center", ha="left", fontsize=8.5, color=TINTA)
    ax.axhline(0, color=TINTA_2, lw=0.8)
    ax.set_ylim(-0.27 * topo, topo * 1.12)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    ax.set_xlabel("Diâmetro (mm)")
    ax.xaxis.set_major_locator(MultipleLocator(0.02))
    ax.xaxis.set_major_formatter(_virgula(2))
    ax.set_xlim(xx[0], xx[-1])
    ax.legend(loc="upper left")
    fig.tight_layout()
    return fig
