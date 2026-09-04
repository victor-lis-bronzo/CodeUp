# CodeUp

Plataforma para desenvolvedores praticarem lógica de programação em Python: o usuário resolve desafios, submete a solução em um arquivo `.py` e recebe validação automática comparando a saída com casos de teste cadastrados.

## Arquitetura

O projeto é um monorepo multi-serviço orquestrado via Docker Compose, com três aplicações independentes:

- **`next/`** — Frontend em Next.js (App Router) com NextAuth para autenticação, TanStack Query, Radix UI/Shadcn e Tailwind CSS.
- **`nodejs/`** — API REST em Node.js com Fastify, Prisma ORM (PostgreSQL) e upload de arquivos para o Firebase Storage. Contém rotas para `challenge`, `test-case`, `run` (submissões) e `user`.
- **`php/`** — Serviço validador (`index.php`) responsável por executar o código Python submetido e comparar sua saída com os casos de teste.
- **PostgreSQL** — banco relacional, subindo como container via `docker-compose.yml` (imagem `bitnami/postgresql`).
- **pgAdmin** — interface de administração do banco, também definida no `docker-compose.yml`.

Fluxo de submissão: o frontend envia o arquivo `.py` para a API Node.js, que armazena no Firebase Storage e aciona o validador PHP; o PHP baixa o arquivo, executa o Python e retorna o resultado (aprovado/reprovado) para a API, que atualiza o status da submissão.

## Pré-requisitos

- Docker e Docker Compose
- Node.js 22 (usado nas imagens Docker do `next` e do `nodejs`)
- pnpm 10.13.1 (definido em `packageManager` nos `package.json`)
- Conta/projeto no Firebase (Storage) para a API Node.js
- PostgreSQL (fornecido via Docker Compose, não precisa instalar localmente)

## Variáveis de ambiente

Cada serviço tem seu próprio arquivo de ambiente. Copie os exemplos existentes antes de rodar:

```bash
cp example.env .env
cp next/example.env next/.env
cp php/example.env php/.env
```

**Raiz / `next/.env`** (ver `example.env` e `next/example.env`):
- `NEXTAUTH_SECRET`
- `NEXTAUTH_URL`
- `NEXT_PUBLIC_API_URL`
- `NEXT_PUBLIC_API_BASE_URL`
- `API_URL`
- `NEXT_PUBLIC_VALIDATOR_API_URL`

**`php/.env`** (ver `php/example.env`):
- `API_BASE_URL`

**`nodejs/.env`** — não há `example.env` neste serviço; as variáveis exigidas estão declaradas em `nodejs/src/config/env.ts`:
- `NODE_ENV` (`development` | `test` | `production`, padrão `development`)
- `DATABASE_URL`
- `PORT` (padrão `3333`)
- `JWT_SECRET`
- `ADMIN_USERNAME`
- `ADMIN_PASSWORD`
- `FIREBASE_API_KEY`
- `FIREBASE_AUTH_DOMAIN`
- `FIREBASE_PROJECT_ID`
- `FIREBASE_STORAGE_BUCKET`
- `FIREBASE_MESSAGING_SENDER_ID`
- `FIREBASE_APP_ID`
- `FIREBASE_MEASUREMENT_ID` (opcional)

**Postgres/pgAdmin** (usadas pelo `docker-compose.yml`, com defaults se não definidas): `DATABASE_USER`, `DATABASE_PASSWORD`, `PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD`.

## Executando com Docker

```bash
# build + subir todos os serviços (produção)
pnpm docker-compose:prod

# build + subir em modo desenvolvimento (hot-reload)
pnpm docker-compose:dev

# derrubar os serviços
pnpm docker-compose:down
```

Serviços expostos (conforme `docker-compose.yml`):

| Serviço | Porta local |
| --- | --- |
| Frontend (Next.js) | 3000 |
| API (Node.js) | 3030 |
| Validador (PHP) | 8000 |
| PostgreSQL | 5433 |
| pgAdmin | 8081 |

## Executando localmente (sem Docker)

**Frontend:**
```bash
cd next
pnpm install
pnpm dev          # http://localhost:3001
pnpm dev:turbopack  # http://localhost:3000, usando Turbopack
```

**API Node.js:**
```bash
cd nodejs
pnpm install
pnpm dev
```

Banco de dados (Prisma, dentro de `nodejs/`):
```bash
pnpm generate   # gera o Prisma Client
pnpm migrate    # roda as migrações
pnpm studio     # abre o Prisma Studio
pnpm format     # formata os arquivos .prisma
pnpm seed       # popula o banco (services/seed.ts)
```

## Build de produção

```bash
cd next && pnpm build && pnpm start
cd nodejs && pnpm build && pnpm start
```

## Estrutura do projeto

```
codeup/
├── next/                 # Frontend Next.js
│   └── src/
│       ├── app/          # App Router (rotas, layout, auth)
│       ├── components/   # Componentes de UI
│       ├── modules/      # auth, challenge, dashboard, test-case
│       └── hooks/        # Hooks para consumo da API
├── nodejs/               # API Fastify
│   ├── prisma/schema/    # Modelos e migrações (challenge, run, test-case, user)
│   └── src/
│       ├── routes/       # challenge, test-case, run, user, auth
│       ├── services/     # Regras de negócio e integração com Firebase
│       ├── middlewares/  # Autenticação e checagem de admin
│       └── schemas/      # Validação com Zod
├── php/                  # Validador (executa o Python submetido)
└── docker-compose.yml    # Orquestração dos serviços
```

## Testes

Não há testes automatizados configurados no projeto atualmente.

## Licença

MIT — ver o arquivo `LICENSE`.

## Notas

Este é um projeto pessoal em desenvolvimento contínuo, mantido conforme disponibilidade.
