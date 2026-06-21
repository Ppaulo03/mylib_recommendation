# Sistema de Recomendação de Mídias

Backend para ingestão, indexação e recomendação de mídias (filmes, séries, anime, manga, jogos) usando embeddings vetoriais multimodais e busca por similaridade semântica.

## Arquitetura

```
┌─────────────────────────────────────────────────────────────┐
│                        API (FastAPI)                        │
│              /search    /recommendation                     │
└────────────────────────────┬────────────────────────────────┘
                             │
                    ┌────────┴────────┐
                    │                 │
               PostgreSQL          Qdrant
               (metadados)        (vetores)

┌─────────────────────────────────────────────────────────────┐
│                    Pipeline de Ingestão                     │
│                                                             │
│  Fontes: TMDB → filmes/séries                               │
│          MAL  → anime/manga                                 │
│          IGDB → jogos                                       │
│                                                             │
│  Etapas: Ingestão → Tradução (sinopse) → Indexação vetorial │
└─────────────────────────────────────────────────────────────┘
```

### Pacotes

| Pacote | Caminho | Descrição |
|---|---|---|
| `api` | `apps/api/` | API de recomendação e busca (FastAPI) |
| `worker-ingest` | `services/worker-ingest/` | Ingestão de dados de APIs externas |
| `worker-translate` | `services/worker-translate/` | Tradução de sinopses via LibreTranslate |
| `worker-all` | `services/worker-all/` | Worker combinado (ingestão + tradução via RabbitMQ) |
| `worker-scheduler` | `services/worker-scheduler/` | Agendador cron que dispara jobs de ingestão |
| `shared` | `libs/shared/` | Modelos de domínio, schemas, conexão DB, migrations |
| `infrastructure` | `libs/infrastructure/` | Adapters: Qdrant, Redis, RabbitMQ, clientes HTTP |
| `workers-shared` | `libs/workers-shared/` | Classes base e configuração de broker para workers |

---

## Pré-requisitos

- Python 3.13+
- Gerenciador de pacotes [uv](https://docs.astral.sh/uv/)
- Docker

---

## Configuração

### 1. Subir a infraestrutura

```bash
docker compose up -d
```

Isso sobe PostgreSQL, Qdrant, RabbitMQ, Redis e LibreTranslate. O painel do RabbitMQ fica disponível em `http://localhost:15672` (guest/guest).

### 2. Instalar dependências

```bash
uv sync --all-packages
```

### 3. Configurar o ambiente

```bash
cp .env.example .env
```

Edite o `.env` e preencha as chaves das APIs externas (TMDB, MAL, IGDB). As demais variáveis já têm valores padrão compatíveis com o `docker-compose.yml`.

### 4. Executar as migrations

```bash
cd libs/shared && uv run alembic upgrade head
```

---

## Executando

### API

```bash
uv run --package api python -m api.app
```

Disponível em `http://localhost:8000`. Documentação interativa em `http://localhost:8000/docs`.

### Ingestão

A forma mais direta de popular o banco — roda localmente sem precisar de RabbitMQ:

```bash
# Todas as fontes em paralelo — histórico completo
uv run --package worker-ingest python -m worker_ingest

# Apenas janela ativa (~últimos 2 anos) — muito mais rápido
uv run --package worker-ingest python -m worker_ingest all --active-only

# Fonte específica
uv run --package worker-ingest python -m worker_ingest tmdb-movie
uv run --package worker-ingest python -m worker_ingest tmdb-series
uv run --package worker-ingest python -m worker_ingest igdb
uv run --package worker-ingest python -m worker_ingest mal-anime
uv run --package worker-ingest python -m worker_ingest mal-manga

# Etapas individuais pós-ingestão
uv run --package worker-ingest python -m worker_ingest translate   # traduz sinopses pendentes
uv run --package worker-ingest python -m worker_ingest popularity  # recalcula scores
uv run --package worker-ingest python -m worker_ingest vector      # indexa no Qdrant
```

O action `all` já executa o fluxo completo na ordem certa: ingestão → popularidade → tradução → vetores. Para popular o sistema do zero:

```bash
uv run --package worker-ingest python -m worker_ingest all --active-only
```

### Worker contínuo (via RabbitMQ)

Modo para produção — fica escutando as filas e processa jobs publicados pelo Scheduler ou manualmente.

```bash
uv run --package worker-all python -m worker_all.orchestrator.main
```

### Scheduler (opcional)

Publica mensagens de disparo na fila em um agendamento cron (padrão: semanal). Requer o Worker contínuo rodando.

```bash
uv run --package worker-scheduler python -m worker_scheduler.main
```

---

## Endpoints da API

### `GET /search`

Busca full-text e trigrama em todas as mídias.

| Parâmetro | Tipo | Padrão | Descrição |
|---|---|---|---|
| `q` | string | obrigatório | Termo de busca |
| `category` | string | — | Filtro: `movie`, `series`, `anime`, `manga`, `game` |
| `limit` | int | 20 | Máximo de resultados |
| `offset` | int | 0 | Offset para paginação |

```bash
curl "http://localhost:8000/search?q=attack+on+titan&category=anime"
```

### `GET /search/{media_id}`

Busca uma mídia específica pelo UUID.

```bash
curl "http://localhost:8000/search/3fa85f64-5717-4562-b3fc-2c963f66afa6"
```

---

### `GET /recommendation`

Gera recomendações a partir de uma ou mais mídias semente. Calcula a média dos embeddings vetoriais das sementes e retorna as mídias mais similares, excluindo as próprias sementes.

| Parâmetro | Tipo | Padrão | Descrição |
|---|---|---|---|
| `seed_ids` | UUID[] | obrigatório | IDs das mídias semente (repetível) |
| `category` | string | — | Restringe resultados a um tipo de mídia |
| `limit` | int | 20 (máx 100) | Resultados por categoria |

```bash
# Semente única
curl "http://localhost:8000/recommendation?seed_ids=3fa85f64-5717-4562-b3fc-2c963f66afa6"

# Múltiplas sementes (simula perfil de gosto)
curl "http://localhost:8000/recommendation?seed_ids=<id1>&seed_ids=<id2>&seed_ids=<id3>"

# Filtrar por categoria
curl "http://localhost:8000/recommendation?seed_ids=<id>&category=anime&limit=10"
```

**Resposta com `category`:** `items` é uma lista.

```json
{
  "seed_media_id": "3fa85f64-...",
  "items": [
    {
      "media_id": "...",
      "title_primary": "Fullmetal Alchemist: Brotherhood",
      "media_type": "anime",
      "image_url": "https://...",
      "score": 0.943
    }
  ]
}
```

**Resposta sem `category`:** `items` é um dicionário indexado por tipo de mídia.

```json
{
  "seed_media_id": null,
  "items": {
    "anime": [...],
    "manga": [...],
    "movie": [...]
  }
}
```

---

## Banco de Dados

Gerenciado com [Alembic](https://alembic.sqlalchemy.org/). Migrations em `libs/shared/shared/migrations/versions/`.

```bash
# Aplicar migrations pendentes
cd libs/shared && uv run alembic upgrade head

# Criar nova migration
cd libs/shared && uv run alembic revision --autogenerate -m "descricao"

# Reverter uma migration
cd libs/shared && uv run alembic downgrade -1
```

### Schema

| Tabela | Descrição |
|---|---|
| `medias` | Metadados da mídia: título, sinopse, notas, imagem, IDs externos |
| `genres` | Taxonomia de gêneros com escopo global/específico por tipo de mídia |
| `genre_mappings` | Mapeamento de gêneros específicos para macro-gêneros globais |
| `media_genres` | Relação N:N entre mídias e gêneros |
| `user_interactions` | Interações de usuário (status, nota, progresso) — usadas no cálculo de popularidade |

---

## Desenvolvimento

```bash
# Lint e formatação
uv run ruff check --fix && uv run ruff format

# Verificação de tipos
uv run pyright
```
