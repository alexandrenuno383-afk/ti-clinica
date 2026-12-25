import argparse
import csv
import math
import statistics
from pathlib import Path

from analysis_data import HIT_RATES, METRICS, VARIANTS, describe, load_results, metric_values

DEFAULT_CLINICA = "data/results-clinica.csv"
SUMMARY_PATH = Path("data/summary-clinica.csv")


def iqr(values):
    if len(values) < 2:
        return 0.0
    quartiles = statistics.quantiles(values, n=4, method="inclusive")
    return quartiles[2] - quartiles[0]


def t_critico(gl):
    """Quantil 97,5 % da t de Student (sem SciPy): Simpson para a área, bisseção para o valor."""
    c = math.exp(math.lgamma((gl + 1) / 2) - math.lgamma(gl / 2)) / math.sqrt(gl * math.pi)

    def area(x, passos=2000):
        h = x / passos
        f = [c * (1 + (i * h) ** 2 / gl) ** (-(gl + 1) / 2) for i in range(passos + 1)]
        return h / 3 * (f[0] + f[-1] + 4 * sum(f[1:-1:2]) + 2 * sum(f[2:-1:2]))

    baixo, alto = 0.0, 20.0
    for _ in range(50):
        meio = (baixo + alto) / 2
        baixo, alto = (meio, alto) if area(meio) < 0.475 else (baixo, meio)
    return baixo


def ic95(values):
    """Intervalo de confiança de 95 % da média das reduções emparelhadas."""
    media = statistics.mean(values)
    margem = t_critico(len(values) - 1) * statistics.stdev(values) / math.sqrt(len(values))
    return media - margem, media + margem


def veredicto(ic, minimo, maximo):
    """O intervalo todo dentro da previsão, todo fora, ou a apanhar o limiar."""
    if minimo <= ic[0] and ic[1] < maximo:
        return "confirmada"
    if ic[1] < minimo or ic[0] >= maximo:
        return "rejeitada"
    return "INCONCLUSIVA (o intervalo apanha o limiar)"


def paired_rows(groups, hit):
    by_rep = {}
    for variant in VARIANTS:
        for row in groups.get((hit, variant), []):
            by_rep.setdefault(int(row["rep"]), {})[variant] = row
    return [rows for _, rows in sorted(by_rep.items()) if all(v in rows for v in VARIANTS)]


def reducoes(pares, metrica):
    """Redução percentual de B em relação a A, em cada par."""
    campo = METRICS[metrica]
    return [100 * (1 - float(p["B"][campo]) / float(p["A"][campo])) for p in pares]


def print_reducoes(groups):
    print("\nRedução média (%) por percentil, com IC de 95 %, e diferença média em ms")
    for hit in HIT_RATES:
        pares = paired_rows(groups, hit)
        if len(pares) < 2:
            continue
        for metrica in ("p50", "p95", "p99"):
            r, campo = reducoes(pares, metrica), METRICS[metrica]
            ms = statistics.mean(float(p["A"][campo]) - float(p["B"][campo]) for p in pares)
            ic = ic95(r)
            print(
                f"{hit:>6}% {metrica} {statistics.mean(r):>6.1f}  [{ic[0]:.1f}; {ic[1]:.1f}]"
                f"  {ms:>5.1f} ms"
            )


def write_summary_csv(groups, path):
    fields = ["hit_target", "variant", "n"]
    for metric in ("p50", "p95", "p99", "avg"):
        fields.extend(f"{metric}_{stat}_ms" for stat in ("mean", "std", "median"))

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for hit in HIT_RATES:
            for variant in VARIANTS:
                rows = groups.get((hit, variant), [])
                result = {"hit_target": hit, "variant": variant, "n": len(rows)}
                for metric in ("p50", "p95", "p99", "avg"):
                    stats = describe(metric_values(rows, metric))
                    for stat in ("mean", "std", "median"):
                        value = stats[stat]
                        result[f"{metric}_{stat}_ms"] = (
                            round(value, 6) if isinstance(value, (float, int)) else value
                        )
                writer.writerow(result)


def print_existing_table(groups):
    print(
        f"{'acerto':>7} {'n':>2} {'p95 A':>9} {'p95 B':>9} "
        f"{'redução p95 (mediana)':>22} {'IQR':>6} {'acerto real':>12} "
        f"{'SQL/ped A':>10} {'SQL/ped B':>10}"
    )
    reductions_by_hit = {}
    for hit in HIT_RATES:
        reductions, p95_a, p95_b, real_hits, sql_a, sql_b = [], [], [], [], [], []
        for pair in paired_rows(groups, hit):
            a, b = pair["A"], pair["B"]
            a_p95, b_p95 = float(a["p95_ms"]), float(b["p95_ms"])
            reductions.append((a_p95 - b_p95) / a_p95 * 100)
            p95_a.append(a_p95)
            p95_b.append(b_p95)
            if b.get("hit_real", "") != "":
                real_hits.append(float(b["hit_real"]) * 100)
            sql_a.append(float(a["sql_per_req"]))
            sql_b.append(float(b["sql_per_req"]))
        if not reductions:
            continue
        reductions_by_hit[hit] = reductions
        print(
            f"{hit:>6}% {len(reductions):>2} {statistics.median(p95_a):>7.2f}ms "
            f"{statistics.median(p95_b):>7.2f}ms {statistics.median(reductions):>20.1f}% "
            f"{iqr(reductions):>6.1f} "
            f"{(statistics.median(real_hits) if real_hits else 0):>11.1f}% "
            f"{statistics.median(sql_a):>10.3f} {statistics.median(sql_b):>10.3f}"
        )

    print("\nRedução média do p95 (pares A/B da mesma repetição) e intervalo de confiança de 95 %")
    # Hipótese: pelo menos 50 % com 99 % de acertos; positiva mas menor do que 50 % com 80 %
    previsao = {99: (50, math.inf), 80: (0, 50)}
    for hit, reductions in reductions_by_hit.items():
        if len(reductions) < 2:
            print(f"{hit:>6}%  só {len(reductions)} repetição: sem intervalo")
            continue
        ic = ic95(reductions)
        fim = f"  hipótese {veredicto(ic, *previsao[hit])}" if hit in previsao else ""
        print(f"{hit:>6}% {statistics.mean(reductions):>7.1f}%  [{ic[0]:.1f}; {ic[1]:.1f}]{fim}")


def print_descriptive_table(groups):
    print("\nEstatísticas por variante e taxa de acerto (média, desvio padrão e mediana)")
    print(
        f"{'acerto':>7} {'var':>4} {'n':>2} "
        f"{'p50 média':>10} {'DP':>8} {'mediana':>9} "
        f"{'p95 média':>10} {'DP':>8} {'mediana':>9} "
        f"{'p99 média':>10} {'DP':>8} {'mediana':>9} "
        f"{'avg média':>10} {'DP':>8} {'mediana':>9}"
    )
    for hit in HIT_RATES:
        for variant in VARIANTS:
            rows = groups.get((hit, variant), [])
            if not rows:
                continue
            stats = {metric: describe(metric_values(rows, metric)) for metric in ("p50", "p95", "p99", "avg")}
            print(
                f"{hit:>6}% {variant:>4} {len(rows):>2} "
                + " ".join(
                    f"{stats[m]['mean']:>9.3f} {stats[m]['std']:>8.3f} "
                    f"{stats[m]['median']:>9.3f}"
                    for m in ("p50", "p95", "p99", "avg")
                )
            )


def main():
    parser = argparse.ArgumentParser(description="Resume os resultados do benchmark.")
    parser.add_argument("input", nargs="?", default=DEFAULT_CLINICA)
    parser.add_argument("--summary", type=Path, default=SUMMARY_PATH)
    args = parser.parse_args()

    groups = load_results(args.input)
    print_existing_table(groups)
    print_reducoes(groups)
    print_descriptive_table(groups)
    write_summary_csv(groups, args.summary)
    print(f"\nResumo detalhado gravado em {args.summary}")


if __name__ == "__main__":
    main()
