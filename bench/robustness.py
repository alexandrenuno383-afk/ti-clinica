"""Verificações de robustez da redução do p95 (artigo, tabelas de robustez).

1. Média, mediana e IQR das reduções, e IC de 95 % por bootstrap emparelhado (BCa).
2. A mesma análise sem a repetição 11 e sem os pares com corridas lentas.
Só usa a biblioteca padrão e uma semente fixa: dá sempre os mesmos números.
"""

import argparse
import random
import statistics
from statistics import NormalDist

from analysis_data import HIT_RATES, load_results
from summarize import DEFAULT_CLINICA, ic95, iqr, paired_rows, reducoes

AMOSTRAS = 20_000
SEMENTE = 42
LENTA = 1.10  # p95 mais de 10 % acima da mediana da sua condição


def bca95(valores, amostras=AMOSTRAS, semente=SEMENTE):
    """IC de 95 % da média por bootstrap BCa. Cada valor já é um par A/B, que fica inteiro."""
    normal, rng, n = NormalDist(), random.Random(semente), len(valores)
    media = statistics.fmean(valores)
    medias = sorted(statistics.fmean(rng.choices(valores, k=n)) for _ in range(amostras))
    # Correção do enviesamento: em que quantil das reamostras está a média observada
    z0 = normal.inv_cdf(sum(m < media for m in medias) / amostras)
    # Aceleração (assimetria), por jackknife: a média sem cada um dos pares
    sem = [(sum(valores) - v) / (n - 1) for v in valores]
    desvios = [statistics.fmean(sem) - v for v in sem]
    a = sum(d**3 for d in desvios) / (6 * sum(d**2 for d in desvios) ** 1.5)

    def limite(p):
        z = z0 + normal.inv_cdf(p)
        return medias[min(amostras - 1, int(amostras * normal.cdf(z0 + z / (1 - a * z))))]

    return limite(0.025), limite(0.975)


def sem_lentas(groups, hit):
    """Pares em que nenhuma das duas corridas passa LENTA vezes a mediana da sua condição."""
    pares = paired_rows(groups, hit)
    limite = {v: LENTA * statistics.median(float(p[v]["p95_ms"]) for p in pares) for v in "AB"}
    return [p for p in pares if all(float(p[v]["p95_ms"]) <= limite[v] for v in "AB")]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", default=DEFAULT_CLINICA)
    groups = load_results(parser.parse_args().input)

    print("Redução do p95 (%): média, mediana, IQR e IC de 95 % da média por dois métodos")
    print(f"{'acerto':>7} {'média':>6} {'mediana':>8} {'IQR':>5}  {'t de Student':<15} bootstrap BCa")
    for hit in HIT_RATES:
        r = reducoes(paired_rows(groups, hit), "p95")
        t, b = ic95(r), bca95(r)
        print(
            f"{hit:>6}% {statistics.fmean(r):>6.1f} {statistics.median(r):>8.1f} {iqr(r):>5.1f}  "
            f"{f'[{t[0]:.1f}; {t[1]:.1f}]':<15} [{b[0]:.1f}; {b[1]:.1f}]"
        )

    print("\nCorridas perturbadas: média da redução do p95 (%) e IC de 95 % (t de Student)")
    for hit in HIT_RATES:
        pares = paired_rows(groups, hit)
        for nome, escolha in (
            ("todos os pares", pares),
            ("sem a repetição 11", [p for p in pares if p["A"]["rep"] != "11"]),
            ("sem os lentos", sem_lentas(groups, hit)),
        ):
            r = reducoes(escolha, "p95")
            if len(r) < 2:
                continue
            ic = ic95(r)
            print(
                f"{hit:>6}% {nome:<19} n={len(r):<3} {statistics.fmean(r):>5.1f}  "
                f"[{ic[0]:.1f}; {ic[1]:.1f}]"
            )


if __name__ == "__main__":
    main()
