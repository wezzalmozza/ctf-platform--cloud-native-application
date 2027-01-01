# Build the CTF Platform from Scratch: Complete Guide

This guide rebuilds the whole project by hand, in the order a DevOps engineer would do it: prepare, develop, containerize, orchestrate, secure, verify.

Every step has the same structure:

- **Goal**: what you get at the end of the step
- **Files**: what to write, with a link to the finished file in this repository
- **Commands**: what to run
- **Check**: how to prove it works before moving on
- **Commit**: what to save in Git

> **Golden rule:** never start a step before the previous check passes. A Kubernetes problem is much harder to debug when the application itself was never proven to work.

> **Warning:** the challenges are vulnerable on purpose. Run this platform on your own machine only, never on the public Internet.

## Contents

1. [What you will build](#1-what-you-will-build)
2. [How to use this guide](#2-how-to-use-this-guide)
3. [Phase 0: Preparation](#3-phase-0-preparation)
4. [Phase 1: Backend microservices](#4-phase-1-backend-microservices)
5. [Phase 2: Events, login and frontend](#5-phase-2-events-login-and-frontend)
6. [Phase 3: Challenges and the Instances service](#6-phase-3-challenges-and-the-instances-service)
7. [Phase 4: Kubernetes with k3s and Helm](#7-phase-4-kubernetes-with-k3s-and-helm)
8. [Phase 5: CI/CD and monitoring](#8-phase-5-cicd-and-monitoring)
9. [Daily operations](#9-daily-operations)
10. [Troubleshooting](#10-troubleshooting)
11. [Security summary and known limits](#11-security-summary-and-known-limits)
12. [How this project was really made](#12-how-this-project-was-really-made)
13. [Final checklist](#13-final-checklist)

---

## 1. What you will build

A Capture The Flag platform. Players form teams, start a private vulnerable application, attack it, find a flag and earn points on a live scoreboard.

```mermaid
flowchart TD
    B[Browser] --> T[Traefik]
    T --> F[Frontend<br/>React + Nginx]
    T --> K[Keycloak<br/>login]
    T --> TE[Teams]
    T --> CH[Challenges]
    T --> SU[Submissions]
    T --> SC[Scoreboard]
    T --> IN[Instances]
    TE --> PG[(PostgreSQL)]
    CH --> PG
    SU --> PG
    K --> PG
    SU -- flag.solved --> MQ[[RabbitMQ]]
    MQ --> SC
    SU -- rate limit --> R[(Redis)]
    SC --> R
    IN --> API[Kubernetes API]
    API --> P[Challenge pod<br/>isolated, 30 min]
    T --> P
```

| Component | Role | Technology |
|---|---|---|
| Frontend | Player and admin pages | React, TypeScript, Vite, Tailwind, Nginx |
| Keycloak | Accounts, login, `player` and `admin` roles | Keycloak 26, OIDC, JWT |
| Teams | Teams, members, invite codes | FastAPI, PostgreSQL |
| Challenges | Catalog of challenges | FastAPI, PostgreSQL |
| Submissions | Checks flags, limits attempts | FastAPI, PostgreSQL, Redis, RabbitMQ |
| Scoreboard | Live ranking | FastAPI, WebSocket, Redis, RabbitMQ |
| Instances | Creates and deletes challenge pods | FastAPI, Kubernetes client |
| Traefik | Single entry point, routes by path | Traefik 3 |

**What happens when a player solves a challenge:**

1. The player logs in through Keycloak and receives a signed token (JWT).
2. They click **Start instance**. *Instances* creates a locked-down pod containing a flag unique to their team.
3. They exploit the vulnerability and find the flag.
4. They submit it. *Submissions* recomputes the expected flag and compares.
5. *Submissions* saves the solve, then publishes a `flag.solved` event to RabbitMQ.
6. *Scoreboard* reads the event, updates Redis and pushes the new ranking to every browser.
7. The pod is deleted after 30 minutes.

---

## 2. How to use this guide

**To learn (recommended):** create an empty repository and write each file yourself. Read the description first, try, then compare with the linked file. The versions in this repository are finished and tested.

**To see the result first:** clone this repository, install the tools from [step 0.1](#01-install-the-tools), then run:

```bash
./step0-setup.sh                 # checks the tools, enables the Git hook
./scripts/gen-env.sh             # creates .env with random secrets
./scripts/k3s-install.sh         # installs k3s and Helm (asks for sudo)
./scripts/k8s-deploy.sh          # builds and deploys everything
./scripts/verify-k8s.py          # tests everything, adds the challenges
```

**Already installed?** Go to [Host the platform, then see it](#host-the-platform-then-see-it): the commands to start it and to open the website, Grafana and Argo CD.

**Machine:** Linux, 4 CPU, 8 GB of RAM, 40 GB of free disk. This project was built on Kali Linux with 8 CPU and 7.7 GB of RAM. With 8 GB, do not run the Compose stack and k3s at the same time.

**Useful knowledge:** the Linux terminal, basic Git, basic Python, what an HTTP API is. Kubernetes concepts are explained when they appear.

---

## 3. Phase 0: Preparation

### 0.1 Install the tools

**Goal:** a working machine.

```bash
sudo apt update
sudo apt install -y git curl python3 python3-venv python3-pip nodejs npm gitleaks docker.io docker-buildx docker-compose
sudo systemctl enable --now docker      # start Docker now and at every boot
sudo usermod -aG docker $USER           # use Docker without sudo
newgrp docker                           # apply the new group in this terminal
```

These are the Kali package names; they can differ on other distributions. `newgrp` opens a new shell, so wait for the prompt before pasting anything else.

> Being in the `docker` group is equivalent to being root. Only do this on your own machine.

**Check:** Python must be 3.12 or later, and Node 20 or later.

```bash
docker run --rm hello-world
docker compose version
python3 --version
node --version
gitleaks version
```

### 0.2 Create the repository

**Goal:** a clean structure from the first day.

Create an empty repository on GitHub, then:

```bash
git clone https://github.com/<your-user>/<your-repo>.git
cd <your-repo>
mkdir -p services/{teams,challenges,submissions,scoreboard,instances} \
         frontend challenges/{web-sqli,web-xss,crypto-basic} \
         deploy/{helm,k3s,traefik} scripts docs .github/workflows .githooks
```

| Folder | Content |
|---|---|
| `services/` | The five Python microservices, plus their shared code in `common/` |
| `frontend/` | The React application |
| `challenges/` | The vulnerable applications |
| `deploy/` | Traefik, Helm and k3s files |
| `scripts/` | Automation: install, deploy, test |
| `docs/` | Documentation |

### 0.3 Protect your secrets before writing any code

**Goal:** make it very hard to commit a password by accident. A secret pushed to GitHub must be considered stolen, even if you delete it afterwards.

**Files**

| File | Purpose |
|---|---|
| [`.gitignore`](../.gitignore) | Ignores `.env`, keys, `.venv/`, `node_modules/` |
| [`.env.example`](../.env.example) | Lists every variable, with `change-me` as the value |
| [`.gitleaks.toml`](../.gitleaks.toml) | Secret scanner rules; accepts only values starting with `change-me` |
| [`.githooks/pre-commit`](../.githooks/pre-commit) | Scans every commit, and refuses it if a secret is found |
| [`step0-setup.sh`](../step0-setup.sh) | Checks the tools, creates missing files, enables the hook |
| [`scripts/verify-phase0.sh`](../scripts/verify-phase0.sh) | Proves that all of this works |

**Design decisions**

- **The hook fails closed.** If Gitleaks is not installed, the commit is refused. The first version only printed a warning and let the commit through, which protects nothing.
- **The hook lives in `.githooks/`**, not `.git/hooks/`, because Git does not version the second one. Each person enables it once per clone.
- **`.env.example` is scanned too.** Only the placeholder values are allowed, not the whole file.

**Commands**

```bash
chmod +x .githooks/pre-commit step0-setup.sh scripts/verify-phase0.sh
git config core.hooksPath .githooks
./step0-setup.sh
```
step0-setup.sh automates 5 things:
1. Verify repository: Checks that you're inside a cloned Git repository.
2. Check tools: Verifies Git, Docker, Python, Node.js, npm, Gitleaks and Docker Compose are installed.
3. Create structure: Creates missing project directories.
4. Create base files: Creates .gitignore, .env.example, .gitleaks.toml and .gitkeep files, without overwriting existing files.
5. Configure security: Makes .githooks/pre-commit executable and configures Git to use .githooks.
Finally, it displays git status and reports whether preparation is complete.

**Check**

```bash
./scripts/verify-phase0.sh
```


verify-phase0.sh tests whether Phase 0 is correctly configured and working.

It checks 5 things:

Tools: Git, Docker, Python, Node.js, Gitleaks.

Docker: Daemon, Compose and container execution.

Git configuration: .env ignored, .env.example tracked, hook enabled and executable.

Gitleaks: Tests whether the pre-commit hook accepts clean commits and blocks commits containing fake secrets.

Results: Displays PASS or FAIL.

**Commit**

```bash
git add -A
git status              # always read this list before committing
git commit -m "chore: project structure and secret scanning"
git push origin main
```

If GitHub has commits that you do not have locally, run `git pull --rebase origin main` before pushing.

---

## 4. Phase 1: Backend microservices

### 1.1 Generate the secrets

**Goal:** a `.env` file with strong random passwords that you never type yourself.

**Files:** [`.env.example`](../.env.example), [`scripts/gen-env.sh`](../scripts/gen-env.sh)

The script copies each variable and replaces `change-me` with 32 random bytes. If `.env` already exists, it only adds missing variables.

```bash
chmod +x scripts/*.sh
./scripts/gen-env.sh
```

**Check**

```bash
ls -l .env                    # must show -rw------- (only you can read it)
git check-ignore .env         # must print .env
```

### 1.2 PostgreSQL: one database per service

**Goal:** four isolated databases in one PostgreSQL server.

**Files**

| File | Purpose |
|---|---|
| [`deploy/helm/ctf-platform/files/postgres/10-create-databases.sh`](../deploy/helm/ctf-platform/files/postgres/10-create-databases.sh) | Creates a user and a database for each service |
| [`docker-compose.yml`](../docker-compose.yml) | Start with the `postgres` service, the `data` network and the volume |
## 1. Main sections

| Section | Purpose |
|---|---|
| `x-hardening` | Reusable security settings for containers. |
| `x-service` | Common configuration for backend microservices. |
| `x-migrate` | Configuration for database migration containers. |
| `x-oidc` | Shared Keycloak authentication settings. |
| `x-teams-db`, `x-challenges-db`, `x-submissions-db` | Database connection configurations. |
| `x-events` | Shared Redis and RabbitMQ connection settings. |
| `services:` | Defines all containers. |
| `networks:` | Defines communication networks. |
| `volumes:` | Defines persistent storage. |

## 2. Services

| Service | Role |
|---|---|
| `traefik` | Reverse proxy; single entry point at `localhost:8000`. |
| `frontend` | React frontend served through Nginx. |
| `teams` | Manages teams and members. |
| `teams-migrate` | Applies Teams database migrations. |
| `challenges` | Manages the challenge catalog. |
| `challenges-migrate` | Applies Challenges database migrations. |
| `submissions` | Validates submitted flags. |
| `submissions-migrate` | Applies Submissions database migrations. |
| `scoreboard` | Manages rankings and live updates. |
| `keycloak` | Authentication, login and user roles. |
| `postgres` | Stores persistent relational data. |
| `redis` | Fast in-memory data storage and caching. |
| `rabbitmq` | Message broker for communication between services. |

**Notice:** The Instances service is absent because it requires Kubernetes rather than this local Docker Compose stack.

## 3. Important Docker Compose concepts

| Component | Meaning |
|---|---|
| `image` | Docker image used to create the container. |
| `build` | Instructions/context for building an image from a Dockerfile. |
| `environment` | Environment variables passed to the container. |
| `volumes` | Persistent storage or mounted files/directories. |
| `ports` | Maps container ports to host ports. |
| `networks` | Connects containers to virtual networks. |
| `depends_on` | Defines startup dependencies. |
| `healthcheck` | Tests whether a container is healthy. |
| `restart: unless-stopped` | Automatically restarts containers unless explicitly stopped. |
| `command` | Overrides the container's default command. |
**Design decisions**

- Each service has its own user, and `REVOKE ALL ... FROM PUBLIC` stops it from opening another service's database. If Teams is hacked, the submissions stay safe.
- The `data` network is `internal: true`: databases cannot be reached from outside or call out.
- The script is in the Helm chart folder because Compose and Kubernetes share the same file.

```bash
docker compose up -d --wait postgres
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\l"'
```

**Check:** the list contains `teams_db`, `challenges_db`, `submissions_db` and `keycloak_db`.

> The script runs only when the volume is empty. After changing it, or the database passwords, run `docker compose down -v`, which **erases all local data**.

### 1.3 The shared library

**Goal:** write once the code on which all services must agree.

**Files** in [`services/common/`](../services/common)

| File | Purpose |
|---|---|
| [`ctf_common/auth.py`](../services/common/ctf_common/auth.py) | Verifies the JWT, checks the `player` or `admin` role |
| [`ctf_common/flags.py`](../services/common/ctf_common/flags.py) | Computes and checks the flags |
| [`ctf_common/db.py`](../services/common/ctf_common/db.py) | Database connection |
| [`ctf_common/health.py`](../services/common/ctf_common/health.py) | `/health/live` and `/health/ready` routes, logging |
| [`ctf_common/clients.py`](../services/common/ctf_common/clients.py) | Calls between services, using the player's own token |
| [`ctf_common/testing.py`](../services/common/ctf_common/testing.py) | Helpers for the tests |
| [`pyproject.toml`](../services/common/pyproject.toml) | Makes it an installable Python package |
| [`tests/`](../services/common/tests) | Tests for the token and flag code |

**The most important idea of the project: flags are never stored.** Each flag is computed from a secret, the team and the challenge:

```python
digest = hmac.new(secret, f"{team_id}:{challenge_id}".encode(), hashlib.sha256)
return f"CTF{{{digest.hexdigest()[:32]}}}"
```

A stolen database therefore contains no flags, and a flag shared with another team is worthless to them. The comparison uses `hmac.compare_digest`, which always takes the same time, so response times reveal nothing.

**When checking a JWT, verify everything:** the signature, the issuer, the audience and the expiry. Fix the algorithm (`algorithms=["RS256"]`), so that the token cannot choose its own.

**Two health routes, two meanings:**

| Route | Question | If it fails, Kubernetes... |
|---|---|---|
| `/health/live` | Is the process alive? | restarts the container |
| `/health/ready` | Are its dependencies reachable? | stops sending it traffic |

### 1.4 The Challenges service

**Goal:** a catalog that players read and admins manage.

| Route | Who | Purpose |
|---|---|---|
| `GET /challenges` | player | List active challenges, with optional filters |
| `GET /challenges/{id}` | player | Read one |
| `POST /challenges` | admin | Create |
| `PATCH /challenges/{id}` | admin | Show or hide |

**Files** in [`services/challenges/`](../services/challenges), in the order to write them

| File | Purpose |
|---|---|
| [`requirements.txt`](../services/challenges/requirements.txt), [`requirements-dev.txt`](../services/challenges/requirements-dev.txt) | Exact dependency versions |
| [`app/models.py`](../services/challenges/app/models.py) | Database table |
| [`app/schemas.py`](../services/challenges/app/schemas.py) | Validation of incoming and outgoing data |
| [`app/main.py`](../services/challenges/app/main.py) | Routes |
| [`alembic.ini`](../services/challenges/alembic.ini), [`migrations/`](../services/challenges/migrations) | Versioned creation of the tables |
| [`tests/test_challenges.py`](../services/challenges/tests/test_challenges.py), [`pytest.ini`](../services/challenges/pytest.ini) | Tests |
| [`Dockerfile`](../services/challenges/Dockerfile), [`services/.dockerignore`](../services/.dockerignore) | Image |

Also create an empty `app/__init__.py`, so Python treats the folder as a package. Every service needs one.

**Design decisions**

- Unknown fields are rejected (`extra="forbid"`). Sending a `flag` by mistake gives a clear error.
- A hidden challenge answers `404`, exactly like a missing one, so players cannot detect it.
- `slug` is the name of the image that the Instances service will launch.

**The Dockerfile pattern**, identical for all services:

1. Start from a small image (`python:3.12-slim`).
2. Install the dependencies before copying the code, so Docker reuses that layer when only the code changes.
3. Copy only what is needed.
4. Switch to a normal user (`USER 10001`), never root.

The build context is `services/`, not `services/challenges/`, because the image also needs `common/`.

### 1.5 The Teams service

**Goal:** players create a team, invite others and leave.

| Route | Purpose |
|---|---|
| `POST /teams` | Create a team; the creator becomes its owner |
| `POST /teams/join` | Join with an invite code |
| `GET /teams/me` | My team, including the invite code |
| `GET /teams/{id}` | Any team, without the invite code |
| `DELETE /teams/me/members/{user_id}` | Leave, or remove a member if you are the owner |

**Files:** [`services/teams/`](../services/teams), with the same structure as Challenges. Main files: [`app/main.py`](../services/teams/app/main.py), [`app/models.py`](../services/teams/app/models.py), [`app/schemas.py`](../services/teams/app/schemas.py), [migration](../services/teams/migrations/versions/0001_create_teams.py), [tests](../services/teams/tests/test_teams.py).

**Design decisions**

- The user's id is the primary key of `members`, so the database itself guarantees one team per user.
- Joining locks the team row (`with_for_update`). Without it, two people joining at the same instant could exceed the limit of 5.
- The invite code changes when someone leaves, so they cannot come back with the old one.

### 1.6 The Submissions service

**Goal:** check flags, prevent guessing, count each solve once.

| Route | Purpose |
|---|---|
| `POST /submissions` | Submit a flag |
| `GET /submissions` | My team's attempts |
| `GET /submissions/solved` | Challenges my team has solved |

**Files** in [`services/submissions/`](../services/submissions)

| File | Purpose |
|---|---|
| [`app/main.py`](../services/submissions/app/main.py) | Routes |
| [`app/models.py`](../services/submissions/app/models.py) | `attempts` and `solves` tables |
| [`app/ratelimit.py`](../services/submissions/app/ratelimit.py) | 5 attempts per minute per team, counted in Redis |
| [`app/outbox.py`](../services/submissions/app/outbox.py) | Publishes solves to RabbitMQ |
| [`migrations/versions/0001_create_submissions.py`](../services/submissions/migrations/versions/0001_create_submissions.py) | Tables |
| [`tests/test_submissions.py`](../services/submissions/tests/test_submissions.py) | Tests |

**Design decisions**

- **One solve per team:** a unique constraint in the database, not just a check in Python. Two teammates submitting at the same instant still count once.
- **The rate limit fails closed:** if Redis is down, submissions are refused. Otherwise, an outage would allow unlimited guessing.
- **Transactional outbox:** the solve is first saved in PostgreSQL with `published = false`; a background task then sends it to RabbitMQ and marks it. If RabbitMQ is down, points arrive late but are never lost.

### 1.7 Check Phase 1

**Unit tests** need no container. [`scripts/run-tests.sh`](../scripts/run-tests.sh) creates `.venv`, installs the dependencies and tests every service. While you have written only some of them, shorten its `services=(...)` list.

```bash
./scripts/run-tests.sh
```

**Migrations** must create exactly the tables that the models describe:

```bash
cd services/teams                # then the same in challenges and submissions
export DATABASE_URL=sqlite:////tmp/check-teams.db
../../.venv/bin/alembic upgrade head
../../.venv/bin/alembic check    # "No new upgrade operations detected."
unset DATABASE_URL; rm /tmp/check-teams.db
cd ../..
```

**Containers:** add the `teams`, `challenges` and `submissions` services to [`docker-compose.yml`](../docker-compose.yml), with their `*-migrate` containers, plus `redis` and `rabbitmq`. The shared blocks at the top of the file (`x-hardening`, `x-service`, `x-migrate`) avoid repeating the configuration.

```bash
docker compose config -q                                    # syntax check
docker compose up --build -d --wait teams challenges submissions
docker compose ps -a
```

The services must be `healthy`. The `*-migrate` containers must be `Exited (0)`: they create the tables, then stop. You cannot call the API yet, because the login arrives in the next phase.

**Commit**

```bash
git add -A && git status         # .env and .venv must NOT be listed
git commit -m "feat: add teams, challenges and submissions services"
```

---

## 5. Phase 2: Events, login and frontend

### 2.1 The Scoreboard service

**Goal:** a ranking that updates live in the browser.

**Files** in [`services/scoreboard/`](../services/scoreboard)

| File | Purpose |
|---|---|
| [`app/consumer.py`](../services/scoreboard/app/consumer.py) | Reads `flag.solved` events from RabbitMQ |
| [`app/ranking.py`](../services/scoreboard/app/ranking.py) | Stores and sorts the scores in Redis |
| [`app/live.py`](../services/scoreboard/app/live.py) | Sends the ranking to connected browsers |
| [`app/main.py`](../services/scoreboard/app/main.py) | `GET /scoreboard` and WebSocket `/ws/scoreboard` |
| [`tests/test_scoreboard.py`](../services/scoreboard/tests/test_scoreboard.py) | Tests |

**Design decisions**

- RabbitMQ can deliver the same message twice. A small Lua script in Redis records the event id and adds the points in one atomic operation, so each event counts once.
- The message is acknowledged only after Redis has it. If the service crashes before that, RabbitMQ sends it again.
- Redis pub/sub tells every replica to refresh its own browsers, so the service can run in several copies.
- On equal points, the team that got there first is ahead.
- The scoreboard is public on purpose: it only shows team names and points.

### 2.2 Keycloak

**Goal:** real accounts and roles, without writing any password code.

**File:** [`deploy/helm/ctf-platform/files/keycloak/ctf-realm.json`](../deploy/helm/ctf-platform/files/keycloak/ctf-realm.json), imported at the first start. It contains:

| Element | Detail |
|---|---|
| Realm | `ctf`: open registration, brute-force protection, passwords of 10 characters or more |
| Roles | `player` (given to every account), `admin` (includes `player`) |
| Client `ctf-frontend` | For the browser. Public client with PKCE, because a browser cannot keep a secret |
| Client `ctf-dev-cli` | For the test scripts only: login with a password |
| Audience `ctf-api` | Added to tokens, and required by the services |
| Test users | `player1`, `player2`, `ctfadmin`; password = `DEV_USER_PASSWORD` in `.env` |

Then add the `keycloak` service to [`docker-compose.yml`](../docker-compose.yml).

> **Classic trap: two addresses for Keycloak.** The browser uses the public one, which is written in the token (`OIDC_ISSUER`). The services download the keys through the internal one (`OIDC_JWKS_URL`). Mixing them up makes every token invalid.

### 2.3 Traefik

**Goal:** a single entry point, on `http://localhost:8000`.

**File:** [`deploy/traefik/routes.yml`](../deploy/traefik/routes.yml), and the `traefik` service in [`docker-compose.yml`](../docker-compose.yml)

| Path | Goes to |
|---|---|
| `/api/teams`, `/api/challenges`, `/api/submissions` | The service of the same name |
| `/api/scoreboard`, `/api/ws/scoreboard` | Scoreboard |
| `/auth` | Keycloak |
| everything else | Frontend |

`stripPrefix` removes `/api`, so the services do not need to know about it.

**Design decision:** the routes are in a static file. Traefik's Docker provider would need access to the Docker socket, which amounts to giving it root on your machine.

### 2.4 The frontend

**Goal:** pages for challenges, team, scoreboard and administration.

To start from nothing:

```bash
cd frontend
npm init -y
npm pkg set type=module
npm install react react-dom react-router @tanstack/react-query keycloak-js
npm install -D typescript vite @vitejs/plugin-react tailwindcss @tailwindcss/vite @types/react @types/react-dom
cd ..
```

Then copy the `scripts` section from the finished [`package.json`](../frontend/package.json). Commit `package-lock.json`: `npm ci` needs it to install exactly the same versions.

**Files** in [`frontend/`](../frontend)

| File | Purpose |
|---|---|
| [`index.html`](../frontend/index.html), [`vite.config.ts`](../frontend/vite.config.ts), [`tsconfig.json`](../frontend/tsconfig.json) | Project configuration |
| [`src/auth.ts`](../frontend/src/auth.ts) | Keycloak connection |
| [`src/api.ts`](../frontend/src/api.ts) | API calls, with the token renewed automatically |
| [`src/main.tsx`](../frontend/src/main.tsx), [`src/App.tsx`](../frontend/src/App.tsx) | Entry point, navigation |
| [`src/index.css`](../frontend/src/index.css) | Styles |
| [`src/pages/ChallengesPage.tsx`](../frontend/src/pages/ChallengesPage.tsx) | List, flag form, start and stop an instance |
| [`src/pages/TeamPage.tsx`](../frontend/src/pages/TeamPage.tsx) | Create, join, leave |
| [`src/pages/ScoreboardPage.tsx`](../frontend/src/pages/ScoreboardPage.tsx) | Live ranking |
| [`src/pages/AdminPage.tsx`](../frontend/src/pages/AdminPage.tsx) | Challenge management |
| [`nginx.conf`](../frontend/nginx.conf) | Serves the site with security headers |
| [`Dockerfile`](../frontend/Dockerfile), [`.dockerignore`](../frontend/.dockerignore) | Build with Node, then serve with Nginx |

**Design decisions**

- Two-stage image: Node builds the site, and only the result is copied into a small Nginx image, which runs as a normal user.
- Hiding the Admin tab is only cosmetic. The real check is in the services, because anyone can modify what runs in their browser.

**Check**

```bash
cd frontend && npm run build && cd ..
```

### 2.5 Run and verify the whole stack

**Files**

| File | Purpose |
|---|---|
| [`scripts/ctf_dev.py`](../scripts/ctf_dev.py) | Small API client used by the other scripts |
| [`scripts/smoke-test.py`](../scripts/smoke-test.py) | Plays a complete user journey through Traefik |
| [`scripts/verify-stack.sh`](../scripts/verify-stack.sh) | Database isolation, container hardening, then the smoke test |
| [`scripts/seed-challenges.py`](../scripts/seed-challenges.py) | Adds the challenges of [`catalog.py`](../scripts/catalog.py) to the catalog: 24, four per category |

```bash
chmod +x scripts/*.sh scripts/*.py
docker compose down -v                              # ERASES local data: clean start
docker compose up --build -d --wait traefik         # starts everything it depends on
./scripts/verify-stack.sh
./scripts/seed-challenges.py
```

**Check:** the verification ends with `Stack verified.` It proves, among other things, that:

- each database user is refused by the other databases;
- containers are not root and their filesystem is read-only;
- anonymous users get `401`, and a player calling an admin route gets `403`;
- another team's flag is refused, and the sixth attempt in a minute is blocked;
- points travel through RabbitMQ to the scoreboard.

**Try it in the browser:** open <http://localhost:8000> and log in as `player1`. To see the password:

```bash
grep DEV_USER_PASSWORD .env
```

**Try the API by hand:**

```bash
URL=http://localhost:8000        # on k3s: http://ctf.localhost:30080
PASSWORD=$(grep '^DEV_USER_PASSWORD=' .env | cut -d= -f2-)
TOKEN=$(curl -s "$URL/auth/realms/ctf/protocol/openid-connect/token" \
  -d grant_type=password -d client_id=ctf-dev-cli -d username=player1 \
  --data-urlencode "password=$PASSWORD" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

curl -s -o /dev/null -w '%{http_code}\n' "$URL/api/challenges"       # 401: no token
curl -s -H "Authorization: Bearer $TOKEN" "$URL/api/challenges"      # the catalog
```

The token expires after 5 minutes.

**Commit**

```bash
git add -A && git status
git commit -m "feat: add scoreboard, login, frontend and local stack"
git push origin main
```

---

## 6. Phase 3: Challenges and the Instances service

### 3.1 The three vulnerable applications

**Goal:** three small images, each with one intentional vulnerability.

They all follow the same contract, so the platform can launch any of them the same way:

- listens on port `8080`
- answers `GET /healthz`
- reads its flag from the `FLAG` environment variable
- runs as user `10001`, and writes only in `/tmp`

| Challenge | Vulnerability | Files |
|---|---|---|
| `web-sqli` | User input pasted into an SQL query | [`app.py`](../challenges/web-sqli/app.py), [`requirements.txt`](../challenges/web-sqli/requirements.txt), [`Dockerfile`](../challenges/web-sqli/Dockerfile) |
| `web-xss` | Search text displayed without escaping; a simulated admin visits the links you send | [`server.js`](../challenges/web-xss/server.js), [`bot.js`](../challenges/web-xss/bot.js), [`package.json`](../challenges/web-xss/package.json), [`Dockerfile`](../challenges/web-xss/Dockerfile), [`.dockerignore`](../challenges/web-xss/.dockerignore) |
| `crypto-basic` | Short repeating XOR key, with a known beginning of the message | [`app.py`](../challenges/crypto-basic/app.py), [`Dockerfile`](../challenges/crypto-basic/Dockerfile) |

**The kit: 21 more challenges in one image.** [`challenges/kit/`](../challenges/kit) holds the other challenges (web, crypto, osint, forensics, pwn, reverse). They follow the same contract, and the `CHALLENGE` variable, set by the Instances service, selects the one to start. One image means one package to build, scan and publish.

| File | Content |
|---|---|
| [`main.py`](../challenges/kit/main.py), [`ctfweb.py`](../challenges/kit/ctfweb.py) | Start the selected challenge; shared web server |
| `web.py`, `crypto.py`, `osint.py`, `forensics.py`, `pwn.py`, `reverse.py` | The challenges of each category. Files are generated at startup with the team's flag |
| `src/` | C programs of the pwn and reverse challenges, compiled for x86-64 when the image is built |

The pwn programs are attacked through a web page, because instances only accept HTTP. People and companies in the OSINT challenges are fictional.

`web-xss` is the only one with npm dependencies:

```bash
cd challenges/web-xss
npm init -y && npm pkg set type=module && npm install jsdom
cd ../..
```

Commit the generated `package-lock.json` here too.

**Test files**

| File | Purpose |
|---|---|
| [`scripts/build-images.sh`](../scripts/build-images.sh) | Builds all images. It needs the Instances service, so write step 3.2 first or remove `instances` from its list for now |
| [`scripts/solvers.py`](../scripts/solvers.py) | **Spoilers:** solves each challenge automatically |
| [`scripts/test-challenges.py`](../scripts/test-challenges.py) | Runs each image under Kubernetes-like restrictions, then solves it |

```bash
chmod +x scripts/*.sh scripts/*.py
./scripts/build-images.sh
./scripts/test-challenges.py
```

**Check:** 24 `PASS` lines. A challenge that cannot be solved is a bug, and so is one that crashes under its memory limit. This script catches both.

### 3.2 The Instances service

**Goal:** give each team private pods, which disappear by themselves.

| Route | Purpose |
|---|---|
| `GET /instances` | My team's instances |
| `POST /instances` | Start one |
| `DELETE /instances/{id}` | Stop one |

**Files** in [`services/instances/`](../services/instances)

| File | Purpose |
|---|---|
| [`app/manager.py`](../services/instances/app/manager.py) | Creates the pod, its Service and its Ingress; deletes expired ones |
| [`app/main.py`](../services/instances/app/main.py) | Routes, and a cleanup every 30 seconds |
| [`requirements.txt`](../services/instances/requirements.txt), [`Dockerfile`](../services/instances/Dockerfile) | Dependencies and image |
| [`tests/test_instances.py`](../services/instances/tests/test_instances.py) | Tests with a fake Kubernetes API |

**Design decisions**

- **No database.** Labels and annotations on the pod hold everything, so the two can never disagree.
- **Limit of 2 per team without race conditions.** Pods have fixed names, `team-<id>-1` and `team-<id>-2`. Kubernetes refuses duplicates, even for simultaneous requests.
- **One deletion removes everything.** The Service and the Ingress belong to the pod (`ownerReferences`), so Kubernetes deletes them with it.
- **Two independent timers.** The service deletes expired pods. If it is down, `activeDeadlineSeconds` makes Kubernetes stop them anyway.
- **Only listed images can run.** The player sends a challenge number, never an image name.
- **Random address.** Another team cannot guess the URL.
- **Separate domain** (`challenges.localhost`), so that a vulnerable page cannot touch the platform's cookies.

**What locks each pod down:**

| Setting | Effect |
|---|---|
| `runAsNonRoot`, user `10001` | Not root |
| `readOnlyRootFilesystem` | An attacker cannot modify the application |
| `capabilities: drop ALL` | No special kernel rights |
| `allowPrivilegeEscalation: false` | Cannot gain rights later |
| `seccompProfile: RuntimeDefault` | Dangerous system calls blocked |
| `automountServiceAccountToken: false` | No access to the Kubernetes API |
| CPU, memory and disk limits | One pod cannot exhaust the machine |

**Check**

```bash
./scripts/run-tests.sh           # all six packages must pass
```

This service needs a cluster, so it is not in Docker Compose. Its real test comes in Phase 4.

**Commit**

```bash
git add -A && git status
git commit -m "feat: add challenges and instances service"
```

---

## 7. Phase 4: Kubernetes with k3s and Helm

### Vocabulary

| Word | Meaning |
|---|---|
| Pod | One or more containers running together |
| Deployment | Keeps the requested number of pods alive |
| StatefulSet | The same, for applications with a disk (databases) |
| Service | Stable internal address in front of pods |
| Ingress / IngressRoute | Routing rule from outside to a Service |
| Namespace | Separate area of the cluster |
| Secret / ConfigMap | Sensitive / ordinary configuration |
| NetworkPolicy | Firewall rule between pods |
| RBAC (Role, RoleBinding) | Who can do what in the Kubernetes API |
| HPA | Adds or removes pods according to CPU usage |
| Helm chart | Package of all these files, with variables |

### 4.1 Install k3s and Helm

**Goal:** a small Kubernetes cluster, reachable only from your machine.

**Files**

| File | Purpose |
|---|---|
| [`scripts/k3s-install.sh`](../scripts/k3s-install.sh) | Installs k3s and Helm at fixed versions, creates the kubeconfig |
| [`deploy/k3s/traefik-nodeport.yaml`](../deploy/k3s/traefik-nodeport.yaml) | Exposes Traefik on port `30080` |

**Design decisions**

- `nodeport-addresses=127.0.0.0/8` opens the port on loopback only, and `--disable=servicelb` prevents publishing on all interfaces. The vulnerable challenges are therefore not reachable from your network.
- `--secrets-encryption` encrypts Kubernetes Secrets on disk.
- The Helm download is verified against a known checksum.

The script runs the official k3s installer as root, so read it before running it:

```bash
docker compose stop              # frees memory, keeps the data
less scripts/k3s-install.sh
./scripts/k3s-install.sh
echo 'export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml' >> ~/.zshrc    # ~/.bashrc with bash
source ~/.zshrc
```

**Check**

```bash
kubectl get nodes                # STATUS must be Ready
kubectl get pods -A              # everything Running or Completed
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:30080     # 404: Traefik answers, no route yet
```

### 4.2 Write the Helm chart

**Goal:** describe the whole platform in one installable package.

To start, create `deploy/helm/ctf-platform/` with the `templates/` and `files/` folders. Do not use `helm create`: it generates many files that you would have to delete.

**Files** in [`deploy/helm/ctf-platform/`](../deploy/helm/ctf-platform), in the order to write them

| File | Purpose |
|---|---|
| [`Chart.yaml`](../deploy/helm/ctf-platform/Chart.yaml) | Name and version |
| [`values.yaml`](../deploy/helm/ctf-platform/values.yaml) | All settings: images, limits, who may talk to whom |
| [`templates/_helpers.tpl`](../deploy/helm/ctf-platform/templates/_helpers.tpl) | Reusable blocks: security settings, secrets |
| [`templates/postgres.yaml`](../deploy/helm/ctf-platform/templates/postgres.yaml) | Database |
| [`templates/redis.yaml`](../deploy/helm/ctf-platform/templates/redis.yaml) | Cache and scores |
| [`templates/rabbitmq.yaml`](../deploy/helm/ctf-platform/templates/rabbitmq.yaml) | Messages |
| [`templates/keycloak.yaml`](../deploy/helm/ctf-platform/templates/keycloak.yaml) | Login |
| [`templates/services.yaml`](../deploy/helm/ctf-platform/templates/services.yaml) | The five microservices, in one loop, with autoscaling |
| [`templates/frontend.yaml`](../deploy/helm/ctf-platform/templates/frontend.yaml) | Website |
| [`templates/ingress.yaml`](../deploy/helm/ctf-platform/templates/ingress.yaml) | Routes, the same as in Compose |
| [`templates/network-policies.yaml`](../deploy/helm/ctf-platform/templates/network-policies.yaml) | Firewall between the platform's services |
| [`templates/challenges-namespace.yaml`](../deploy/helm/ctf-platform/templates/challenges-namespace.yaml) | The isolated area for vulnerable pods |

**Design decisions**

- **No secret in the chart.** It reads an existing Secret, `ctf-secrets`, created from `.env` by the deployment script.
- **Migrations run in an init container**, before the service starts. A PostgreSQL lock makes several replicas wait for each other (see [`migrations/env.py`](../services/teams/migrations/env.py)).
- **Keycloak's admin console is not exposed.** Only the login pages have a route.

### 4.3 Understand the isolation

This is the heart of the project: assume that a player takes full control of their challenge pod, then make that useless.

| Layer | Protection |
|---|---|
| Network | `default-deny` blocks everything; the only exception is Traefik to port `8080`. No outgoing traffic, not even DNS |
| Admission | Pod Security `restricted`: Kubernetes itself refuses root or privileged pods |
| Permissions | The Instances service can only create, list and delete pods, and create Services and Ingresses, in the `challenges` namespace. It uses a `Role`, never a `ClusterRole` |
| Resources | `ResourceQuota`: 10 pods at most, with total CPU and memory limits |
| Time | 30 minutes |

In the platform's own namespace, the `network` section of [`values.yaml`](../deploy/helm/ctf-platform/values.yaml) lists who may contact whom, and the NetworkPolicies are generated from it. For example, Scoreboard cannot reach PostgreSQL, because it never needs to.

### 4.4 Validate the chart

```bash
helm lint deploy/helm/ctf-platform
helm template ctf deploy/helm/ctf-platform --namespace ctf | less      # read the generated YAML
```

### 4.5 Deploy

**File:** [`scripts/k8s-deploy.sh`](../scripts/k8s-deploy.sh)

```bash
chmod +x scripts/*.sh scripts/*.py
./scripts/k8s-deploy.sh
```

What it does:

1. Builds the 10 images with a new tag, based on the date. With an unchanged tag, Kubernetes would keep the old pods.
2. Loads them into k3s, which does not see Docker's images. This step asks for your sudo password.
3. Creates the `ctf` namespace and the `ctf-secrets` Secret from `.env`.
4. Runs `helm upgrade --install` and waits until everything is ready.

The first deployment downloads about 5 minutes of images on a normal connection. To follow it from a second terminal:

```bash
kubectl -n ctf get pods -w
```

**Check:** 10 pods, all `1/1 Running`.

```bash
kubectl -n ctf get pods
helm -n ctf list                 # STATUS: deployed
```

A few `BackOff` or `Unhealthy` events during startup are normal: the migrations retry until PostgreSQL has been downloaded.

### 4.6 Attack your own platform

**File:** [`scripts/verify-k8s.py`](../scripts/verify-k8s.py)

```bash
./scripts/verify-k8s.py
```

**Check:** it must end with `Kubernetes deployment verified.` It performs:

| Section | Tests |
|---|---|
| End-to-end | The full user journey, on k3s |
| Challenge instances | Starts and solves the 3 challenges, submits the flags, checks the limit of 2, and that another team cannot stop your instance |
| Attack from a pod | Tries to reach PostgreSQL, Redis, RabbitMQ, Keycloak, Teams, the Kubernetes API, the kubelet, another team's pod, the Internet and DNS. Everything must be blocked |
| Inside the pod | Not root, no capability, read-only filesystem, no Kubernetes token |
| Permissions | The Instances service cannot read secrets, run commands in pods or create Deployments |
| Expiry | An expired instance and its address are deleted |

It also has a **control test**: Teams *can* reach PostgreSQL. Without it, a broken test would look like perfect isolation.

**Try it in the browser:** open <http://ctf.localhost:30080>, log in as `player1`, create a team if you do not have one, and click **Start instance**.

**Commit, only after the check passes**

```bash
git add -A && git status
git commit -m "feat: add hardened k3s deployment"
git push origin main
```

---

## 8. Phase 5: CI/CD and monitoring

### 5.1 Continuous integration with GitHub Actions

**Goal:** every push is tested and scanned automatically, and only code that passes becomes published images.

**Files**

| File | Purpose |
|---|---|
| [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | The pipeline |
| [`scripts/ci-tools.sh`](../scripts/ci-tools.sh) | Installs the scanners at fixed versions, after checking their checksums |

| Job | What it does | Blocks when |
|---|---|---|
| `tests` | Unit tests of the six packages | A test fails |
| `secrets` | Gitleaks on the whole Git history | A secret is found |
| `code-analysis` | Semgrep on the code | A finding has the `ERROR` level |
| `helm-chart` | `helm lint`, then kubeconform on the generated YAML | The chart is invalid |
| `end-to-end` | Starts the real stack, runs `verify-stack.sh`, solves the challenges | Any check fails |
| `images` | Builds the 10 images, scans them with Trivy, publishes them to GHCR | A CRITICAL vulnerability has a fix available |
| `release` | Updates the branch `deploy` ([step 5.2](#52-continuous-deployment-with-argo-cd)) | The branch was changed by someone else |

The first five run in parallel; `images` runs only if they all pass, then `release`. Pull requests go through everything except the publication and `release`.

**Design decisions**

- **Everything is pinned.** Actions are fixed by commit and tools by checksum, because a version tag can be moved by an attacker. Only GitHub's own actions are used.
- **Minimal rights.** The pipeline can only read the code, except the `images` job, which can also write packages, and the `release` job, which can write to the repository.
- **The image tag is the commit id**, so a running image always leads back to its exact code.
- **Challenge images are scanned but never blocked:** they are vulnerable on purpose.
- **No secret to configure.** GitHub provides a temporary token for GHCR, and `.env` is generated for each run.

**Commands**

```bash
chmod +x scripts/ci-tools.sh
git add -A && git status
git commit -m "ci: add test, scan and image pipeline"
git push origin main
```

**Check:** in the **Actions** tab on GitHub, all jobs must be green. The 10 images then appear under **Packages** on the account's page.

### 5.2 Continuous deployment with Argo CD

**Goal:** the cluster follows Git. Nobody deploys by hand, and a manual change is undone.

| Word | Meaning |
|---|---|
| GitOps | Git describes the desired state; a program in the cluster applies it |
| Argo CD | That program |
| Application | What to deploy: a repository, a branch, a folder, a namespace |
| Sync | Making the cluster identical to Git |

**The path of a change**

1. You push to `main`. CI tests, scans and publishes the images.
2. Only if everything passed, the `release` job writes the chart and the image tag to the branch `deploy`.
3. Argo CD sees the new commit within about three minutes and applies it.

**Files**

| File | Purpose |
|---|---|
| [`scripts/ci-release.sh`](../scripts/ci-release.sh) | Writes the branch `deploy`, run by CI |
| [`deploy/argocd/values.yaml`](../deploy/argocd/values.yaml) | Settings of Argo CD, reduced for 8 GB of RAM |
| [`deploy/argocd/application.yaml`](../deploy/argocd/application.yaml) | What to deploy, and what Argo CD may touch |
| [`scripts/k8s-secrets.sh`](../scripts/k8s-secrets.sh) | Creates `ctf-secrets` from `.env` |
| [`scripts/argocd-install.sh`](../scripts/argocd-install.sh) | Installs Argo CD and creates the application |
| [`scripts/verify-argocd.sh`](../scripts/verify-argocd.sh) | Checks everything |

**Design decisions**

- **A separate branch.** If Argo CD followed `main`, it would deploy commits before their tests finish. It also keeps automatic commits out of `main`. The history of `deploy` is the list of deployments.
- **Documentation does not restart the platform:** the branch changes only when the services, the frontend, the challenges or the chart change.
- **Argo CD never sees the secrets.** `ctf-secrets` stays outside Git.
- **The project `ctf` limits the application** to one repository and two namespaces.
- **The interface is not exposed.** It is reached with `kubectl port-forward`.

**1. Let CI write the branch `deploy`**

1. Write `ci-release.sh`. It puts two things on the branch: the chart, and a file `release.yaml` with the address of the images and their tag.
2. In [`ci.yml`](../.github/workflows/ci.yml), add the job `release`. It has `needs: images`, so it runs only when everything else passed, only on `main`, and it alone has `contents: write`.

```bash
chmod +x scripts/ci-release.sh
git add -A && git status
git commit -m "ci: publish releases to the branch deploy"
git push origin main
```

**Check:** when all the CI jobs are green, the branch exists and its last commit is named `deploy:` followed by the id of yours.

```bash
git fetch origin deploy
git log -1 --oneline FETCH_HEAD
git show FETCH_HEAD:chart/release.yaml
```

**2. Make the repository and the images readable**

The cluster downloads both without a password, so both must be public:

- the repository: on GitHub, **Settings**, then **General**;
- each of the 10 packages: on its page, **Package settings**, then **Change visibility**.

**Check:** this must work without being logged in. Replace the address with `registry` and `tag` from `release.yaml`:

```bash
docker logout ghcr.io
docker pull <registry>/teams:<tag>
```

**3. Describe the application**

Write `deploy/argocd/values.yaml` and `application.yaml`. **Put the address of your own repository in `application.yaml`, in both places** (`sourceRepos` and `repoURL`): with the address of this project, your cluster would deploy someone else's code.

The important settings:

| Setting | Effect |
|---|---|
| `targetRevision: deploy`, `path: chart` | Which branch and folder to follow |
| `valueFiles: [values.yaml, release.yaml]` | The chart's settings, then the image tag |
| `prune: true` | Removed from Git: removed from the cluster |
| `selfHeal: true` | Changed by hand: put back |

**4. Install**

Write the three other scripts, then:

```bash
chmod +x scripts/k8s-secrets.sh scripts/argocd-install.sh scripts/verify-argocd.sh
./scripts/argocd-install.sh             # a few minutes the first time
```

What it does:

1. Stops if the branch `deploy` does not exist.
2. Creates `ctf-secrets` from `.env`.
3. Downloads the Argo CD chart at a fixed version, verifies its checksum and installs it in the namespace `argocd`.
4. Creates the application, then waits until it is `Synced` (identical to Git) and `Healthy` (everything works).

The images built on your machine are replaced by those from CI. The data is kept.

**5. Check**

```bash
./scripts/verify-argocd.sh
./scripts/verify-k8s.py                 # after the first one, which stops the website for a few seconds
```

**Check:** they must end with `GitOps verified.` and `Kubernetes deployment verified.` The first one performs:

| Section | Tests |
|---|---|
| Git and cluster | The cluster is at the last commit of `deploy`, and the 6 applications run the images built by CI |
| A manual change is undone | It stops the website by hand, and Argo CD must start it again |
| Limits | Argo CD manages no Secret |

**6. Open the interface**

The user is `admin`. The first command prints the password; the second must stay running:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
kubectl -n argocd port-forward svc/argocd-server 8443:443
```

Then open <https://localhost:8443>. The browser warns about the certificate because Argo CD signed it itself.

**Commit, only after the check passes**

```bash
git add -A && git status
git commit -m "feat: add continuous deployment with argo CD"
git push origin main
```

**From now on, a push to `main` is a deployment.** Do not run `k8s-deploy.sh` any more: Argo CD would undo it.

### 5.3 Monitoring with Prometheus, Grafana and Loki

**Goal:** see what the platform does, and be told when something is wrong, without opening ten terminals.

| Word | Meaning |
|---|---|
| Metric | A number measured regularly, such as requests per second |
| Prometheus | Reads the metrics every 30 seconds, stores them, evaluates the alerts |
| Loki | Stores the logs |
| Alloy | Reads the logs of the pods and sends them to Loki |
| Grafana | Displays metrics and logs |

**The path of the data**

1. Each service counts its requests and shows the totals on `/metrics`. Prometheus comes to read them.
2. Each service writes its logs as usual. Alloy reads them and sends them to Loki.
3. Grafana asks Prometheus and Loki, and draws the dashboard.

**Before starting:** steps 5.1 and 5.2 must work, and `free -h` must show at least 1.5 GB in the column `available`. Monitoring uses about 800 MB.

**Files**, in the order to write them

| File | Purpose |
|---|---|
| [`services/common/ctf_common/metrics.py`](../services/common/ctf_common/metrics.py) | Adds `/metrics` to a service |
| [`services/common/tests/test_metrics.py`](../services/common/tests/test_metrics.py) | Its test |
| [`deploy/monitoring/prometheus-values.yaml`](../deploy/monitoring/prometheus-values.yaml) | Prometheus and Grafana, reduced for 8 GB of RAM |
| [`deploy/monitoring/loki-values.yaml`](../deploy/monitoring/loki-values.yaml) | Loki in a single pod |
| [`deploy/monitoring/alloy-values.yaml`](../deploy/monitoring/alloy-values.yaml) | Which logs to read and where to send them |
| [`deploy/monitoring/resources.yaml`](../deploy/monitoring/resources.yaml) | What Prometheus reads, the 6 alerts, the NetworkPolicy |
| [`deploy/monitoring/dashboard.json`](../deploy/monitoring/dashboard.json) | The "CTF Platform" dashboard |
| [`deploy/monitoring/pods-dashboard.json`](../deploy/monitoring/pods-dashboard.json) | The "Kubernetes Pods" dashboard: status, CPU, memory and restarts of each pod |
| [`scripts/monitoring-install.sh`](../scripts/monitoring-install.sh) | Installs everything |
| [`scripts/verify-monitoring.py`](../scripts/verify-monitoring.py) | Checks everything |

**Design decisions**

- **`/metrics` is not public.** Traefik routes only `/api/...`, and the NetworkPolicies let only Prometheus in from another namespace.
- **Requests are counted by route** (`/teams/{team_id}`), never by address or by user: otherwise each player would create new series and fill the memory.
- **`ctf_flag_attempts_total` counts correct and wrong flags.** With the refused requests (429), it shows someone guessing.
- **No access to the machine.** The namespace is `restricted`. Alloy reads the logs through the Kubernetes API, in two namespaces only, and node-exporter is not installed. The price: no metric for the disk, so use `df -h`.
- **Installed by a script, not by Argo CD.** It needs rights on the whole cluster, which the project `ctf` refuses on purpose.
- **Alerts are displayed, not sent.** Sending them needs Alertmanager and an address to write to.
- **Short retention:** 5 days of metrics, 3 days of logs.

**1. Add the metrics to the services**

1. Add `prometheus-fastapi-instrumentator` to `dependencies` in [`services/common/pyproject.toml`](../services/common/pyproject.toml), and its exact version to the `requirements.txt` of `common` and of the five services.
2. Write `metrics.py` and its test.
3. In the `app/main.py` of the five services, add two lines:

   ```python
   from ctf_common.metrics import add_metrics

   add_metrics(app)        # after app = FastAPI(...)
   ```

4. In [`services/submissions/app/main.py`](../services/submissions/app/main.py), create the counter `ctf_flag_attempts_total` and increase it once the attempt is saved. [`test_submissions.py`](../services/submissions/tests/test_submissions.py) checks it.

**2. Let Prometheus through the firewall**

Everything is denied by default, so without this step Prometheus reads nothing:

- in [`values.yaml`](../deploy/helm/ctf-platform/values.yaml), section `network`, add `prometheus` to the `clients` of the five services;
- in [`network-policies.yaml`](../deploy/helm/ctf-platform/templates/network-policies.yaml), add the case `prometheus`. It is in another namespace, so the rule needs a `namespaceSelector`, as for Traefik.

**3. Test, then deploy the services**

```bash
./scripts/run-tests.sh
helm lint deploy/helm/ctf-platform
git add -A && git status
git commit -m "feat: add metrics to the services"
git push origin main
```

Wait until all the CI jobs are green, then about three minutes for Argo CD.

**Check:** the new version is running when this prints lines starting with `http_` or `python_`. `Synced` and `Healthy` are not enough: the old version shows them too.

```bash
kubectl -n ctf exec deploy/teams -c teams -- python -c \
  "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/metrics').read().decode()[:600])"
```

`HTTP Error 404` means that the old version is still there: wait.

**4. Write the configuration**

Create `deploy/monitoring/` and write its four YAML files. A values file contains only what differs from the chart's defaults. To read these defaults, give Helm the address of a chart, found in `monitoring-install.sh`:

```bash
helm show values https://github.com/grafana/helm-charts/releases/download/alloy-1.17.0/alloy-1.17.0.tgz | less
```

The six alerts, in `resources.yaml`:

| Alert | Fires when |
|---|---|
| `CtfServiceDown` | A service has had no working pod for 2 minutes |
| `CtfDatabaseDown` | PostgreSQL, Redis or RabbitMQ has not been ready for 2 minutes |
| `CtfServerErrors` | More than 5% of a service's answers are errors (5xx) for 5 minutes |
| `CtfInstancesFull` | No room is left for new challenge instances for 5 minutes |
| `CtfFlagBruteforce` | More than 20 flag attempts are refused in 5 minutes |
| `MachineMemoryLow` | More than 90% of the machine's memory is used for 5 minutes |

**5. Write the dashboard**

Copy [`dashboard.json`](../deploy/monitoring/dashboard.json): nobody writes such a file by hand. To make your own, install with this one first (point 6), create a dashboard in Grafana with the queries below, export it as JSON and replace the file. Keep the `uid` `ctf-platform`, which the address and the check use.

| Panel | Query, simplified |
|---|---|
| Services answering | `count(up{job="monitoring/ctf-services"} == 1)` |
| Challenge instances | `kube_resourcequota{namespace="challenges", resource="pods", type="used"}` |
| Correct flags, last 24 h | `increase(ctf_flag_attempts_total{result="correct"}[24h])` |
| Active alerts | `count(ALERTS{alertstate="firing"})` |
| Requests per second | `sum by (service) (rate(http_requests_total[5m]))` |
| Response time, 95th percentile | `histogram_quantile(0.95, sum by (service, le) (rate(http_request_duration_seconds_bucket[5m])))` |
| Server errors per second | The same as requests, with `status=~"5.."` |
| Flag attempts | `ctf_flag_attempts_total`, and the requests with `status="429"` |
| Memory by component | `sum by (container) (container_memory_working_set_bytes{namespace="ctf"})` |
| Memory of the machine | `node_memory_working_set_bytes`, divided by the capacity of the node |
| Warnings and errors in the logs | Loki: `{namespace="ctf"} \|~ "WARN\|ERROR\|CRITICAL"` |

**6. Install**

Write the two scripts, then:

```bash
chmod +x scripts/monitoring-install.sh scripts/verify-monitoring.py
./scripts/monitoring-install.sh         # about 5 minutes the first time
kubectl -n monitoring get pods          # 6 pods, all Running
```

What it does:

1. Downloads the three charts at fixed versions and verifies their checksums. To change a version, change its address and put the result of `sha256sum` on the new file.
2. Creates the namespace `monitoring`, with Pod Security `restricted`.
3. Creates a random Grafana password, only if there is none yet.
4. Loads the two dashboards, then installs Prometheus with Grafana, the alerts, Loki and Alloy.

It can be run again safely: this is how a change in `deploy/monitoring/` is applied.

**7. Check**

```bash
./scripts/verify-monitoring.py
./scripts/verify-k8s.py                 # the platform still works, and this creates activity to look at
```

**Check:** they must end with `Monitoring verified.` and `Kubernetes deployment verified.` The first one performs:

| Section | Tests |
|---|---|
| Metrics | Prometheus reads the five services, the flag attempts and Kubernetes |
| Alerts | The 6 alerts are loaded, and none has an error |
| Logs | Loki receives the logs, without the health checks |
| Grafana | The two dashboards are installed, both sources answer, every metric query is valid |
| Private | The platform cannot reach the monitoring, and `/metrics` is not public |

**8. Open Grafana**

The user is `admin`. The first command prints the password; the second must stay running:

```bash
kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d; echo
kubectl -n monitoring port-forward svc/prometheus-grafana 3000:80
```

Then open <http://localhost:3000/d/ctf-platform> for the platform, or <http://localhost:3000/d/ctf-pods> for the pods. On the second one, the lists at the top choose the namespace and the pods.

- **What you must see:** `5` services answering, and curves after `verify-k8s.py`. "Server errors" shows `No data` when there are none.
- **The logs:** **Explore**, then **Loki**, with a query such as `{namespace="ctf", container="submissions"}`.
- **`duplicate key` errors from PostgreSQL** are normal after `verify-k8s.py`: it tries to add challenges that already exist.

To see the alerts and their state, open <http://localhost:9090/alerts> after:

```bash
kubectl -n monitoring port-forward svc/monitoring-prometheus 9090:9090
```

**Commit, only after the check passes**

```bash
git add -A && git status
git commit -m "feat: add monitoring with prometheus, grafana and loki"
git push origin main
```

---

## 9. Daily operations

### Host the platform, then see it

Everything runs on your own machine. Run the commands from the project folder.

**A. The first time, on a new machine**

Install the tools from [step 0.1](#01-install-the-tools), then clone the repository and enter its folder. If it is your own copy, first do points 1 to 3 of [step 5.2](#52-continuous-deployment-with-argo-cd).

```bash
./step0-setup.sh                        # checks the tools, enables the Git hook
./scripts/gen-env.sh                    # creates .env with random secrets
./scripts/k3s-install.sh                # installs Kubernetes (asks for sudo)
echo 'export KUBECONFIG=$HOME/.kube/ctf-k3s.yaml' >> ~/.zshrc    # ~/.bashrc with bash
source ~/.zshrc
./scripts/argocd-install.sh             # installs Argo CD, which deploys the platform
CTF_URL=http://ctf.localhost:30080 ./scripts/seed-challenges.py    # adds the 24 challenges
./scripts/monitoring-install.sh         # installs Prometheus, Grafana and Loki
```

Run them one by one, and continue only if the previous one succeeded. Then check everything:

```bash
./scripts/verify-argocd.sh              # GitOps verified.
./scripts/verify-k8s.py                 # Kubernetes deployment verified.
./scripts/verify-monitoring.py          # Monitoring verified.
```

**B. Every other day**

There is nothing to install again: k3s starts with the machine, and the platform with it. Wait a few minutes after a boot, then:

```bash
sudo systemctl start k3s                # only if you had stopped it
kubectl get pods -A                     # everything Running or Completed
kubectl -n argocd get application ctf   # Synced and Healthy
```

**C. See it in the browser**

| What | Address | User | First run |
|---|---|---|---|
| The platform | <http://ctf.localhost:30080> | `player1`, `player2` or `ctfadmin` | Nothing |
| Grafana: metrics and logs | <http://localhost:3000/d/ctf-platform> | `admin` | Command 1 |
| Argo CD: deployments | <https://localhost:8443> | `admin` | Command 2 |
| Prometheus: alerts | <http://localhost:9090/alerts> | None | Command 3 |

Each command needs its own terminal and must stay running. `Ctrl+C` closes the access, not the program:

```bash
kubectl -n monitoring port-forward svc/prometheus-grafana 3000:80            # 1
kubectl -n argocd port-forward svc/argocd-server 8443:443                    # 2
kubectl -n monitoring port-forward svc/monitoring-prometheus 9090:9090       # 3
```

To read the passwords:

```bash
grep DEV_USER_PASSWORD .env             # the platform: the same for the three users
kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d; echo
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
```

**D. Watch the dashboard move**

1. Open the platform and Grafana side by side.
2. On the platform, log in as `player1`, create a team if you do not have one, and click **Start instance**.
3. Submit a wrong flag.
4. Within about a minute, Grafana shows one more challenge instance, the requests, and the wrong flag in "Flag attempts".

To create more activity in one command: `./scripts/verify-k8s.py`. It stops the running instances of the test teams.

**E. Stop**

```bash
sudo /usr/local/bin/k3s-killall.sh      # stops everything, keeps the data
```

> These addresses work on this machine only, on purpose: the challenges are vulnerable. Do not open them to a network.

### Docker Compose

| Task | Command |
|---|---|
| Start | `docker compose up --build -d --wait traefik` |
| Status | `docker compose ps -a` |
| Logs of a service | `docker compose logs --tail 50 -f teams` |
| Stop, keep the data | `docker compose stop` |
| Delete everything, **including data** | `docker compose down -v` |

### k3s

| Task | Command |
|---|---|
| Deploy after a code change | `git push`, then Argo CD does it (without Argo CD: `./scripts/k8s-deploy.sh`) |
| State of the deployment | `kubectl -n argocd get application ctf` |
| Status | `kubectl -n ctf get pods` |
| Recent events | `kubectl -n ctf get events --sort-by=.lastTimestamp \| tail -20` |
| Logs of a service | `kubectl -n ctf logs deploy/teams --tail 50 -f` |
| Logs of a migration | `kubectl -n ctf logs deploy/teams -c migrate` |
| Why a pod does not start | `kubectl -n ctf describe pod <name>` |
| Running challenges | `kubectl -n challenges get pods` |
| Memory and CPU | `kubectl top pods -n ctf` |
| Autoscaling | `kubectl -n ctf get hpa` |
| Open Grafana | [Step 5.3](#53-monitoring-with-prometheus-grafana-and-loki), point 8 |
| Change an alert or the dashboard | Edit `deploy/monitoring/`, then `./scripts/monitoring-install.sh` and `./scripts/verify-monitoring.py` |
| Memory used by the monitoring | `kubectl top pods -n monitoring` |
| Remove the monitoring, **with its data** | `kubectl -n monitoring delete prometheus --all && helm -n monitoring uninstall alloy loki prometheus && kubectl delete namespace monitoring` |
| Deployment history | `git fetch && git log origin/deploy` (without Argo CD: `helm -n ctf history ctf`) |
| Return to a previous version | `git revert` the change on `main` and push (without Argo CD: `helm -n ctf rollback ctf <revision>`) |
| Stop using Argo CD, keep the platform | `kubectl -n argocd delete application ctf` |
| Stop k3s and all its pods | `sudo /usr/local/bin/k3s-killall.sh` |
| Start it again | `sudo systemctl start k3s` |

k3s starts automatically with the machine. Returning to a previous version does not undo database migrations.

**Start again from zero on k3s (erases all its data).** With Argo CD, delete its application first, as shown above:

```bash
helm -n ctf uninstall ctf
kubectl -n ctf delete pvc --all
./scripts/k8s-deploy.sh
```

**Remove k3s completely:** `sudo /usr/local/bin/k3s-uninstall.sh`

### The change cycle

1. Change the code and its tests.
2. `./scripts/run-tests.sh`
3. `git add`, `git status`, `git commit`, `git push`
4. Wait for CI, then for Argo CD: `kubectl -n argocd get application ctf`
5. `./scripts/verify-k8s.py`

**To change a table:** edit `app/models.py`, add a file such as `0002_...py` in `migrations/versions/`, and run `alembic check` as in [step 1.7](#17-check-phase-1). Never edit a migration that has already been deployed.

**To add a challenge to the kit:** write a function in the file of its category in `challenges/kit/`, then add the slug to `values.yaml` (`instances.kitSlugs`), `catalog.py` and `solvers.py`.

**To add a challenge with its own image:** create `challenges/<slug>/` following the [contract](#31-the-three-vulnerable-applications), then add the slug to `values.yaml` (`instances.slugs`), `ci.yml`, `build-images.sh`, `k8s-deploy.sh`, `catalog.py` and `solvers.py`.

---

## 10. Troubleshooting

### Problems we really had

| Symptom | Cause | Solution |
|---|---|---|
| `sudo: k3s: command not found` | sudo uses its own `PATH`, without `/usr/local/bin` | Call `/usr/local/bin/k3s` by its full path |
| `verify-k8s.py`: `FAIL Instances cannot create pods/exec` | Bug in the check: kubectl reads `pods/exec` as "a pod named `exec`" | Use `kubectl auth can-i create pods --subresource=exec` |
| `verify-stack.sh`: `FAIL` on read-only filesystems | Bug in the check: the write failed as expected, but `pipefail` counted it as an error | Capture the output, then compare it |
| `BackOff` on the `migrate` containers | PostgreSQL's image was still downloading | Wait: they retry by themselves |
| A commit contains unwanted files | A script ran `git add -A` and committed by itself | Never commit automatically; read `git status` first |
| Trivy found 5 fixable CRITICAL vulnerabilities in the frontend | The base image `nginx-unprivileged` had not been rebuilt for two months | Use the official `nginx` image, update its packages, and configure it to run without root |
| `verify-k8s.py`: `409 Stop another instance first` | Bug in the check: a stopped pod disappears from the API's list at once, but keeps its place until it is really gone | Wait for the pod itself with `kubectl wait --for=delete` |
| `verify-monitoring.py`: `FAIL Prometheus reads the five services` | The monitoring was installed before the version of the services with `/metrics` was deployed | Wait for CI and Argo CD, then run the check again |
| `git push`: `could not read Username` | The command ran where Git could not ask for the login | Run it in a normal terminal, with a GitHub personal access token as password |
| Docker options ignored in a test | zsh does not split variables into words like bash | Put such commands in a script starting with `#!/usr/bin/env bash` |

**The lesson:** when a security check fails, find out which side is wrong. Ask the system directly, for example the Kubernetes API, before changing either the platform or the test.

### Other likely problems

| Symptom | What to do |
|---|---|
| `kubectl` cannot connect | `echo $KUBECONFIG` must show `~/.kube/ctf-k3s.yaml`; then `systemctl status k3s` |
| Docker: `permission denied` | Run `newgrp docker`, or log out and back in |
| Pod in `ImagePullBackOff` for a `ctf-platform/...` image | The image is not in k3s: run `./scripts/k8s-deploy.sh` again |
| Pod `OOMKilled`, or a very slow machine | Not enough memory: `free -h`, and stop the Compose stack |
| `password authentication failed` | `.env` was regenerated after the database was created: put the old values back, or reset the data |
| Every API call answers `401` | The address in the browser must be exactly `PUBLIC_URL` (Compose) or `publicUrl` (Helm) |
| A change in `ctf-realm.json` has no effect | It is imported only once: change it in Keycloak, or reset the data |
| `The branch 'deploy' does not exist yet` | Look at the CI jobs on GitHub: `release` runs only if all the others are green |
| Pod in `ImagePullBackOff` for a `ghcr.io/...` image | The package is not public: change its visibility on GitHub |
| A push changes nothing on the cluster | Normal for documentation. Otherwise check CI, then `kubectl -n argocd get application ctf` |
| Every panel of Grafana is empty | `kubectl -n monitoring get pods`, then `./scripts/verify-monitoring.py`: the first `FAIL` shows which part is broken |
| `localhost:3000` does not answer | `kubectl port-forward` must stay running in its terminal |
| `429` when submitting a flag | Limit of 5 attempts per minute: wait |

**A method for any pod problem:** `get pods` (which one?), then `describe pod` (what does Kubernetes say?), then `logs` (what does the application say?).

---

## 11. Security summary and known limits

| Risk | Protection | Tested by |
|---|---|---|
| Secret pushed to GitHub | Gitleaks hook, `.gitignore`, generated `.env` | `verify-phase0.sh` |
| Flag guessing | 5 attempts per minute per team | `smoke-test.py` |
| Flag sharing between teams | Different flag for each team | `smoke-test.py` |
| Player using admin functions | Role checked in each service | `smoke-test.py` |
| One service hacked | Separate databases, NetworkPolicies | `verify-stack.sh`, `verify-k8s.py` |
| Challenge pod hacked | No network, no root, no token, 30 minutes | `verify-k8s.py` |
| Instances service hacked | Minimal Role, in one namespace | `verify-k8s.py` |
| Metrics and logs read by an attacker | Private `/metrics`, NetworkPolicies | `verify-monitoring.py` |
| Cluster exhaustion | Quota, limits | Quota and limits are set, but not load-tested |

**Known limits, to be honest about:**

- **HTTP, not HTTPS.** Acceptable on your own machine only.
- **Test accounts and the `ctf-dev-cli` client are part of the realm.** Remove them from `ctf-realm.json` before any real use.
- **One copy of each database**, and no backups.
- **Containers share the kernel of the machine.** A kernel vulnerability could allow an escape. gVisor would add a layer.
- **Autoscaling is configured but has not been load-tested.**
- **Without Argo CD, challenge images exist only in the local k3s.** If it deletes them because the disk is full, run `k8s-deploy.sh` again.
- **Argo CD is administrator of the cluster**, its default. The project `ctf` limits what the application can do, not what someone who takes control of Argo CD could do.
- **The Prometheus operator can read every Secret of the cluster**, its default. It is reachable only from the namespace `monitoring`.
- **Whoever can push to the branch `deploy` controls the platform.** Protect it like `main`.

---

## 12. How this project was really made

The code was written with an AI assistant (Claude). The project owner made the decisions, ran everything on their machine, tested, reported the errors and committed. This guide exists so that the same work can be done and understood without AI.

| Stage | Project owner | AI assistant |
|---|---|---|
| Idea | Created the repository, README and roadmap ([`steps.md`](../steps.md)) with their team | |
| Phase 0 | Wrote and ran the first setup script ([`work.md`](../work.md)), installed the tools, ran the verification | Reviewed the setup, made the hook fail closed, wrote `verify-phase0.sh` |
| First backend | Started the first containers | Wrote PostgreSQL and a first Challenges service |
| Full application | Decided to move faster with larger batches; ran the stack, reported 6 failed checks | Wrote the 5 services, the frontend and Compose; found that the 6 failures were bugs in the check |
| Challenges and k3s | Installed k3s, deployed, ran the attack tests, reported 2 problems | Wrote the challenges, the chart and the scripts; fixed the sudo path and the permission check |
| Monitoring | Asked for the installation, pushed the code | Wrote the metrics, the configuration, the dashboard and the scripts; installed and checked them on the cluster; fixed a bug in `verify-k8s.py` |
| Git | Pushed everything; reviewed and committed everything before the monitoring | Committed the monitoring, at the owner's request; never pushed |

**Main commits**

| Commit | Content |
|---|---|
| `54ad7de`, `2b2fa1b` | Initial structure |
| `0495ce0` | Secret scanning and Phase 0 verification |
| `2ed4239` | Microservices, frontend, Compose stack |
| `337c541` | Challenges and hardened k3s deployment |
| `17cc2a0` | CI pipeline |
| `93a93c3` | Continuous deployment with Argo CD |
| `d0cd110` | Metrics and monitoring |
| `3a14b14` | Fix of `verify-k8s.py` |

**Differences from this guide:** in reality, Phases 1 and 2 were written together, and the Instances service came before the challenges. The first Challenges service used a temporary admin key and a script called `verify-phase1.sh`; Keycloak and `verify-stack.sh` replaced them. The metrics and the monitoring were one commit, and the monitoring was installed while CI was still running. The guide shows the order that is easiest to follow alone.

---
kubectl -n challenges get pods -o jsonpath='{range .items[*]}{.spec.containers[0].env[?(@.name=="CHALLENGE")].value}{"  "}{.spec.containers[0].env[?(@.name=="FLAG")].value}{"\n"}{end}'

This prints the challenge name and flag for every running instance, across all teams. Players can't do this, because it needs your cluster access.

## 13. Final checklist

- [ ] `./scripts/verify-phase0.sh` ends with `Phase 0 verified.`
- [ ] `./scripts/run-tests.sh` shows `PASS` for the six packages
- [ ] `./scripts/verify-stack.sh` ends with `Stack verified.` (Compose running)
- [ ] `./scripts/test-challenges.py` shows 24 `PASS` lines
- [ ] `./scripts/verify-k8s.py` ends with `Kubernetes deployment verified.` (k3s running)
- [ ] `./scripts/verify-argocd.sh` ends with `GitOps verified.` (Argo CD installed)
- [ ] `./scripts/verify-monitoring.py` ends with `Monitoring verified.` (monitoring installed)
- [ ] `git status` is clean, and `.env` was never committed: `git log --all --oneline -- .env` prints nothing
- [ ] You can explain, without notes: why flags are not stored, what happens if RabbitMQ is down, and what an attacker can do from a challenge pod
