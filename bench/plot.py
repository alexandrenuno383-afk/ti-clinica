import argparse
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from analysis_data import HIT_RATES, describe, load_results, metric_values
from summarize import ic95, paired_rows

DEFAULT_INPUT = "data/results-clinica.csv"
OUTPUT_DIR = Path("figures/clinica")
COLORS = {"A": "#35618f", "B": "#d1762f"}


def aggregate(groups, hit, variant, metric):
    values = metric_values(groups.get((hit, variant), []), metric)
    if not values:
        raise ValueError(f"Sem dados para hit_target={hit}, variante={variant}")
    return describe(values)


def style_axis(axis):
    axis.set_axisbelow(True)
    axis.grid(axis="y", color="#d9d9d9", linewidth=0.6)
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.tick_params(labelsize=8)


def gravar(fig, output_dir, nome):
    """PNG para o README, PDF vetorial para o artigo."""
    for extensao in ("png", "pdf"):
        fig.savefig(output_dir / f"{nome}.{extensao}", dpi=300, facecolor="white", bbox_inches="tight")
    plt.close(fig)


def plot_latency(groups, output_dir):
    positions = list(range(len(HIT_RATES)))
    width = 0.34
    fig, axes = plt.subplots(1, 2, figsize=(7.05, 2.65), sharex=True)

    for axis, metric, title in zip(axes, ("p50", "p95"), ("Latência p50", "Latência p95")):
        for offset, variant in ((-width / 2, "A"), (width / 2, "B")):
            stats = [aggregate(groups, hit, variant, metric) for hit in HIT_RATES]
            axis.bar(
                [p + offset for p in positions],
                [s["mean"] for s in stats],
                width=width,
                yerr=[s["std"] for s in stats],
                capsize=3,
                color=COLORS[variant],
                edgecolor="white",
                linewidth=0.5,
                label=f"Variante {variant}",
            )
        axis.set_title(title, fontsize=9, pad=5)
        axis.set_ylabel("Latência (ms)", fontsize=8)
        axis.set_xticks(positions, [f"{hit}%" for hit in HIT_RATES])
        axis.set_xlabel("Taxa de acerto alvo", fontsize=8)
        style_axis(axis)

    fig.tight_layout(w_pad=1.3, rect=(0, 0, 1, 0.93))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8, loc="upper center", ncols=2)
    gravar(fig, output_dir, "fig1_latencia")


def plot_sql(groups, output_dir):
    positions = list(range(len(HIT_RATES)))
    width = 0.42
    fig, axis = plt.subplots(figsize=(4.8, 2.65))
    for offset, variant in ((-width / 2, "A"), (width / 2, "B")):
        stats = [aggregate(groups, hit, variant, "sql_per_req") for hit in HIT_RATES]
        axis.bar(
            [p + offset for p in positions],
            [s["mean"] for s in stats],
            width=width,
            yerr=[s["std"] for s in stats],
            capsize=3,
            color=COLORS[variant],
            edgecolor="white",
            linewidth=0.5,
            label=f"Variante {variant}",
        )
    axis.set_ylabel("Consultas SQL por pedido", fontsize=8)
    axis.set_xlabel("Taxa de acerto alvo", fontsize=8)
    axis.set_xticks(positions, [f"{hit}%" for hit in HIT_RATES])
    axis.legend(frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(0.5, 1), ncols=2)
    style_axis(axis)
    fig.tight_layout()
    gravar(fig, output_dir, "fig2_sql")


def plot_reducao(groups, output_dir):
    """Um ponto por par A/B, a média com o IC de 95 % e o limiar da hipótese."""
    fig, axis = plt.subplots(figsize=(3.5, 2.7))
    for x, hit in enumerate(HIT_RATES):
        reducoes = [
            100 * (1 - float(par["B"]["p95_ms"]) / float(par["A"]["p95_ms"]))
            for par in paired_rows(groups, hit)
        ]
        # Pontos afastados na horizontal só para se verem; a ordem é a das repetições
        passo = 0.3 / max(len(reducoes) - 1, 1)
        xs = [x - 0.3 + i * passo for i in range(len(reducoes))]
        axis.scatter(xs, reducoes, s=9, color=COLORS["B"], alpha=0.65, linewidths=0,
                     label="Par A/B" if x == 0 else None)
        if len(reducoes) < 2:
            continue
        media, ic = statistics.mean(reducoes), ic95(reducoes)
        axis.errorbar(x + 0.18, media, yerr=[[media - ic[0]], [ic[1] - media]], fmt="o",
                      markersize=4, capsize=3, color=COLORS["A"],
                      label="Média e IC 95 %" if x == 0 else None)
    axis.axhline(50, color="#444444", linestyle="--", linewidth=0.9, label="Limiar de 50 %")
    axis.axhline(0, color="#444444", linewidth=0.7)
    axis.set_ylim(-28, 58)
    axis.set_ylabel("Redução do p95 (%)", fontsize=8)
    axis.set_xlabel("Taxa de acerto alvo", fontsize=8)
    axis.set_xticks(range(len(HIT_RATES)), [f"{hit}%" for hit in HIT_RATES])
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}".replace("-", "−")))
    style_axis(axis)
    axis.legend(frameon=False, fontsize=6.5, loc="lower center", bbox_to_anchor=(0.45, 1), ncols=3,
                columnspacing=1, handletextpad=0.4)
    fig.tight_layout()
    gravar(fig, output_dir, "fig3_reducao")


def main():
    parser = argparse.ArgumentParser(description="Gera figuras dos resultados do benchmark.")
    parser.add_argument("input", nargs="?", default=DEFAULT_INPUT)
    parser.add_argument("--figures", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    groups = load_results(args.input)
    args.figures.mkdir(parents=True, exist_ok=True)
    plot_latency(groups, args.figures)
    plot_sql(groups, args.figures)
    plot_reducao(groups, args.figures)
    print(f"Figuras gravadas em {args.figures}/ (PNG e PDF)")


if __name__ == "__main__":
    main()
