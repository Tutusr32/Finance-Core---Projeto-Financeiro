# Finance Core

API REST de finanças pessoais construída com FastAPI, SQLAlchemy e MySQL: contas, transações, transações recorrentes automáticas e um dashboard que gera análises e insights no próprio backend.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.138-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-84%20testes-0A9EDC?logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![Ruff](https://img.shields.io/badge/lint-Ruff-D7FF64?logo=ruff&logoColor=black)

[Sobre](#sobre-o-projeto) · [Decisões de engenharia](#decisões-de-engenharia) · [Dashboard](#dashboard-e-insights) · [Arquitetura](#arquitetura) · [Como rodar](#como-rodar) · [Testes](#testes) · [Endpoints](#endpoints) · [Roadmap](#roadmap)

## Sobre o projeto

**Finance Core** é uma API REST de finanças pessoais: o usuário cria contas, registra entradas e saídas, agenda transações recorrentes e consulta um dashboard que **calcula a análise no próprio backend** e devolve insights prontos.

O foco não é o CRUD. É o que acontece em volta dele: **saldo que não fica inconsistente sob concorrência**, dinheiro tratado com `Decimal`, cada usuário enxergando só os próprios dados, recorrências processadas sozinhas com trilha de auditoria e tudo isso coberto por testes.

| 19 endpoints | 5 tabelas | 84 testes | 5 regras de insight | 2 migrations |
| :---: | :---: | :---: | :---: | :---: |
| 6 módulos REST | MySQL + `DECIMAL(10,2)` | Pytest + SQLite em memória | análise determinística | Alembic |

---

## Decisões de engenharia

O que eu resolvi de propósito, e por quê.

| Problema | Como o Finance Core resolve |
| --- | --- |
| **Duas transações na mesma conta ao mesmo tempo** podem ler o mesmo saldo e uma sobrescrever a outra. | A conta é lida com **lock pessimista** (`SELECT ... FOR UPDATE` via `with_for_update()`). A segunda requisição espera a primeira terminar. |
| **Float não serve pra dinheiro** (`0.1 + 0.2 != 0.3`). | Valores são `Decimal` do Pydantic ao banco (`DECIMAL(10,2)`), inclusive nos percentuais do dashboard. |
| **Saldo e transação precisam andar juntos.** | Atualizar o saldo e gravar a transação acontecem na **mesma unidade de trabalho**: ou os dois são gravados, ou há `rollback`. |
| **Um usuário não pode ver a conta de outro.** | Toda regra recebe o `user_id` do JWT. Conta de outro usuário retorna `403`; inexistente, `404`. Testado. |
| **Recorrência que falha não pode sumir.** | Cada execução vira uma **ocorrência** com status `realizada` ou `falhou` e o motivo (ex.: saldo insuficiente). A recorrência avança mesmo assim, e o histórico fica auditável. |
| **"Todo dia 31" em fevereiro.** | O cálculo da próxima data mensal usa `monthrange`: dia 31 vira 28/29 em fevereiro e 30 em abril, sem quebrar. |
| **Recorrência não pode ter regra própria de saldo.** | O processador **reusa o `TransacoesService`** com `commit=False`, então a mesma validação vale pra transação manual e automática. |
| **Senha em texto puro.** | Hash com **Argon2** (`pwdlib`), vencedor da Password Hashing Competition. Login via OAuth2 Password Flow + JWT. |
| **Testes dependentes de banco externo.** | As dependências do FastAPI são sobrescritas (`dependency_overrides`) e a suíte roda em **SQLite em memória**, isolada a cada teste. |

---

## Dashboard e insights

O endpoint `/dashboard/analysis` não devolve só números: ele calcula a distribuição das despesas no período e aplica regras de negócio pra gerar **insights com severidade**, prontos pra um front exibir.

Exemplo de resposta (dados fictícios):

```http
GET /dashboard/analysis?start_date=2026-09-01&end_date=2026-09-30
Authorization: Bearer <token>
```

```json
{
  "expense_distribution": [
    { "category": "Mercado",    "amount": "1275.00", "percentage": "42.50" },
    { "category": "Moradia",    "amount": "840.00",  "percentage": "28.00" },
    { "category": "Transporte", "amount": "369.00",  "percentage": "12.30" },
    { "category": "Lazer",      "amount": "276.00",  "percentage": "9.20" },
    { "category": "Outros",     "amount": "240.00",  "percentage": "8.00" }
  ],
  "insights": [
    {
      "rule": "POSITIVE_RESULT",
      "type": "info",
      "severity": "low",
      "title": "Resultado financeiro positivo",
      "description": "Suas entradas superaram suas despesas em R$ 640.00 no período.",
      "metric": { "income": "3640.00", "expenses": "3000.00", "result": "640.00" }
    },
    {
      "rule": "HIGH_CATEGORY_CONCENTRATION",
      "type": "warning",
      "severity": "medium",
      "title": "Alta concentração de gastos",
      "description": "Mercado representa 42.50% das suas despesas.",
      "metric": { "category": "Mercado", "percentage": "42.50", "amount": "1275.00" }
    },
    {
      "rule": "TOP_THREE_CONCENTRATION",
      "type": "recommendation",
      "severity": "medium",
      "title": "Despesas concentradas",
      "description": "As três maiores categorias representam 82.80% das suas despesas.",
      "metric": { "percentage": "82.80" }
    }
  ]
}
```

Regras implementadas:

| Regra | Quando dispara |
| --- | --- |
| `NEGATIVE_RESULT` | despesas maiores que as entradas no período |
| `POSITIVE_RESULT` | entradas maiores que as despesas |
| `HIGH_CATEGORY_CONCENTRATION` | uma categoria passa de **40%** das despesas |
| `MAIN_EXPENSE_CATEGORY` | a maior categoria fica entre **25% e 40%** |
| `TOP_THREE_CONCENTRATION` | as três maiores somam **70% ou mais** |

Essa camada é **determinística de propósito**: é a base que depois vai ganhar estatística e Machine Learning (veja o [roadmap](#roadmap)).

---

## Arquitetura

```mermaid
flowchart LR
    C[Cliente HTTP] -->|JWT| CT[Controllers]
    CT --> SV[Services<br/>regras de negócio]
    SV --> RP[Repositories]
    RP --> DB[(MySQL<br/>SQLAlchemy 2)]
    SCH[APScheduler<br/>a cada 1h] --> PR[RecurringProcessorService]
    PR -->|reusa a regra de saldo| SV
    CT -.-> SC[Schemas Pydantic]
    SV -.-> DP[Dependencies<br/>Depends]
```

| Camada | Responsabilidade |
| --- | --- |
| `controllers/` | rotas HTTP, códigos de status e contratos de entrada e saída |
| `services/` | regras de negócio: saldo, autorização por usuário, recorrências, insights |
| `repositories/` | acesso ao banco, filtros, paginação e agregações SQL |
| `models/` · `schemas/` · `mappers/` | ORM, contratos Pydantic e conversão entre os dois |
| `dependencies/` | montagem de repositories e services com `Depends()` |
| `core/` | configuração, segurança, sessão do banco, cálculo de datas e scheduler |
| `migrations/` | evolução do schema com Alembic |

<details>
<summary>Modelo de dados</summary>

```mermaid
erDiagram
    USERS ||--o{ CONTAS : possui
    CONTAS ||--o{ TRANSACOES : registra
    CONTAS ||--o{ TRANSACOES_RECORRENTES : agenda
    TRANSACOES_RECORRENTES ||--o{ OCORRENCIAS_RECORRENTES : gera
    TRANSACOES |o--o| OCORRENCIAS_RECORRENTES : "origina"

    USERS {
        int id PK
        string nome
        string email UK
        string password "hash Argon2"
    }
    CONTAS {
        int id PK
        int user_id FK
        string nome
        decimal saldo "DECIMAL(10,2)"
    }
    TRANSACOES {
        int id PK
        int conta_id FK
        enum tipo "entrada | saida"
        decimal valor
        string categoria
        datetime data
    }
    TRANSACOES_RECORRENTES {
        int id PK
        int conta_id FK
        enum frequencia "semanal | quinzenal | mensal"
        date proxima_data
        bool ativo
    }
    OCORRENCIAS_RECORRENTES {
        int id PK
        int transacao_recorrente_id FK
        int transacao_id FK
        enum status "pendente | realizada | falhou"
        string motivo_falha
    }
```

</details>

<details>
<summary>Fluxo de uma transação recorrente</summary>

```mermaid
sequenceDiagram
    autonumber
    participant S as APScheduler (1h)
    participant P as RecurringProcessor
    participant T as TransacoesService
    participant DB as MySQL

    S->>P: process()
    P->>DB: busca recorrências ativas vencidas
    loop cada recorrência
        P->>DB: cria ocorrência (pendente)
        P->>T: criar_transacao(commit=False)
        T->>DB: SELECT conta FOR UPDATE
        alt saldo suficiente
            T-->>P: transação criada
            P->>P: ocorrência = realizada
        else saldo insuficiente
            T-->>P: erro 400
            P->>P: ocorrência = falhou + motivo
        end
        P->>P: calcula próxima data
        P->>DB: commit único
    end
```

</details>

---

## Como rodar

### Com Docker

Crie um `.env` na raiz (usado pelo container do MySQL):

```env
MYSQL_DATABASE=finance_core
MYSQL_USER=finance
MYSQL_PASSWORD=troque_esta_senha
MYSQL_ROOT_PASSWORD=troque_esta_senha_root
```

E um `.env.docker` (usado pela API):

```env
SECRET_KEY=gere_uma_chave_longa_e_aleatoria
DATABASE_URL=mysql+pymysql://finance:troque_esta_senha@mysql:3306/finance_core
```

```bash
docker compose up --build
```

A API espera o MySQL ficar pronto e aplica as migrations do Alembic antes de subir.

Se o seu volume foi criado antes dessa mudança, pelo `db.sql`, as tabelas já existem e a primeira migration falha. Marque o banco como atualizado uma única vez, sem perder dados:

```bash
docker compose run --rm api alembic stamp head
```

### Local, com Poetry

```bash
poetry install
poetry run task run
```

Com um `.env` contendo `SECRET_KEY` e `DATABASE_URL` apontando pro seu MySQL. A documentação interativa (Swagger) abre em **http://localhost:8000/docs**.

### Testando na prática

```bash
# 1. cria o usuário
curl -X POST localhost:8000/users -H "Content-Type: application/json" \
  -d '{"name": "Gon", "email": "gon@hunter.com", "password": "senha-forte"}'

# 2. faz login e pega o token
curl -X POST localhost:8000/auth/login -d "username=gon@hunter.com&password=senha-forte"

# 3. usa o token nas rotas protegidas
curl localhost:8000/dashboard/summary?start_date=2026-09-01\&end_date=2026-09-30 \
  -H "Authorization: Bearer <token>"
```

---

## Testes

```bash
poetry run task test       # roda o lint (Ruff) e depois a suíte
poetry run task coverage   # suíte com relatório de cobertura
```

| Arquivo | Testes | O que cobre |
| --- | :---: | --- |
| `test_users.py` | 21 | cadastro, validações, atualização, remoção e e-mail duplicado |
| `test_accounts.py` | 18 | CRUD de contas, acesso sem token e conta de outro usuário |
| `test_dashboard.py` | 15 | resumo, categorias, histórico, regras de insight e isolamento por usuário |
| `test_transactions.py` | 11 | atualização de saldo, saldo insuficiente, conta de outro usuário e paginação |
| `test_recurring_transactions.py` | 6 | criação, listagem e troca de frequência (data passada, hoje e futura) |
| `test_accounts_mysql.py` | 4 | conta atualizada e apagada ao mesmo tempo, em MySQL real |
| `test_settings.py` | 4 | variáveis obrigatórias, valores padrão e variáveis extras no `.env` |
| `test_auth.py` | 3 | login válido, e-mail e senha inválidos |
| `test_recurring_transaction_processor.py` | 2 | processamento e falha por saldo insuficiente |

Os 4 testes de `test_accounts_mysql.py` dependem do lock do MySQL e são pulados por padrão. Para rodá-los, defina `TEST_MYSQL_URL` apontando para um banco exclusivo de testes, com `test` no nome, porque as tabelas são criadas e apagadas.

---

## Endpoints

<details>
<summary>Ver os 19 endpoints</summary>

| Módulo | Método | Rota | Descrição |
| --- | --- | --- | --- |
| Auth | `POST` | `/auth/login` | autentica e retorna o JWT |
| Users | `POST` | `/users` | cria um usuário |
| | `GET` | `/users/me` | dados do usuário logado |
| | `PATCH` | `/users/me` | atualiza o usuário logado |
| | `DELETE` | `/users/me` | remove o usuário logado |
| Accounts | `POST` | `/accounts` | cria uma conta |
| | `GET` | `/accounts/{conta_id}` | consulta uma conta |
| | `PATCH` | `/accounts/{conta_id}` | renomeia uma conta |
| | `DELETE` | `/accounts/{conta_id}` | remove uma conta |
| Transactions | `POST` | `/accounts/{conta_id}/transactions` | registra entrada ou saída |
| | `GET` | `/accounts/{conta_id}/transactions` | lista com filtros e paginação |
| Dashboard | `GET` | `/dashboard/summary` | entradas, saídas, resultado e saldo |
| | `GET` | `/dashboard/category` | totais por categoria e tipo |
| | `GET` | `/dashboard/history` | evolução diária do saldo |
| | `GET` | `/dashboard/analysis` | distribuição de despesas e insights |
| Recorrentes | `POST` | `/transactions/recurring` | cria uma recorrência |
| | `GET` | `/transactions/recurring` | lista, com filtro de ativas |
| | `GET` | `/transactions/recurring/{id}` | consulta uma recorrência |
| | `PATCH` | `/transactions/recurring/{id}` | altera valor, categoria, frequência ou status |

Filtros da listagem de transações: `type`, `category`, `start_date`, `end_date`, `limit` e `offset`.
Os endpoints de dashboard recebem `start_date` e `end_date`.

</details>

---

## Roadmap

- [x] API em camadas com injeção de dependência
- [x] JWT + Argon2 e isolamento de dados por usuário
- [x] Dashboard com análise e insights por regras
- [x] Transações recorrentes com scheduler e trilha de ocorrências
- [x] Lock pessimista na atualização de saldo
- [x] Migrations do Alembic com schema inicial normalizado
- [ ] Separar o scheduler da API em um worker próprio
- [ ] **Machine Learning em cima do histórico:**
  - previsão de gastos do próximo mês por categoria
  - detecção de transações fora do padrão (anomalias)
  - sugestão automática de categoria pela descrição
- [ ] Servir os modelos pela própria API, como novos endpoints do dashboard

---

## Autor

**Arthur Rezende**, desenvolvedor backend em transição para ML / AI Engineer.

[GitHub](https://github.com/Tutusr32) · [LinkedIn](https://www.linkedin.com/in/arthur-rezende-28626b339)
