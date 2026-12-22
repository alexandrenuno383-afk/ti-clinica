# Benchmark de cache-aside num endpoint real da clínica

**Pergunta:** guardar em Redis a resposta de `GET /api/v1/animais/?dono={id}` reduz o p95 da
latência em pelo menos 50 % quando 99 % dos pedidos acertam na cache, e quanto reduz com 80 %?

**Hipótese:** redução de pelo menos 50 % com 99 % de acertos; positiva, mas menor do que 50 %,
com 80 %.

O que se mede é o backend do projeto [clinica](https://github.com/alexandrenuno383-afk/clinica),
com as definições de produção e o código fixado num commit (`bench/obter_clinica.sh`). O
endpoint devolve os animais de um cliente, com o nome do dono, autenticação JWT, papel e
paginação.

| Variante | Endpoint | Queries por pedido |
|---|---|---:|
| A, direta | `GET /api/v1/animais/?dono={id}`, sem alterações | 5 |
| B, cache-aside | `GET /api/v1/animais-cached/?dono={id}` (`estudo/views.py`) | 2 num acerto, 5 numa falha |

A variante B herda a vista da clínica: a autenticação e o papel são verificados sempre, antes
da cache. A pasta `estudo/` só existe neste repositório; a aplicação entregue não muda.

## Preparação

Com Docker Compose, `git` e `curl`:

```sh
bash bench/obter_clinica.sh && docker compose up -d --build && bash bench/prepare.sh
```

`prepare.sh` cria 10 000 clientes sintéticos (IDs 1–10000) com 1 a 5 animais cada, sempre os
mesmos, e confirma que A e B dão a mesma resposta. Os clientes 1–1000 são o conjunto quente;
os restantes usam-se uma só vez por corrida. A cache guarda o JSON durante 300 segundos.

## Corridas

```sh
bash bench/run_all.sh
```

São 120 corridas: 20 repetições de A/B com 0 %, 80 % e 99 % de acertos, a 50 pedidos/s, por
ordem aleatória dentro de cada repetição. **O número de repetições fica decidido antes de
medir**; parar quando o resultado agrada enviesa-o. Cada corrida mede 2 minutos e pode levar
vários na máquina do grupo, por isso o total é de 5 a 14 horas. Pode interromper-se com Ctrl+C e
voltar a lançar: as corridas já registadas são saltadas.

Para experimentar tudo em poucos minutos, sem valor para o artigo:

```sh
RESULTS_DIR=pilot REPS=1 WARMUP_S=5 MEASURE_S=30 bash bench/run_all.sh
```

## Ambiente de medição

A máquina do grupo. As versões do Docker e as imagens são as da primeira versão do estudo;
confirmar antes de publicar as novas medições:

- CPU: AMD Ryzen 5 5500U with Radeon Graphics; 6 núcleos físicos, 2 threads por núcleo.
- CPUs visíveis no WSL (`nproc`): 12.
- RAM visível (`free -h`): 5,5 GiB total.
- Distribuição WSL: Ubuntu 26.04.1 LTS; kernel `6.18.33.2-microsoft-standard-WSL2`.
- Windows: `wsl.exe --version` não ficou acessível neste terminal, por isso a versão do
  Windows não foi confirmada.
- Docker Client e Server: 29.8.1.
- Imagens: PostgreSQL 18.6 (`postgres:18.6`), Redis 8.10.3 (`redis:8.10.3`), k6 2.3.0
  (`grafana/k6:2.3.0`), Python 3.14.10 (base `python:3.14-slim`).
- Pacotes da aplicação: Django 6.1.3, djangorestframework 3.18.3, psycopg 3.3.8,
  django-redis 7.0.0 e Gunicorn 26.2.0. O `requirements.txt` fixa estas versões.
- Análise: Matplotlib 3.11.2, fixado separadamente em `requirements-analysis.txt`.

## Análise

```sh
python3 -m venv .venv-analysis
. .venv-analysis/bin/activate
pip install -r requirements-analysis.txt
cp results-clinica/results.csv data/results-clinica.csv
python3 bench/summarize.py data/results-clinica.csv --summary data/summary-clinica.csv
python3 bench/plot.py data/results-clinica.csv --figures figures/clinica
```

`summarize.py` calcula a redução do p95 em cada par A/B da mesma repetição, a média das
reduções e o intervalo de confiança de 95 % (t de Student). A conclusão sai do intervalo:
**confirmada** se ficar todo dentro da previsão, **rejeitada** se ficar todo fora e
**inconclusiva** se apanhar o limiar.

## Resultados

**As medições do endpoint da clínica ainda não foram feitas.**

### Primeira versão do estudo

Media `GET /api/v1/users/{id}/` numa aplicação à parte, com um `User` genérico e uma só query.
O código está no commit `7d66c64`; os dados continuam em `data/results-final.csv` e `results/`.

| Acerto | Redução média do p95 (n = 5) | IC 95 % |
|---:|---:|---:|
| 0 % | −22,3 % | −23,7 a −21,0 |
| 80 % | −2,3 % | −7,4 a 2,8 |
| 99 % | 46,2 % | 38,5 a 53,8 |

Com 99 % e com 80 % de acertos, o intervalo apanha o limiar da hipótese: o resultado é
**inconclusivo**, e não "hipótese não confirmada" como estava escrito.

## Autores

- Tiago Ribeiro (A22607558)
- Nuno Alexandre (A22607462)
