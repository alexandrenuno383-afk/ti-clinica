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

### Segurança da cache

A cache só é usada nos pedidos de um gestor com `?dono=` e mais nada, porque o que se vê depende do
papel. Os testes enchem-na com um pedido do gestor e confirmam que os outros papéis continuam a
receber só o que podem ver:

```sh
docker compose exec -e LOG_LEVEL=CRITICAL web python manage.py test estudo
```

## Corridas

```sh
bash bench/run_all.sh
```

São 120 corridas: 20 repetições de A/B com 0 %, 80 % e 99 % de acertos, a 50 pedidos/s, por
ordem aleatória dentro de cada repetição. **O número de repetições fica decidido antes de
medir**; parar quando o resultado agrada enviesa-o. Cada corrida mede 2 minutos e pode levar
vários na máquina do grupo, por isso o total demorou
perto de seis horas (cerca de 2,9 minutos por corrida). Pode interromper-se com Ctrl+C e
voltar a lançar: as corridas já registadas são saltadas.

Para experimentar tudo em poucos minutos, sem valor para o artigo:

```sh
RESULTS_DIR=pilot REPS=1 WARMUP_S=5 MEASURE_S=30 bash bench/run_all.sh
```

## Ambiente de medição

A máquina do grupo:

- CPU: AMD Ryzen 5 5500U with Radeon Graphics; 6 núcleos físicos, 2 threads por núcleo.
- CPUs visíveis no WSL (`nproc`): 12.
- RAM visível (`free -h`): 5,5 GiB total.
- Distribuição WSL: Ubuntu 26.04.1 LTS; kernel `6.18.33.2-microsoft-standard-WSL2`.
- Windows: `wsl.exe --version` não ficou acessível neste terminal, por isso a versão do
  Windows não foi confirmada.
- Docker Client e Server: 29.8.1.
- Imagens: `postgres:16`, `redis:7-alpine`, `grafana/k6:2.3.0` e a do backend da clínica
  (`python:3.13-slim`), com 3 processos do Gunicorn.
- Pacotes da clínica, fixados no `uv.lock` dela: Django 5.2.18, djangorestframework 3.18.3,
  psycopg 3.3.6, redis 8.2.1 e Gunicorn 23.0.0.
- Análise: Matplotlib 3.11.2, fixado separadamente em `requirements-analysis.txt`.

## Análise

```sh
python3 -m venv .venv-analysis
. .venv-analysis/bin/activate
pip install -r requirements-analysis.txt
python3 bench/summarize.py data/results-clinica.csv --summary data/summary-clinica.csv
python3 bench/robustness.py data/results-clinica.csv
python3 bench/plot.py data/results-clinica.csv --figures figures/clinica
```

Estes comandos refazem todas as tabelas de resultados e as figuras do artigo. Só o `plot.py`
precisa do Matplotlib. Com os dados do artigo, as reduções médias do p95 têm de dar **−2,2 %**
(0 % de acertos), **6,0 %** (80 %) e **33,2 %** (99 %).
 Para analisar corridas próprias, troca-se
`data/results-clinica.csv` por `results-clinica/results.csv`, e as saídas por outros caminhos
(por exemplo `--summary results-clinica/summary.csv --figures results-clinica/figures`).

| No artigo | Script |
|---|---|
| Latências, reduções com IC e consultas SQL | `summarize.py` |
| Mediana, IQR, bootstrap BCa e corridas perturbadas | `robustness.py` |
| Resultados do rascunho | `summarize.py data/results-final.csv --summary data/summary.csv` |
| Figuras | `plot.py` |

`summarize.py` calcula a redução do p95 em cada par A/B da mesma repetição, a média das
reduções e o intervalo de confiança de 95 % (t de Student). A conclusão sai do intervalo:
**confirmada** se ficar todo dentro da previsão, **rejeitada** se ficar todo fora e
**inconclusiva** se apanhar o limiar.

## Resultados

Medidos a 22/12/2026 na máquina do grupo: 120 corridas de 2 minutos, 20 repetições por condição
(`data/results-clinica.csv`; a saída original do k6 está em `data/corridas-clinica/`). Redução do p95 da variante B em relação à A, por pares da mesma
repetição:

| Acerto | p95 A (mediana) | p95 B (mediana) | Redução média | IC 95 % | Previsão | Veredicto |
|---:|---:|---:|---:|---:|---|---|
| 0 % | 29,6 ms | 31,4 ms | −2,2 % | −8,1 a 3,7 | | |
| 80 % | 29,8 ms | 28,7 ms | 6,0 % | 2,7 a 9,2 | entre 0 e 50 % | confirmada |
| 99 % | 30,8 ms | 20,8 ms | 33,2 % | 30,5 a 35,9 | pelo menos 50 % | **rejeitada** |

**A hipótese é rejeitada:** com 99 % de acertos a cache reduz o p95 em cerca de um terço, e o
intervalo fica todo abaixo dos 50 %. Com 80 % a redução existe, mas é pequena.

- **Porque não chega aos 50 %:** num acerto continuam a correr a autenticação e o papel (2 das 5
  queries) e o resto do ciclo do Django. O estudo não separou o tempo de cada parte.
- **Porque o p95 quase não melhora com 80 %:** 1 em cada 5 pedidos falha a cache, por isso o p95
  cai num pedido que falhou. O p50, que cai num acerto, desce 30,4 % (IC 29,7 a 31,1).
- **Com 0 %** o p50 piora 4,8 % (IC 4,1 a 5,4): é o custo de procurar e gravar na cache. No p95 o
  intervalo apanha o zero.

### Corridas perturbadas

Algumas corridas foram mais lentas do que o normal, com p95 até 53 ms, e uma (`A_h0_r11`) perdeu
6 dos 6001 pedidos. Nenhuma foi retirada dos resultados acima. Os veredictos não dependem delas:

| Acerto | Todas (n = 20) | Sem a repetição 11 (n = 19) | Sem os pares com p95 mais de 10 % acima da mediana |
|---:|---:|---:|---:|
| 0 % | −2,2 (−8,1 a 3,7) | −3,9 (−8,9 a 1,0) | −6,5 (−8,4 a −4,6), n = 15 |
| 80 % | 6,0 (2,7 a 9,2) | 6,2 (2,8 a 9,6) | 3,1 (1,7 a 4,4), n = 16 |
| 99 % | 33,2 (30,5 a 35,9) | 32,3 (30,3 a 34,4) | 31,3 (29,9 a 32,8), n = 17 |

### Limites

Um só portátil, com o cliente e o servidor na mesma máquina; 50 pedidos/s; um endpoint; sem
escritas, por isso não se mediu o custo de invalidar a cache. As percentagens não se generalizam
a outros endpoints.

![Latência p50 e p95 por variante](figures/clinica/fig1_latencia.png)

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

## Artigo

`artigo/artigo.tex`, no modelo de conferência do IEEE (`IEEEtran`), e o PDF gerado. Com o LaTeX
instalado: `cd artigo && pdflatex artigo && pdflatex artigo`.

## Autores

- Tiago Ribeiro (A22607558)
- Nuno Alexandre (A22607462)
