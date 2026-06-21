# Roteiro — Testes de Carga Automatizados com k6

**Tema:** Testes de Carga Automatizados com k6
**Duração estimada:** 12–14 minutos
**Formato:** Screen share + narração

---

## BLOCO 1 — INTRODUÇÃO (1 min 30 s)

**[Tela: slides ou fundo limpo com título]**

> "Imagina o seguinte cenário: sua equipe lança uma feature nova, os testes unitários passam, o QA aprova em staging — e na segunda-feira de manhã, quando o tráfego real bate, a API trava. Latência de 30 segundos, timeout em cascata, cliente ligando.
>
> Esse é o tipo de problema que um **teste de carga** teria capturado antes do deploy.
>
> Neste vídeo vamos mostrar como configurar um teste de carga do zero usando o **k6** — uma ferramenta open-source escrita em Go, onde os scripts são em JavaScript. Vamos usar uma API FastAPI real, demonstrar o problema acontecendo em produção simulada e depois validar a solução com métricas concretas."

**[Slide rápido: o que o k6 resolve]**

> "O k6 permite simular centenas de usuários simultâneos e, o mais importante, definir **Thresholds** — critérios de aprovação ou reprovação automáticos. Se o p95 de latência passar de 2 segundos, o teste falha com exit code de erro. Isso transforma o teste de carga em um quality gate que pode travar um pipeline de CI."

---

## BLOCO 2 — O PROBLEMA (1 min 30 s)

**[Tela: editor com `app/v1.py` aberto]**

> "Aqui está nossa API — ela retorna um relatório de receita por serviço para estabelecimentos de salão de beleza. O banco tem 200 mil agendamentos em SQLite.
>
> O problema está nessas duas linhas:"

**[Destaca no código:]**
```python
conn = sqlite3.connect(DB_PATH)   # sqlite3 síncrono — bloqueia o event loop
rows = cursor.fetchall()          # bloqueia novamente
```

> "FastAPI roda sobre asyncio — um event loop. Quando você faz I/O síncrono dentro de um handler `async`, você **congela o loop inteiro**. Nenhuma outra requisição consegue ser processada enquanto essa query roda. Com um usuário, não aparece. Com quinhentos usuários simultâneos, a fila explode."

**[Tela: dois terminais lado a lado — API rodando na v1, k6 na outra]**

> "Vou subir a versão problemática e rodar nosso teste de carga:"

```bash
uv run uvicorn app.v1:app --port 8000
```
```bash
k6 run k6/load.js
```

**[Mostra o output do k6 com latência explodindo, thresholds falhando]**

> "Olha o p95 passando de 2 segundos logo nos primeiros 15 segundos de ramp-up. Os thresholds falharam. Isso é exatamente o que não queremos em produção."

---

## BLOCO 3 — PASSO A PASSO (8 min)

### 3.1 — Estrutura do projeto (30 s)

**[Tela: explorador de arquivos mostrando `k6/`]**

> "A pasta `k6/` tem dois arquivos: `load.js`, que é o script do teste, e `helpers.js`, com funções utilitárias compartilhadas. Vamos começar pelo helpers."

### 3.2 — O arquivo de helpers (1 min 30 s)

**[Tela: `k6/helpers.js` aberto]**

> "O `helpers.js` centraliza tudo que o script de teste precisa para gerar requisições realistas."

**[Aponta para `randomEstablishment` e `randomDateRange`:]**
```js
export function randomEstablishment() {
  return Math.floor(Math.random() * 5) + 1;
}

export function randomDateRange() {
  const startMonth = Math.floor(Math.random() * 9) + 1;
  const endMonth = startMonth + Math.floor(Math.random() * 3) + 1;
  // ...
}
```

> "Cada VU sorteia um estabelecimento diferente e um intervalo de datas aleatório. Isso é importante — se todos pedissem o mesmo dado, o banco cachearia o resultado e o teste não refletiria o comportamento real."

**[Aponta para `checkResponse`:]**
```js
export function checkResponse(res) {
  return check(res, {
    'status 200': (r) => r.status === 200,
    'total_revenue_brl presente': (r) => {
      const body = JSON.parse(r.body);
      return typeof body.total_revenue_brl === 'number';
    },
    'by_service é array': (r) => {
      const body = JSON.parse(r.body);
      return Array.isArray(body.by_service);
    },
  });
}
```

> "O `checkResponse` vai além de verificar o status HTTP. Ele valida a estrutura do JSON retornado — se `total_revenue_brl` existe e é número, se `by_service` é um array. Isso detecta respostas corrompidas que teriam status 200 mas conteúdo errado."

### 3.3 — Anatomia do script de carga (3 min)

**[Tela: `k6/load.js` aberto]**

> "Agora o script principal. Vou percorrer cada parte."

**[Aponta para a métrica customizada:]**
```js
import { Trend } from 'k6/metrics';

const revenueRequestDuration = new Trend('revenue_request_duration', true);
```

> "Aqui criamos uma métrica customizada do tipo `Trend`. O k6 já coleta `http_req_duration` automaticamente, mas ela agrupa todas as rotas da aplicação. Como temos só um endpoint, a diferença aqui é conceitual — em sistemas com múltiplas rotas, você usaria esse padrão para medir cada rota separadamente. O segundo argumento `true` faz o k6 reportar a métrica em milissegundos."

**[Aponta para `options`:]**
```js
export const options = {
  stages: [
    { duration: '15s', target: 500 },  // ramp-up
    { duration: '30s', target: 500 },  // carga sustentada
    { duration: '15s', target: 0   },  // ramp-down
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<2000', 'p(99)<4000'],
    revenue_request_duration: ['p(95)<2000'],
  },
};
```

> "Os `stages` definem o perfil de carga: 15 segundos subindo até 500 usuários virtuais, 30 segundos sustentando essa carga, e 15 segundos descendo. No total, 1 minuto de teste com pico de 500 VUs simultâneos.
>
> Os `thresholds` são os critérios de qualidade:
> - menos de 1% das requisições podem falhar
> - 95% das respostas devem chegar em menos de 2 segundos
> - 99% em menos de 4 segundos
> - e a mesma regra de p95 aplicada à nossa métrica customizada
>
> Se qualquer um desses quebrar, o k6 encerra com exit code 99 — o que faz um pipeline de CI falhar automaticamente."

**[Aponta para a função default:]**
```js
export default function () {
  const estab = randomEstablishment();
  const dates = randomDateRange();
  const url = buildUrl(estab, dates);

  const res = http.get(url);
  checkResponse(res);
  revenueRequestDuration.add(res.timings.duration);

  sleep(0.5);
}
```

> "Essa função roda em cada iteração de cada VU. Geramos os parâmetros, fazemos a requisição, validamos a resposta e alimentamos a métrica customizada com o tempo de resposta. O `sleep(0.5)` simula meio segundo entre ações — sem ele, cada VU dispararia requisições sem pausa, gerando carga irrealista."

### 3.4 — A correção: `app/v2.py` (2 min)

**[Tela: `app/v2.py` com diff visual ou comparação lado a lado]**

> "Agora a solução. Três mudanças em `v2.py`:"

**Mudança 1 — `aiosqlite` no lugar de `sqlite3`:**
```python
async with aiosqlite.connect(DB_PATH) as conn:
    async with conn.execute(...) as cursor:
        rows = await cursor.fetchall()  # não bloqueia o event loop
```

> "O `aiosqlite` executa a query em uma thread separada e devolve o controle ao event loop enquanto espera. O `await` é o que permite isso — outras requisições continuam sendo processadas em paralelo."

**Mudança 2 — WAL mode:**
```python
await conn.execute("PRAGMA journal_mode=WAL")
```

> "Write-Ahead Logging permite leituras simultâneas sem bloquear escritas. No modo padrão do SQLite, uma escrita trava todas as leituras."

**Mudança 3 — Semáforo:**
```python
MAX_DB_CONNECTIONS = (os.cpu_count() or 4) * 2
_db_semaphore = asyncio.Semaphore(MAX_DB_CONNECTIONS)

async with _db_semaphore:
    async with aiosqlite.connect(DB_PATH) as conn:
        ...
```

> "Sem limite, um pico de 500 requisições simultâneas abriria 500 conexões ao SQLite ao mesmo tempo. O semáforo garante que no máximo `N` conexões existam ao mesmo tempo — as demais aguardam na fila assíncrona, sem bloquear o event loop."

---

## BLOCO 4 — VALIDAÇÃO (2 min)

**[Tela: dois terminais — API v2 rodando, k6 pronto]**

> "Hora da verdade. Subindo a v2:"

```bash
uv run uvicorn app.v2:app --port 8000
```

```bash
k6 run k6/load.js
```

**[Mostra output do k6 — thresholds passando, latência sob controle]**

> "Olha a diferença. Na v1 o p95 já estourava durante o ramp-up. Na v2, com 500 VUs sustentados por 30 segundos, o p95 fica abaixo de 2 segundos e o p99 abaixo de 4. Todos os thresholds verdes.
>
> E repara no sumário das checks — status 200, `total_revenue_brl` presente, `by_service` como array — 100% de aprovação em todas as validações."

**[Slide final de resumo]**

> "Resumindo o que aprendemos:
> - **Testes de carga** revelam problemas que testes unitários não capturam — comportamento sob concorrência real
> - **Stages** permitem simular perfis de carga realistas: subida gradual, sustentação e descida
> - **Thresholds** transformam o k6 de ferramenta de observação em quality gate automatizável no CI
> - **Métricas customizadas** com `Trend` dão visibilidade granular por endpoint em sistemas maiores
> - O problema de I/O síncrono em APIs assíncronas é invisível com 1 usuário e catastrófico com 500
>
> O repositório está no link da descrição. Qualquer dúvida, nos comentários."

---

## Notas de Produção

| Trecho | O que cortar na edição |
|---|---|
| `seed_database()` (1ª execução) | Cortar — leva ~10s, mostrar apenas o resultado |
| `uv sync` / instalação do k6 | Cortar — mostrar só o comando, não o download |
| Output do load na v1 | Mostrar só o sumário final com thresholds falhando |
| Output do load na v2 | Mostrar o sumário final com thresholds passando |

**Dica de áudio:** falar devagar ao percorrer o código — a tendência é acelerar o ritmo nas partes técnicas, que são justamente as mais importantes para o espectador acompanhar.
