# Como o projeto funciona

Este documento explica, de ponta a ponta, como o projeto transforma resultados da Premier League
em probabilidades de vitória do mandante, empate e vitória do visitante. O foco está nas
previsões: quais dados entram no modelo, como os modelos calculam as probabilidades e como se
avalia se elas são boas.

> Projeto de estudo e portfólio. Não é recomendação de aposta.

## 1. Visão geral

```
football-data.co.uk ──► bronze ──► silver ──► Elo ──► gold (dbt) ──► treino ──► previsão ──► site
  (CSV por temporada)    (CSV)    (PySpark)  (pandas)  (features)    (2 modelos)  (H/D/A)    (React)
```

| Etapa | Comando | Código | Resultado |
|---|---|---|---|
| Ingestão | `fp ingest` | [football_data.py](../src/fp/ingestion/football_data.py) | `data/lake/bronze/`: CSVs originais + manifesto (sha256) |
| Qualidade | `fp check` | [checks.py](../src/fp/quality/checks.py) | Falha se faltarem colunas ou se os dados estiverem desatualizados (>16 dias) |
| Silver | `fp silver` | [bronze_to_silver.py](../src/fp/spark/bronze_to_silver.py) | `data/lake/silver/matches`: parquet tipado, sem duplicatas, por temporada |
| Elo | `fp elo` | [elo.py](../src/fp/ml/elo.py) | Rating de cada time antes de cada jogo |
| Gold | `dbt build` | [dbt/models/](../dbt/models/) | `fct_match_features` (jogos disputados) e `fct_fixture_features` (próximos jogos) |
| Treino | `fp train` | [train.py](../src/fp/ml/train.py) | `data/ml/models/models.joblib` + `data/ml/metrics/latest.json` |
| Previsão | `fp predict` | [predict.py](../src/fp/ml/predict.py) | `data/ml/predictions/latest.csv` |
| Site | `fp export-frontend` | [export_frontend.py](../src/fp/export_frontend.py) | `frontend/public/data/predictions.json` |

No Docker, o Airflow executa essas etapas nessa ordem: a DAG `premier_league_weekly` roda toda
terça-feira às 06:00 UTC, depois da rodada do fim de semana. A exportação para o site não faz
parte da DAG e é executada à parte.

## 2. Ordem de chamada dos arquivos

### 2.1 Ponto de entrada

Toda etapa Python começa em [src/fp/cli.py](../src/fp/cli.py). O comando `fp <etapa>` (ou
`python -m fp.cli <etapa>`) lê o argumento e importa **só** o módulo daquela etapa. Por isso o
PySpark só é carregado em `fp silver`.

No Airflow, as DAGs em [dags/](../dags/) chamam esses mesmos comandos com `BashOperator`, nesta
sequência ([premier_league_weekly.py](../dags/premier_league_weekly.py)):

```
ingest_current_season >> quality_checks >> spark_bronze_to_silver >> compute_elo
    >> dbt_build >> train_and_evaluate >> predict_next_round
```

[premier_league_backfill.py](../dags/premier_league_backfill.py) faz o mesmo para todas as
temporadas, uma única vez.

### 2.2 Cadeia completa, etapa por etapa

Todos os módulos usam [src/fp/config.py](../src/fp/config.py) para ler
[config/settings.yml](../config/settings.yml) (`load_settings`), descobrir as pastas do lake
(`get_paths`) e calcular códigos de temporada (`season_code`, `current_season_start_year`).

```
1. fp ingest
   cli.py
   └─ ingestion/football_data.py
        seasons_to_ingest()      → quais temporadas baixar (atual ou todas)
        ingest_results()         → _download() + _write_if_changed()
                                   grava bronze/results/season=XXXX/E0.csv
        ingest_fixtures()        → grava bronze/fixtures/fixtures.csv

2. fp check
   cli.py
   └─ quality/checks.py
        check_schema()           → colunas obrigatórias (settings.yml › quality)
        check_freshness()        → último jogo tem no máximo 16 dias

3. fp silver
   cli.py
   └─ spark/bronze_to_silver.py   run()
        ├─ spark/session.py       get_spark()  → SparkSession local
        ├─ build_matches()        _read_csv → _select_typed → _parse_date
        │                         → _attach_teams (_team_map: config/team_name_map.csv)
        │                         → match_id (sha2) → remove duplicatas
        │                         grava silver/matches/season=XXXX/
        └─ build_fixtures()       filtra Div = E0, grava silver/fixtures/

4. fp elo
   cli.py
   └─ ml/elo.py   run()
        lê silver/matches  → compute_elo()
        grava silver/elo_match/ e silver/elo_current/

5. dbt build   (pasta dbt/, usa dbt/profiles.yml e dbt/dbt_project.yml)
   staging/        stg_matches, stg_fixtures, stg_elo_match, stg_elo_current, stg_teams
                   (leem o silver com a macro read_lake de macros/lake.sql)
   intermediate/   int_team_matches        ← stg_matches (uma linha por time por jogo)
                   int_team_rolling_form   ← int_team_matches (forma ANTES de cada jogo)
                   int_team_current_form   ← int_team_matches (forma após o último jogo)
   marts/          fct_match_features      ← stg_matches + int_team_rolling_form + stg_elo_match
                   fct_fixture_features    ← stg_fixtures + int_team_current_form + stg_elo_current
                   (macros/form_features.sql gera as colunas f_; gravadas em data/lake/gold/)

6. fp train
   cli.py
   └─ ml/train.py   run()
        load_training_data()      → gold/fct_match_features.parquet
        ml/models.py              feature_columns(), PoissonOutcomeModel, LightGBMOutcomeModel
        ml/metrics.py             evaluate(), implied_probabilities()
        grava data/ml/models/models.joblib e data/ml/metrics/latest.json

7. fp predict
   cli.py
   └─ ml/predict.py   run()
        lê gold/fct_fixture_features.parquet + models.joblib
        ml/metrics.py             implied_probabilities() (odds da Bet365)
        grava data/ml/predictions/latest.csv

8. fp export-frontend
   cli.py
   └─ export_frontend.py   run()
        ml/train.py               load_training_data()
        ml/models.py              treina um modelo por temporada (backtest)
        models.joblib             previsões dos próximos jogos
        load_rounds()             número da rodada (openfootball, cache em bronze/rounds/)
        grava frontend/public/data/predictions.json

9. Site (frontend/)
   index.html → src/main.tsx → src/App.tsx
        App.tsx       fetch("/data/predictions.json"), escolhe temporada/rodada/modelo
        ├─ src/data.ts        tipos, rodada padrão, contagem de acertos, formatação
        ├─ src/SeasonChart.tsx  gráfico de acertos por rodada
        └─ src/MatchRow.tsx     uma linha por jogo (probabilidades, placar, Bet365)
```

## 3. Os dados

**Fonte:** [football-data.co.uk](https://www.football-data.co.uk/), com um CSV por temporada
da Premier League (código `E0`) desde 2014/15. Cada linha é um jogo com:

- placar final e do intervalo;
- estatísticas: finalizações, finalizações no gol, escanteios, faltas, cartões;
- odds da Bet365, usadas **só para comparação** e nunca como entrada do modelo.

Os próximos jogos vêm do `fixtures.csv` do mesmo site, que mistura várias ligas. O Spark filtra
só a Premier League. O número da rodada não existe nessa fonte e vem do
[openfootball](https://github.com/openfootball/football.json), cruzado por temporada + mandante
+ visitante.

**Bronze → silver (PySpark):** as colunas mudam entre temporadas, por isso cada arquivo é lido
separadamente e as temporadas são unidas com `unionByName`. Em seguida, o Spark:

- converte as datas (há dois formatos);
- renomeia as colunas para `snake_case`;
- troca os nomes dos times por ids padronizados ([config/team_name_map.csv](../config/team_name_map.csv)).
  Um nome desconhecido faz a etapa falhar.
- cria um `match_id` determinístico e remove duplicatas.

## 4. As features: o que o modelo "sabe" antes do jogo

A regra principal é **não usar nada que só se sabe depois do apito inicial**. Todas as
features descrevem os times *antes* do jogo. O modelo usa todas as colunas cujo nome começa
com `f_`, que são 65 ao todo.

### 4.1 Elo

O Elo é um rating de força que sobe quando o time vence e cai quando perde. Quanto mais
inesperado o resultado, maior a mudança. É calculado jogo a jogo, em ordem cronológica, em
[elo.py](../src/fp/ml/elo.py), com estes parâmetros ([config/settings.yml](../config/settings.yml)):

| Parâmetro | Valor | Significado |
|---|---|---|
| `initial_rating` | 1500 | Rating inicial |
| `k_factor` | 20 | Quanto um jogo pode mexer no rating |
| `home_advantage` | 60 | Pontos extras para o mandante no cálculo da expectativa |
| `season_regression` | 0.33 | Entre temporadas, cada rating se aproxima 1/3 da média |

Fórmulas:

```
esperado_mandante = 1 / (1 + 10 ^ ((elo_visitante − (elo_mandante + 60)) / 400))
variação          = K × multiplicador_gols × (resultado_real − esperado_mandante)
```

- `resultado_real` vale 1 para vitória do mandante, 0,5 para empate e 0 para derrota.
- O multiplicador vale 1 com 1 gol de diferença, 1,5 com 2 gols e `(11 + diferença) / 8` a
  partir de 3 gols, então um 4 a 0 pesa mais do que um 1 a 0.
- Os times promovidos começam com a média dos ratings dos rebaixados, o que funciona melhor do
  que começar em 1500.

Features: `f_home_elo`, `f_away_elo`, `f_elo_diff` e `f_elo_home_expected`. Todas usam o
rating **antes** do jogo.

### 4.2 Momento recente

Calculado no dbt ([int_team_rolling_form.sql](../dbt/models/intermediate/int_team_rolling_form.sql)).
Para cada time e cada jogo, calcula-se a média das últimas **5** e das últimas **10** partidas,
sem contar o jogo atual, destas métricas:

> gols marcados/sofridos, finalizações feitas/sofridas, finalizações no gol feitas/sofridas,
> escanteios a favor/contra, faltas cometidas/sofridas, cartões amarelos, vermelhos e pontos.

O resultado são colunas como `f_home_goals_for_l5` ou `f_away_points_l10`. Somam-se a elas:

- `f_{home,away}_venue_points_l5`: pontos por jogo nos últimos 5 jogos em casa (para o
  mandante) ou fora (para o visitante);
- `f_{home,away}_days_rest`: dias desde o último jogo, com teto de 30 para as férias de meio de
  ano não distorcerem;
- `f_{home,away}_prior_matches`: quantos jogos o time já tem no histórico;
- `f_diff_points_l5`, `f_diff_goal_diff_l5` e `f_diff_shots_on_target_l5`: diferenças entre
  mandante e visitante.

As janelas e as métricas ficam em [dbt/dbt_project.yml](../dbt/dbt_project.yml)
(`form_windows` e `form_metrics`). Adicionar uma métrica lá cria a feature automaticamente.

### 4.3 Jogos passados e próximos jogos

| Tabela gold | Para quê | Como o momento é medido |
|---|---|---|
| `fct_match_features` | Treino e avaliação | A janela termina **no jogo anterior** a cada partida |
| `fct_fixture_features` | Prever a próxima rodada | A janela termina **no último jogo disputado** de cada time, e usa-se o Elo atual |

As duas tabelas usam a mesma definição, então "o momento antes do próximo jogo" é calculado
exatamente como "o momento antes de um jogo passado". O dicionário completo das colunas está em
[data_dictionary.md](data_dictionary.md).

## 5. Os modelos

Os dois modelos ficam em [models.py](../src/fp/ml/models.py) e retornam três probabilidades na
ordem **[mandante, empate, visitante]**.

### 5.1 Poisson: prevê gols e deduz o resultado

Duas regressões de Poisson (`sklearn.PoissonRegressor`, com imputação pela mediana e
padronização): uma prevê os **gols esperados do mandante** (λ_mandante), a outra os **gols
esperados do visitante** (λ_visitante).

Supondo que os gols de cada time seguem uma distribuição de Poisson independente, a
probabilidade de cada placar exato é:

```
P(mandante = i, visitante = j) = Poisson(i; λ_mandante) × Poisson(j; λ_visitante)    i, j = 0 … 10
```

Somando a matriz, obtêm-se os três resultados possíveis:

- **vitória do mandante** = soma das células com i > j (abaixo da diagonal);
- **empate** = soma da diagonal (i = j);
- **vitória do visitante** = soma das células com i < j (acima da diagonal).

**Exemplo** com λ_mandante = 1,6 e λ_visitante = 1,1:

| mandante \ visitante | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| **0** | 6,7% | 7,4% | 4,1% | 1,5% |
| **1** | 10,8% | **11,8%** | 6,5% | 2,4% |
| **2** | 8,6% | 9,5% | 5,2% | 1,9% |
| **3** | 4,6% | 5,0% | 2,8% | 1,0% |

Somando a matriz completa (até 10 gols): **mandante 49,0% · empate 24,9% · visitante 26,2%**.
O placar exato mais provável é 1 a 1, mesmo com o mandante favorito.

### 5.2 LightGBM: classifica o resultado diretamente

Um classificador de *gradient boosting* com três classes (H/D/A), treinado com as mesmas 65
features: 300 árvores, `learning_rate` 0,03 e 15 folhas. Lida sozinho com valores ausentes e
capta relações não lineares que a regressão de Poisson não enxerga.

### 5.3 Ensemble

A previsão principal, que o site mostra por padrão (opção "Média"), é a **média simples** dos
dois modelos:

```
P_ensemble = (P_poisson + P_lightgbm) / 2
```

- O **palpite** é o resultado com maior probabilidade.
- O **placar previsto** é o placar exato mais provável *dentro* do resultado escolhido, tirado
  da matriz de Poisson. Por isso, se o palpite é vitória do mandante, o placar mostrado é sempre
  uma vitória do mandante (por exemplo 2 a 1), mesmo que o 1 a 1 seja a célula mais provável da
  matriz.

## 6. Treino e avaliação

### 6.1 Divisão temporal

No futebol não dá para embaralhar os jogos aleatoriamente: isso deixaria o modelo "ver o
futuro". Por isso, [train.py](../src/fp/ml/train.py) faz assim:

1. Descarta a **primeira temporada (2014/15)**. Ela serve só para o Elo e o momento ganharem
   histórico (*burn-in*).
2. **Treina** com todas as temporadas anteriores à temporada de teste.
3. **Testa** na última temporada encerrada (hoje 2025/26, com 380 jogos).
4. Depois treina de novo com **todos** os jogos já encerrados e salva esses modelos, que são os
   usados para prever a próxima rodada.

### 6.2 Métricas

As probabilidades são avaliadas pela qualidade, não só pelo acerto. Nas três primeiras
métricas, quanto menor o valor, melhor.

| Métrica | O que mede |
|---|---|
| **Log loss** | Penaliza muito dar pouca probabilidade ao que aconteceu |
| **Brier** | Erro quadrático entre as probabilidades e o resultado (0/1) |
| **RPS** (Ranked Probability Score) | Como o Brier, mas trata H > D > A como ordenados: errar "mandante" por um empate é menos grave do que por uma vitória do visitante. É a métrica padrão no futebol |
| **Accuracy** | % de jogos em que o resultado mais provável aconteceu |

Há duas referências de comparação:

- **Bet365**: as odds convertidas em probabilidades (`1/odd`) e normalizadas para tirar a
  margem da casa de apostas. É o adversário a ser batido.
- **Frequências base**: prever sempre a proporção histórica de mandante/empate/visitante. É o
  mínimo aceitável.

Resultados na temporada de teste 2025/26 (`data/ml/metrics/latest.json`):

| | Log loss | Brier | RPS | Accuracy |
|---|---|---|---|---|
| Poisson | 1,027 | 0,617 | 0,209 | 48,4% |
| LightGBM | 1,082 | 0,652 | 0,222 | 46,3% |
| Ensemble | 1,045 | 0,629 | 0,214 | 47,6% |
| **Bet365** | **1,019** | **0,612** | **0,206** | **49,0%** |
| Frequências base | 1,084 | 0,656 | 0,228 | 42,6% |

**Leitura:** todos os modelos superam com folga a referência base. O Poisson fica muito perto
da Bet365, mas nenhum a supera. Isso é esperado: as odds incorporam informações que o modelo
não tem, como lesões, escalações e o próprio mercado. O LightGBM é o mais fraco sozinho,
provavelmente porque há poucos jogos (≈3800) para tantas features.

## 7. Backtest walk-forward (o que o site mostra para temporadas passadas)

Para o histórico do site, [export_frontend.py](../src/fp/export_frontend.py) não usa o modelo
final, porque ele já viu todos os resultados. Para **cada** temporada, treina um modelo novo
**só com as temporadas anteriores** e só então prevê aquela temporada. Assim, nenhuma previsão
exibida viu o próprio resultado.

Acerto do ensemble por temporada, comparado com a Bet365 nos mesmos jogos:

| Temporada | Jogos de treino | Jogos | Ensemble | Bet365 |
|---|---|---|---|---|
| 2016/17 | 380 | 380 | 51,8% | 61,1% |
| 2017/18 | 760 | 380 | 54,2% | 55,3% |
| 2018/19 | 1140 | 380 | 55,8% | 58,7% |
| 2019/20 | 1520 | 380 | 52,1% | 52,9% |
| 2020/21 | 1900 | 380 | 50,8% | 51,8% |
| 2021/22 | 2280 | 380 | 50,8% | 58,2% |
| 2022/23 | 2660 | 380 | 53,4% | 55,8% |
| 2023/24 | 3040 | 380 | 59,5% | 59,7% |
| 2024/25 | 3420 | 380 | 51,3% | 53,9% |
| 2025/26 | 3800 | 380 | 47,6% | 48,9% |
| 2026/27 *(em andamento)* | 4180 | 160 | 44,4% | 47,5% |

O primeiro ano tem pouco histórico (380 jogos) e o modelo fica bem atrás. A partir daí, a
diferença para a Bet365 costuma ficar entre 1 e 3 pontos percentuais. A precisão varia muito
de uma temporada para outra, porque algumas são mais previsíveis do que outras: em 2023/24 a
própria Bet365 acertou 59,7%, e em 2025/26 só 48,9%.

## 8. Limitações conhecidas

- **Empates:** o modelo quase nunca escolhe "empate" como palpite (de 1 a 12 vezes por
  temporada nas últimas temporadas). O empate raramente é o resultado mais provável de um jogo,
  mesmo quando tem 25–30% de probabilidade. Em média, o ensemble dá 22,1% de probabilidade ao
  empate e houve 23,6% de empates (desde 2017/18): as probabilidades estão perto da realidade,
  um pouco abaixo, mesmo que o palpite quase nunca seja "empate".
- **Só dados de time:** não entram lesões, escalações, transferências, valor de elenco nem xG
  (está no roadmap do [README](../README.md#roadmap)).
- **Poisson independente:** supõe que os gols de um time não dependem dos do outro, o que tende
  a subestimar um pouco empates como 0 a 0 e 1 a 1.
- **Próximos jogos dependem da fonte:** se o `fixtures.csv` ainda não tiver jogos da Premier
  League, o pipeline roda normalmente, mas não gera previsões novas.

## 9. Como atualizar as previsões

Localmente, a partir da raiz do repositório (PowerShell):

```powershell
$env:PYTHONPATH = "src"
# Só no Windows, sem Docker: o Spark precisa de winutils.exe e hadoop.dll em C:\hadoop\bin
$env:HADOOP_HOME = "C:\hadoop"; $env:PATH = "C:\hadoop\bin;$env:PATH"

.venv\Scripts\python -m fp.cli ingest
.venv\Scripts\python -m fp.cli check
.venv\Scripts\python -m fp.cli silver --seasons 2627
.venv\Scripts\python -m fp.cli elo
cd dbt; ..\.venv\Scripts\dbt build --profiles-dir .; cd ..
.venv\Scripts\python -m fp.cli train
.venv\Scripts\python -m fp.cli predict
.venv\Scripts\python -m fp.cli export-frontend
```

### 9.1 Pelo Docker

Com o Docker Desktop aberto, a partir da raiz do repositório:

```powershell
copy .env.example .env        # só na primeira vez
docker compose build          # só na primeira vez ou quando mudar o Dockerfile/requirements
docker compose up -d          # sobe postgres, airflow-init, webserver e scheduler
docker compose ps             # todos "healthy"; o airflow-init termina com "Exited (0)"
```

1. Abra http://localhost:8080 (usuário e senha `airflow`).
2. Ative a DAG `premier_league_weekly` (botão à esquerda do nome) e clique em ▶ para executá-la
   na hora. Depois de ativada, ela também roda sozinha toda terça-feira às 06:00 UTC.
3. Atualize o site rodando a exportação dentro do contêiner:

```powershell
docker compose exec airflow-scheduler fp export-frontend
```

O `docker-compose.yml` compartilha `frontend/public/data` com o contêiner, então o arquivo do
site é atualizado direto no Windows. Para desligar tudo: `docker compose down` (os dados em
`data/` continuam salvos).

### 9.2 O site no Docker

O serviço `frontend` do `docker-compose.yml` serve o site em **http://localhost:3000**. O
[frontend/Dockerfile](../frontend/Dockerfile) tem duas etapas: a primeira (`node:22-alpine`)
roda `npm run build`, e a segunda (`nginx:alpine`, ~100 MB) copia só a pasta `dist/` gerada e
serve os arquivos estáticos.

O `predictions.json` não fica dentro da imagem: a pasta `frontend/public/data` é montada como
volume somente leitura. Por isso, depois de um `fp export-frontend`, basta recarregar a página.

```powershell
docker compose up -d --build frontend    # reconstrói e sobe o site (após mudar o código React)
```

| | `npm run dev` (5173) | Contêiner `frontend` (3000) |
|---|---|---|
| Para quê | Desenvolver o site | Versão publicada |
| Mudança no código React | Aparece na hora | Precisa de `--build` |
| Mudança nos dados | Recarregar a página | Recarregar a página |

### 9.3 Do zero, a partir do GitHub

Para rodar o projeto num computador novo, ou testar a experiência de quem baixa o projeto, é
preciso ter instalados o [Git](https://git-scm.com/) e o
[Docker Desktop](https://www.docker.com/products/docker-desktop/), e o Docker Desktop precisa
estar aberto.

```powershell
git clone https://github.com/tiagomartins03/FootballPrediction.git
cd FootballPrediction
copy .env.example .env
docker compose up -d --build     # a primeira vez leva alguns minutos (imagem do Airflow)
docker compose ps                # tudo "healthy"; o airflow-init termina com "Exited (0)"
```

**O clone vem sem dados.** O `.gitignore` deixa de fora `data/` e `frontend/public/data/`,
porque os dados do football-data.co.uk não devem ser redistribuídos. Por isso, o site em
http://localhost:3000 mostra "Nenhuma previsão encontrada" até o pipeline rodar uma vez:

1. Abra http://localhost:8080 (usuário e senha `airflow`).
2. Ative a DAG **`premier_league_backfill`** e clique em ▶. Ela baixa todas as temporadas desde
   2014/15 e executa o pipeline completo (Spark, Elo, dbt, treino e previsão). Só precisa rodar
   uma vez.
3. Com todas as tarefas verdes, gere o arquivo do site:

   ```powershell
   docker compose exec airflow-scheduler fp export-frontend
   ```

4. Recarregue http://localhost:3000.
5. Ative a DAG **`premier_league_weekly`** para as atualizações de toda terça-feira.

**Cuidados:**

- **Um projeto por vez:** duas cópias do projeto usam as mesmas portas (8080 e 3000). Antes de
  subir uma, rode `docker compose down` na outra. O nome da pasta define o nome do projeto no
  Docker, então pastas diferentes têm contêineres e banco do Airflow separados.
- **Já tem o projeto?** Não precisa clonar de novo: na pasta existente, basta
  `docker compose up -d --build`. Os dados em `data/` são reaproveitados.
- **Para apagar uma cópia de teste:** `docker compose down -v --rmi all` dentro dela e depois
  apague a pasta.

### 9.4 Comandos úteis do Docker

| Comando | O que faz |
|---|---|
| `docker compose up -d` | Liga todos os contêineres em segundo plano |
| `docker compose up -d --build` | Reconstrói as imagens e liga (após mudar Dockerfile, requirements ou o código React) |
| `docker compose ps` | Mostra o status de cada contêiner |
| `docker compose logs -f airflow-scheduler` | Acompanha o log de um serviço (Ctrl+C para sair) |
| `docker compose exec airflow-scheduler bash` | Abre um terminal Linux dentro do contêiner |
| `docker compose down` | Desliga e remove os contêineres (dados em `data/` e banco do Airflow ficam) |
| `docker compose down -v` | Igual, e apaga também o banco do Airflow (histórico das DAGs) |
| `docker system df` | Mostra quanto espaço o Docker está usando |
| `docker system prune -a --volumes` | Apaga tudo o que não está em uso: imagens, cache de build, volumes |

O Docker Desktop guarda tudo num disco virtual
(`%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx`) que nem sempre encolhe depois de uma
limpeza. Para devolver o espaço ao Windows: feche o Docker Desktop e, no PowerShell como
Administrador, rode `wsl --shutdown` e depois
`Optimize-VHD -Path "$env:LOCALAPPDATA\Docker\wsl\disk\docker_data.vhdx" -Mode Full`.
