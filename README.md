# CodeUp

A platform to practice programming logic in Python. The user downloads a challenge, submits a `.py` file, and the platform runs it against the registered test cases and says whether it passed.

The interface is in Portuguese.

![Challenge dashboard: challenge 1 was submitted and approved, challenge 2 is open for a submission](docs/submit.png)

Admins manage the challenges and their test cases:

![Admin page with the list of challenges](docs/admin.png)

## How a submission works

```mermaid
sequenceDiagram
    participant W as Web (Next.js)
    participant A as API (Fastify)
    participant F as Firebase Storage
    participant V as Validator (PHP)
    participant R as Runner (Python)
    W->>A: upload the .py file
    A->>F: store the file
    W->>A: validate the submission
    A->>V: validate run N
    V->>A: get the file URL and the test cases
    V->>F: download the file
    V->>R: code + input of each test case
    R-->>V: output
    V-->>A: approved or not, and the error
    A-->>W: result
```

The runner is a separate container without network access. Each execution has limits of time, memory, output and processes, set at the top of [`runner/server.py`](runner/server.py).

## Architecture

| Folder | What it is |
| --- | --- |
| `next/` | Web app: Next.js (App Router), NextAuth, TanStack Query, Radix UI/shadcn, Tailwind CSS |
| `nodejs/` | REST API: Fastify, Zod, Prisma with PostgreSQL, Firebase Storage for the files |
| `php/` | Validator: compares the output of a submission with the test cases |
| `runner/` | Isolated container that executes the submitted Python |

Docker Compose starts the four services, PostgreSQL and pgAdmin.

## Running it

You need Docker with Compose, pnpm, and a Firebase project with Storage.

1. Create the environment files:

   ```bash
   cp example.env .env
   cp next/example.env next/.env
   cp php/example.env php/.env
   ```

2. Fill them in:
   - `.env` and `next/.env`: `NEXTAUTH_SECRET`, `NEXTAUTH_URL`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_API_BASE_URL`, `API_URL`, `NEXT_PUBLIC_VALIDATOR_API_URL`.
   - `php/.env`: `API_BASE_URL`, the API address as seen from the validator container.
   - `nodejs/.env` has no example file. The variables are declared in [`nodejs/src/config/env.ts`](nodejs/src/config/env.ts): `DATABASE_URL`, `PORT` (use `3030`, the port that Compose publishes), `JWT_SECRET`, `ADMIN_USERNAME`, `ADMIN_PASSWORD` and the `FIREBASE_*` values.

3. Start everything:

   ```bash
   pnpm docker-compose:prod   # or docker-compose:dev, with hot reload
   ```

The API creates the admin user on the first start.

| Service | Production | Development |
| --- | --- | --- |
| Web | 3000 | 3001 |
| API (docs at `/docs`) | 3030 | 3030 |
| Validator | 8000 | 8000 |
| PostgreSQL | 5433 | 5433 |
| pgAdmin | 8081 | 8081 |

`pnpm docker-compose:down` stops the services **and deletes the database volume**.

## Tests

```bash
# API
cd nodejs && pnpm install && pnpm generate && pnpm test

# Validator and runner, with a fake API (needs only Docker)
docker compose -p codeup-test -f docker-compose.validator-test.yml up --build --exit-code-from tests
```

## Known limitations

- Submissions only run Python, and only with the standard library.
- Executions share one container. Each has its own user and limits, but they share the same kernel, which is weaker than a virtual machine per submission.
- The output is compared without looking at upper and lower case or repeated spaces, so challenges where these matter cannot be checked.
- A program that prints the right output and then crashes is still approved.
- Tests cover user permissions and the validator. The web app and the other API routes have none.
- The role of the user is stored in the token, so a role change only takes effect after a new login.

## License

[Apache License 2.0](LICENSE)
