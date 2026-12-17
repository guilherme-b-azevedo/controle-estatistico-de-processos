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
from cep import u1, u2, u3, u4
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


# --- Unit 2: control charts for variables ---------------------------------------------
# Control limits are solid lines in text ink and specification limits are dashed
# (see _limites_especificacao), so the two kinds of limit never look alike.

CINZA_EIXOS = "#9a9a9a"  # single shafts (as opposed to subgroup means)
FASE2 = "#f2f2f2"  # shading for the monitoring (Phase II) region


def _u2_fase1():
    sub = u2.carregar_subgrupos()
    base = D.U2_SHIFT_FROM - 1
    return sub, base, u2.limites_xbar_r(sub[:base])


def _linhas_controle(ax, x_fim, linhas, decimais=4):
    """Draw control lines up to ``x_fim`` and label them in the margin to the right.

    ``linhas`` is a list of (name, value, kind); kind is "limite" (solid, ink), "centro" (thin) or
    "zona" (dotted, for the 1 and 2 sigma lines).
    """
    estilo = {"limite": dict(color=TINTA, lw=1.4), "centro": dict(color=TINTA_2, lw=1),
              "zona": dict(color=TINTA_2, lw=1, ls=(0, (1, 2)))}
    for nome, valor, tipo in linhas:
        ax.hlines(valor, 0, x_fim, zorder=1, **estilo[tipo])
        ax.annotate(f"{nome} {br(valor, decimais)}", xy=(x_fim, valor), xytext=(4, 0),
                    textcoords="offset points", ha="left", va="center", fontsize=8, color=TINTA,
                    annotation_clip=False)


def _base_zero(ax, topo):
    """Y axis from zero to ``topo`` with a little room below, so a label at zero clears the x axis."""
    ax.set_ylim(-0.07 * topo, topo)
    ax.set_yticks([t for t in ax.get_yticks() if 0 <= t <= topo])


def _circular_fora(ax, xs, ys, rotulo="fora de controle"):
    """Circle the points beyond a limit; the legend carries the text label."""
    ax.scatter(xs, ys, s=150, facecolor="none", edgecolor=DESTAQUE, linewidth=2, zorder=4, label=rotulo)


def _fase2(ax, inicio, fim, rotulo=True):
    ax.axvspan(inicio - 0.5, fim + 0.5, color=FASE2, zorder=0)
    ax.axvline(inicio - 0.5, color=TINTA_2, lw=0.8, zorder=1)
    if rotulo:
        ax.text(inicio - 0.3, 0.97, "Fase II: limites já fixados", transform=ax.get_xaxis_transform(),
                ha="left", va="top", fontsize=8.5, color=TINTA_2)


def u2_subgrupos():
    """Fig. u2-subgrupos: the five shafts of each subgroup and the subgroup mean."""
    sub = u2.carregar_subgrupos()
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    for s in sub:
        ax.scatter([s.numero] * len(s.valores), s.valores, s=16, color=CINZA_EIXOS, edgecolor="white",
                   linewidth=0.6, zorder=2, label="Eixo medido" if s.numero == 1 else None)
        ax.hlines(s.media, s.numero - 0.32, s.numero + 0.32, color=COR["A"], lw=3, zorder=3,
                  label="Média do subgrupo" if s.numero == 1 else None)
    ax.set_xticks(range(1, len(sub) + 1, 2))
    ax.set_xlim(0.2, len(sub) + 0.8)
    ax.set_xlabel("Subgrupo (um por hora, na ordem de coleta)")
    ax.set_ylabel("Diâmetro (mm)")
    ax.yaxis.set_major_formatter(_virgula(2))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2, fontsize=8.5)
    fig.tight_layout()
    return fig


def u2_xbar_r():
    """Fig. u2-xbar-r: X-bar and R charts, limits from the Phase I subgroups."""
    sub, base, f = _u2_fase1()
    k = np.arange(1, len(sub) + 1)
    xb = np.array([s.media for s in sub])
    rr = np.array([s.amplitude for s in sub])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.6, 5.6), sharex=True, height_ratios=(3, 2))
    for ax in (ax1, ax2):
        _fase2(ax, base + 1, len(sub), rotulo=ax is ax1)
    # X-bar chart
    ax1.plot(k, xb, color=TINTA_2, lw=1, zorder=2)
    ax1.scatter(k, xb, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3)
    fora = u2.fora(xb, f.lic, f.lsc)
    _circular_fora(ax1, fora, xb[np.array(fora) - 1], "além do LSC (sinal)")
    for i in fora:
        ax1.annotate(str(i), (i, xb[i - 1]), xytext=(-9, 5), textcoords="offset points", fontsize=8.5,
                     color=TINTA, ha="right")
    _linhas_controle(ax1, len(sub) + 0.5, [("LSC", f.lsc, "limite"), ("LC", f.centro, "centro"),
                                           ("LIC", f.lic, "limite")])
    ax1.set_ylabel("Média do subgrupo (mm)")
    ax1.set_title("Gráfico X̄")
    ax1.yaxis.set_major_formatter(_virgula(3))
    ax1.legend(loc="upper left", fontsize=8.5, bbox_to_anchor=(0.0, 0.88))
    # R chart
    ax2.plot(k, rr, color=TINTA_2, lw=1, zorder=2)
    ax2.scatter(k, rr, s=26, color=COR["B"], edgecolor="white", linewidth=0.8, zorder=3)
    _linhas_controle(ax2, len(sub) + 0.5, [("LSC", f.lsc_r, "limite"), ("LC", f.rbar, "centro"),
                                           ("LIC", f.lic_r, "limite")])
    ax2.set_ylabel("Amplitude (mm)")
    ax2.set_title("Gráfico R")
    _base_zero(ax2, f.lsc_r * 1.15)
    ax2.yaxis.set_major_formatter(_virgula(3))
    ax2.set_xlabel("Subgrupo (um por hora)")
    ax2.set_xticks(range(1, len(sub) + 1, 2))
    ax2.set_xlim(0.4, len(sub) + 4.6)
    for ax in (ax1, ax2):
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return fig


def u2_imr():
    """Fig. u2-imr: I and MR charts of the 30 lots."""
    ind = u2.carregar_individuais()
    x = np.array([r["diametro_mm"] for r in ind])
    mr = np.array(u2.amplitudes_moveis(x))
    lim = u2.limites_imr(x)
    lotes = np.arange(1, len(x) + 1)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.6, 5.6), sharex=True, height_ratios=(3, 2))
    ax1.plot(lotes, x, color=TINTA_2, lw=1, zorder=2)
    ax1.scatter(lotes, x, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3)
    fora_i = u2.fora(x, lim.lic, lim.lsc)
    _circular_fora(ax1, fora_i, x[np.array(fora_i) - 1], "além do LSC (sinal)")
    for i in fora_i:
        ax1.annotate(f"lote {i}", (i, x[i - 1]), xytext=(-10, 0), textcoords="offset points", fontsize=8.5,
                     color=TINTA, ha="right", va="center")
    _linhas_controle(ax1, len(x) + 0.5, [("LSC", lim.lsc, "limite"), ("LC", lim.media, "centro"),
                                         ("LIC", lim.lic, "limite")])
    ax1.set_ylabel("Diâmetro (mm)")
    ax1.set_title("Gráfico I")
    ax1.yaxis.set_major_formatter(_virgula(3))
    ax1.legend(loc="upper left", fontsize=8.5)
    # MR chart: the moving range number j ends at lot j + 1
    ax2.plot(lotes[1:], mr, color=TINTA_2, lw=1, zorder=2)
    ax2.scatter(lotes[1:], mr, s=26, color=COR["B"], edgecolor="white", linewidth=0.8, zorder=3)
    fora_mr = [j + 1 for j in u2.fora(mr, lim.lic_mr, lim.lsc_mr)]
    _circular_fora(ax2, fora_mr, mr[np.array(fora_mr) - 2], "além do LSC (sinal)")
    _linhas_controle(ax2, len(x) + 0.5, [("LSC", lim.lsc_mr, "limite"), ("LC", lim.mrbar, "centro"),
                                         ("LIC", lim.lic_mr, "limite")])
    ax2.set_ylabel("Amplitude móvel (mm)")
    ax2.set_title("Gráfico MR")
    _base_zero(ax2, mr.max() * 1.15)
    ax2.yaxis.set_major_formatter(_virgula(3))
    ax2.legend(loc="upper left", fontsize=8.5)
    ax2.set_xlabel("Lote (um por dia de produção)")
    ax2.set_xticks(range(1, len(x) + 1, 2))
    ax2.set_xlim(0.4, len(x) + 4.6)
    for ax in (ax1, ax2):
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return fig


def u2_regras():
    """Fig. u2-regras: X-bar chart with the 1 and 2 sigma lines and the rule that signals."""
    sub, base, f = _u2_fase1()
    k = np.arange(1, len(sub) + 1)
    xb = np.array([s.media for s in sub])
    regras = u2.regras(xb, f.centro, f.sigma_media)
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    _fase2(ax, base + 1, len(sub))
    ax.plot(k, xb, color=TINTA_2, lw=1, zorder=2)
    ax.scatter(k, xb, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3)
    rotulos = {}
    for regra, pontos in regras.items():
        for i in pontos:
            rotulos.setdefault(i, []).append(regra)
    for i, rs in sorted(rotulos.items()):
        ax.scatter([i], [xb[i - 1]], s=150, facecolor="none", edgecolor=DESTAQUE, linewidth=2, zorder=4)
        ax.annotate(", ".join(map(str, rs)), (i, xb[i - 1]), xytext=(0, 11), textcoords="offset points",
                    fontsize=9, color=TINTA, ha="center", fontweight="bold",
                    bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.9))
    _linhas_controle(ax, len(sub) + 0.5, [("LSC (+3σ)", f.lsc, "limite"), ("+2σ", f.centro + 2 * f.sigma_media, "zona"),
                                          ("+1σ", f.centro + f.sigma_media, "zona"), ("LC", f.centro, "centro"),
                                          ("−1σ", f.centro - f.sigma_media, "zona"),
                                          ("−2σ", f.centro - 2 * f.sigma_media, "zona"),
                                          ("LIC (−3σ)", f.lic, "limite")])
    ax.set_xlabel("Subgrupo (um por hora)")
    ax.set_ylabel("Média do subgrupo (mm)")
    ax.yaxis.set_major_formatter(_virgula(3))
    ax.set_xticks(range(1, len(sub) + 1, 2))
    ax.set_xlim(0.4, len(sub) + 4.6)
    ax.set_ylim(f.lic - 0.002, xb.max() + 0.004)
    ax.grid(axis="x", visible=False)
    ax.set_title("Gráfico X̄: números = regras que dão sinal no ponto (1 a 4)")
    fig.tight_layout()
    return fig


def u2_especificacao():
    """Fig. u2-especificacao: shafts, subgroup means, control limits and specification limits."""
    sub, base, f = _u2_fase1()
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    for s in sub:
        passo = 0.09
        xs = s.numero + passo * (np.arange(len(s.valores)) - (len(s.valores) - 1) / 2)
        ax.scatter(xs, s.valores, s=11, color=CINZA_EIXOS, edgecolor="none", zorder=2,
                   label="Eixo medido" if s.numero == 1 else None)
    medias = [s.media for s in sub]
    ax.plot([s.numero for s in sub], medias, color=COR["A"], lw=1.2, zorder=3)
    ax.scatter([s.numero for s in sub], medias, s=30, color=COR["A"], edgecolor="white", linewidth=0.8,
               zorder=4, label="Média do subgrupo")
    ax.axhline(f.lsc, color=TINTA, lw=1.4, zorder=1, label="Limites de controle do gráfico X̄")
    ax.axhline(f.lic, color=TINTA, lw=1.4, zorder=1)
    ax.axhline(f.centro, color=TINTA_2, lw=1, zorder=1)
    for valor, nome in ((f.lsc, "LSC"), (f.lic, "LIC")):
        ax.annotate(f"{nome} = {br(valor, 4)} mm", xy=(0, valor), xycoords=("axes fraction", "data"),
                    xytext=(4, 4 if nome == "LSC" else -12), textcoords="offset points", ha="left",
                    fontsize=8.5, color=TINTA)
    _limites_especificacao(ax, orient="h")
    for linha in ax.get_lines():
        if linha.get_linestyle() != "-":
            linha.set_label("Limites de especificação")
            break
    ax.set_xlabel("Subgrupo (um por hora)")
    ax.set_ylabel("Diâmetro (mm)")
    ax.set_xticks(range(1, len(sub) + 1, 2))
    ax.set_xlim(0.2, len(sub) + 0.8)
    ax.set_ylim(D.LSL_MM - 0.012, D.USL_MM + 0.020)
    ax.yaxis.set_major_formatter(_virgula(2))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=4, fontsize=8.5, handlelength=1.6)
    fig.tight_layout()
    return fig


# --- Unit 3: control charts for attributes ---------------------------------------------


def _u3_pct(valor: float, decimais: int = 1) -> str:
    return f"{br(valor * 100, decimais)}%"


def u3_p():
    """Fig. u3-p: p chart of the 25 days, limits from all 25 days, one pair of limits per day."""
    dias = u3.carregar_defeituosos()
    lim = u3.limites_p(dias)
    k = np.array([d.numero for d in dias])
    p = np.array([d.p for d in dias])
    lsc = np.array([l.lsc for l in lim.dias])
    lic = np.array([l.lic for l in lim.dias])
    fora = u3.fora_p(dias, lim)
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    ax.step(k, lsc, where="mid", color=TINTA, lw=1.4, zorder=1, label="LSC de cada dia")
    ax.step(k, lic, where="mid", color=TINTA, lw=1.4, ls=(0, (5, 2)), zorder=1,
            label="LIC de cada dia (zero quando a conta dá negativo)")
    ax.hlines(lim.pbar, 0.4, len(dias) + 0.5, color=TINTA_2, lw=1, zorder=1)  # ends where its label starts
    ax.annotate(f"LC = {_u3_pct(lim.pbar, 2)}", xy=(len(dias) + 0.5, lim.pbar), xytext=(4, 0),
                textcoords="offset points", ha="left", va="center", fontsize=8, color=TINTA,
                annotation_clip=False)
    ax.plot(k, p, color=TINTA_2, lw=1, zorder=2)
    ax.scatter(k, p, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3, label="Fração do dia")
    _circular_fora(ax, fora, p[np.array(fora) - 1], "além do LSC (sinal)")
    for i in fora:
        ax.annotate(f"dia {i}", (i, p[i - 1]), xytext=(-12, 0), textcoords="offset points", fontsize=8.5,
                    color=TINTA, ha="right", va="center")
    ax.set_xlabel("Dia de inspeção (um por dia de produção)")
    ax.set_ylabel("Eixos defeituosos (% dos inspecionados)")
    ax.set_xticks(range(1, len(dias) + 1, 2))
    ax.set_xlim(0.4, len(dias) + 4.6)
    topo = max(p.max(), lsc.max()) * 1.12
    ax.set_ylim(-0.04 * topo, topo)
    ax.set_yticks([t for t in ax.get_yticks() if 0 <= t <= topo])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos: _u3_pct(v, 0)))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2, fontsize=8.5)
    fig.tight_layout()
    return fig


def u3_c():
    """Fig. u3-c: c chart of the 30 samples, limits from all 30 samples."""
    amostras = u3.carregar_defeitos()
    lim = u3.limites_c(amostras)
    k = np.array([a.numero for a in amostras])
    c = np.array([a.defeitos for a in amostras])
    fora = u3.fora_c(amostras, lim)
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    _linhas_controle(ax, len(amostras) + 0.5, [("LSC", lim.lsc, "limite"), ("LC", lim.cbar, "centro"),
                                               ("LIC", lim.lic, "limite")], decimais=2)
    ax.plot(k, c, color=TINTA_2, lw=1, zorder=2)
    ax.scatter(k, c, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3,
               label="Defeitos na amostra")
    _circular_fora(ax, fora, c[np.array(fora) - 1], "além do LSC (sinal)")
    for i in fora:
        ax.annotate(f"amostra {i}", (i, c[i - 1]), xytext=(-12, 0), textcoords="offset points",
                    fontsize=8.5, color=TINTA, ha="right", va="center")
    ax.annotate(f"o cálculo dá {br(lim.lic_bruto, 2)}: LIC = 0", xy=(0.4, 0), xytext=(4, 6),
                textcoords="offset points", ha="left", va="bottom", fontsize=8, color=TINTA_2)
    ax.set_xlabel("Amostra de 10 eixos (uma por dia de produção)")
    ax.set_ylabel("Defeitos na amostra")
    ax.set_xticks(range(1, len(amostras) + 1, 2))
    ax.set_xlim(0.4, len(amostras) + 4.6)
    topo = max(c.max(), lim.lsc) + 2
    ax.set_ylim(-0.04 * topo, topo)
    ax.yaxis.set_major_locator(MultipleLocator(2))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()
    return fig


def u3_poisson():
    """Fig. u3-poisson: Poisson probabilities with the revised cbar, the normal curve and the UCL."""
    amostras = u3.carregar_defeitos()
    lim = u3.limites_c(amostras, excluir=[D.U3_SPECIAL_SAMPLE])
    k = np.arange(0, 16)
    prob = np.array([u3.poisson_pmf(int(i), lim.cbar) for i in k])
    x = np.linspace(-4, 16, 400)
    normal = np.exp(-((x - lim.cbar) ** 2) / (2 * lim.cbar)) / math.sqrt(2 * math.pi * lim.cbar)
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    ax.bar(k, prob, width=0.8, color=COR["A"], edgecolor="white", linewidth=0.6, zorder=2,
           label=f"Poisson, média {br(lim.cbar, 2)}")
    ax.plot(x, normal, color=COR["B"], lw=2, zorder=3,
            label=f"Normal, média {br(lim.cbar, 2)} e desvio-padrão {br(lim.sigma, 2)}")
    ax.axvline(lim.lsc, color=TINTA, lw=1.4, zorder=4)
    ax.annotate(f"LSC = {br(lim.lsc, 2)}", xy=(lim.lsc, 1), xycoords=("data", "axes fraction"),
                xytext=(5, -12), textcoords="offset points", ha="left", va="top", fontsize=8.5, color=TINTA)
    ax.set_xlabel("Defeitos na amostra de 10 eixos")
    ax.set_ylabel("Probabilidade")
    ax.set_xticks(range(-4, 17, 2))
    ax.set_xlim(-4.6, 16.6)
    ax.yaxis.set_major_locator(MultipleLocator(0.05))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos: _u3_pct(v, 0)))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.85), fontsize=8.5)
    fig.tight_layout()
    return fig


# --- Unit 4: process capability -------------------------------------------------------------
# Control limits are solid lines in text ink and specification limits are dashed, as in Unit 2.


def u4_xbar_r():
    """Fig. u4-xbar-r: X-bar and R charts of the 25 capability-study subgroups, limits from all 25."""
    est = u4.estudo(u4.carregar())
    f, sub = est.lim, est.subgrupos
    k = np.arange(1, len(sub) + 1)
    xb, rr = np.array(est.medias), np.array(est.amplitudes)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.6, 5.6), sharex=True, height_ratios=(3, 2))
    ax1.plot(k, xb, color=TINTA_2, lw=1, zorder=2)
    ax1.scatter(k, xb, s=26, color=COR["A"], edgecolor="white", linewidth=0.8, zorder=3)
    alto, baixo = int(np.argmax(xb)) + 1, int(np.argmin(xb)) + 1
    for i, deslocamento in ((alto, (-6, 6)), (baixo, (6, -12))):
        ax1.annotate(f"subgrupo {i}", (i, xb[i - 1]), xytext=deslocamento, textcoords="offset points",
                     fontsize=8.5, color=TINTA, ha="right" if i == alto else "left")
    _linhas_controle(ax1, len(sub) + 0.5, [("LSC", f.lsc, "limite"), ("LC", f.centro, "centro"),
                                           ("LIC", f.lic, "limite")])
    ax1.set_ylabel("Média do subgrupo (mm)")
    ax1.set_title("Gráfico X̄")
    ax1.yaxis.set_major_formatter(_virgula(3))
    ax2.plot(k, rr, color=TINTA_2, lw=1, zorder=2)
    ax2.scatter(k, rr, s=26, color=COR["B"], edgecolor="white", linewidth=0.8, zorder=3)
    _linhas_controle(ax2, len(sub) + 0.5, [("LSC", f.lsc_r, "limite"), ("LC", f.rbar, "centro"),
                                           ("LIC", f.lic_r, "limite")])
    ax2.set_ylabel("Amplitude (mm)")
    ax2.set_title("Gráfico R")
    _base_zero(ax2, f.lsc_r * 1.15)
    ax2.yaxis.set_major_formatter(_virgula(3))
    ax2.set_xlabel("Subgrupo (um por hora de produção)")
    ax2.set_xticks(range(1, len(sub) + 1, 2))
    ax2.set_xlim(0.4, len(sub) + 4.6)
    for ax in (ax1, ax2):
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return fig


def u4_cp_cpk():
    """Fig. u4-cp-cpk: the same spread, centred on the nominal and at the study mean, against the specification."""
    est = u4.estudo(u4.carregar())
    sigma = est.lim.sigma
    centrado, real = u4.indices(D.NOMINAL_MM, sigma), est.dentro
    xx = np.linspace(24.90, 25.10, 800)
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.6), sharey=True)
    for ax, ind, titulo, rotulo in (
        (axes[0], centrado, "Centrado no nominal", f"Cp = Cpk = {br(centrado.cp, 2)}"),
        (axes[1], real, "Média do estudo", f"Cp = {br(real.cp, 2)} · Cpk = {br(real.cpk, 2)}"),
    ):
        dens = np.exp(-0.5 * ((xx - ind.media) / sigma) ** 2) / (sigma * math.sqrt(2 * math.pi))
        ax.axvspan(D.LSL_MM, D.USL_MM, color="#f2f2f2", zorder=0)
        _limites_especificacao(ax, orient="v")
        ax.fill_between(xx, dens, color=COR["A"], alpha=0.25, lw=0, zorder=2)
        ax.plot(xx, dens, color=COR["A"], lw=2, zorder=3)
        ax.axvline(ind.media, color=TINTA, lw=1.2, zorder=4)
        ax.text(0.5, 0.97, rotulo, transform=ax.transAxes, ha="center", va="top", fontsize=9.5, color=TINTA, zorder=5,
                bbox=dict(fc="white", ec="none", pad=1.5))
        ax.set_title(titulo, pad=16)
        ax.set_xlabel("Diâmetro (mm)")
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.grid(False)
        ax.set_xlim(xx[0], xx[-1])
        ax.xaxis.set_major_locator(MultipleLocator(0.05))
        ax.xaxis.set_major_formatter(_virgula(2))
        ax.set_ylim(0, dens.max() * 1.25)
    fig.tight_layout()
    return fig


def u4_histograma():
    """Fig. u4-histograma: the 125 diameters of the study, the normal curve (mean, Rbar/d2) and the specification."""
    est = u4.estudo(u4.carregar())
    x = np.array(u4.valores(list(est.subgrupos)))
    largura = 0.005
    bordas = np.arange(24.985, 25.0401, largura)
    xx = np.linspace(24.94, 25.06, 600)
    fig, ax = plt.subplots(figsize=(8.0, 3.8))
    ax.axvspan(D.LSL_MM, D.USL_MM, color="#f2f2f2", zorder=0)
    ax.hist(x, bins=bordas, color=COR["A"], edgecolor="white", linewidth=1.2, zorder=2, label="Eixos medidos")
    sigma, media = est.lim.sigma, est.lim.centro
    dens = np.exp(-0.5 * ((xx - media) / sigma) ** 2) / (sigma * math.sqrt(2 * math.pi))
    ax.plot(xx, est.n * largura * dens, color=COR["B"], lw=2, zorder=3, label="Curva normal (média e R̄/d₂)")
    ax.axvline(D.NOMINAL_MM, color=TINTA_2, lw=1, zorder=1)
    ax.annotate("nominal", xy=(D.NOMINAL_MM, 1), xycoords=("data", "axes fraction"), xytext=(0, 2),
                textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=TINTA_2)
    _limites_especificacao(ax, orient="v")
    ax.set_xlabel("Diâmetro (mm)")
    ax.set_ylabel("Nº de eixos")
    ax.set_xlim(xx[0], xx[-1])
    ax.xaxis.set_major_locator(MultipleLocator(0.01))
    ax.xaxis.set_major_formatter(_virgula(2))
    ax.yaxis.set_major_locator(MultipleLocator(5))
    ax.grid(axis="x", visible=False)
    # below the axes: inside them it sits on top of the LIE line
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=8.5, frameon=False)
    fig.tight_layout()
    return fig
