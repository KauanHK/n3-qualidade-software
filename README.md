# N3 — Qualidade de Software: Testes de Carga em API Assíncrona

Trabalho de N3 da disciplina de Qualidade de Software.

## A aplicação

API REST que retorna um relatório de receita por serviço para um estabelecimento em um intervalo de datas.

**Endpoint único:**
```
GET /establishments/{establishment_id}/reports/revenue?start=YYYY-MM-DD&end=YYYY-MM-DD
```

O banco de dados é um SQLite com ~200 mil agendamentos fictícios distribuídos entre 5 estabelecimentos, gerado automaticamente na primeira execução.

---

## Versão 1 (v1) — O problema: I/O bloqueante no event loop

`app/v1.py` usa `sqlite3` (biblioteca síncrona padrão do Python) dentro de um handler `async` do FastAPI.

```python
# v1.py — PROBLEMA: sqlite3 é bloqueante
conn = sqlite3.connect(DB_PATH)   # trava o event loop
rows = cursor.fetchall()          # trava o event loop novamente
```

**Por que isso é um problema?**

FastAPI roda sobre um event loop assíncrono (asyncio). Quando uma corrotina faz I/O bloqueante, ela congela o event loop inteiro — nenhuma outra requisição consegue ser processada enquanto a query estiver rodando. Sob carga concorrente, as requisições se acumulam na fila e a latência dispara, mesmo que o servidor tenha capacidade de CPU ociosa.

---

## Versão 2 (v2) — As melhorias

`app/v2.py` resolve o problema com três mudanças:

### 1. `aiosqlite` em vez de `sqlite3`
Substitui a biblioteca síncrona pela versão assíncrona, que executa as queries em uma thread separada sem bloquear o event loop.

```python
async with aiosqlite.connect(DB_PATH) as conn:
    async with conn.execute(...) as cursor:
        rows = await cursor.fetchall()   # não bloqueia o event loop
```

### 2. WAL mode no SQLite
Ativa o modo *Write-Ahead Logging* na inicialização, que permite leituras concorrentes sem bloqueio de escrita.

```python
await conn.execute("PRAGMA journal_mode=WAL")
```

### 3. Semáforo para limitar conexões simultâneas
Evita que um pico de requisições abra conexões ilimitadas ao banco, protegendo o SQLite de sobrecarga.

```python
MAX_DB_CONNECTIONS = (os.cpu_count() or 4) * 2
_db_semaphore = asyncio.Semaphore(MAX_DB_CONNECTIONS)

async with _db_semaphore:   # no máximo N conexões ao mesmo tempo
    async with aiosqlite.connect(DB_PATH) as conn:
        ...
```

---

## Testes de carga (k6)

Os testes ficam em `k6/` e cobrem quatro cenários diferentes:

| Arquivo | Cenário | VUs máximos | Duração total |
|---|---|---|---|
| `smoke.js` | Fumaça — valida que a API responde corretamente | 1 | 30s |
| `load.js` | Carga normal de produção | 500 | ~1min |
| `stress.js` | Degradação progressiva acima do limite | 200 | 5min |
| `spike.js` | Pico súbito de tráfego | 300 | ~1min30s |

### Pré-requisitos

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- [k6](https://k6.io/docs/get-started/installation/) instalado no sistema

### Instalação

```bash
# Instalar dependências Python
uv sync
```

### Executando a API

**Versão 1 (com problema de I/O bloqueante):**
```bash
uv run uvicorn app.v1:app --port 8000
```

**Versão 2 (corrigida):**
```bash
uv run uvicorn app.v2:app --port 8000
```

> Na primeira execução, o banco de dados `appointments.db` é criado automaticamente com 200 mil registros.

### Executando os testes

Com a API rodando em outro terminal:

```bash
# Teste de fumaça (verificação básica)
k6 run k6/smoke.js

# Teste de carga (cenário de produção)
k6 run k6/load.js

# Teste de stress (degradação progressiva)
k6 run k6/stress.js

# Teste de pico (spike súbito)
k6 run k6/spike.js
```

Para apontar para uma URL diferente:
```bash
BASE_URL=http://localhost:8001 k6 run k6/load.js
```

### Thresholds dos testes

Cada teste define critérios de aprovação/reprovação automáticos:

- **smoke:** zero erros, p95 < 3s
- **load:** erros < 1%, p95 < 2s, p99 < 4s
- **stress:** erros < 5%, p95 < 8s
- **spike:** erros < 10%, p95 < 10s

---

## Estrutura do projeto

```
n3/
├── app/
│   ├── v1.py        # versão com I/O bloqueante (problema)
│   ├── v2.py        # versão assíncrona corrigida
│   ├── schemas.py   # modelos Pydantic
│   └── seed.py      # geração do banco de dados
├── k6/
│   ├── helpers.js   # funções utilitárias compartilhadas
│   ├── smoke.js     # teste de fumaça
│   ├── load.js      # teste de carga
│   ├── stress.js    # teste de stress
│   └── spike.js     # teste de pico
└── pyproject.toml
```
