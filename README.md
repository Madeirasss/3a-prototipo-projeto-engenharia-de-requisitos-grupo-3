# GIC

## Perfis

- **Jornalista:** envia conteúdos e gere fontes anónimas.
- **Editor de imagem/vídeo:** edita conteúdos aprovados e cria versões derivadas.
- **Verificador:** analisa, aprova, rejeita ou devolve conteúdos.
- **Editor responsável:** organiza peças e autoriza publicações.
- **Administrador:** gere utilizadores, configurações e auditoria.
- **Arquivo:** consulta conteúdos publicados ou arquivados.
- **Direção:** consulta indicadores gerais.
- **Leitor:** consulta conteúdos publicados sem iniciar sessão.

## Executar com Docker

Instala e abre o **Docker Desktop**. Na pasta do projeto, executa:

```powershell
docker compose up --build
```

Abre http://localhost:3000. Para parar, carrega em `Ctrl+C`.

## Executar sem Docker

### Windows (PowerShell)

No PowerShell, instala **PostgreSQL 16**, **Python 3.12**, **uv** e **Node.js LTS**:

```powershell
winget install --id PostgreSQL.PostgreSQL.16 --exact
winget install --id Python.Python.3.12 --exact
winget install --id astral-sh.uv --exact
winget install --id OpenJS.NodeJS.LTS --exact
```

Fecha e volta a abrir o PowerShell. Na pasta do projeto, segue os passos abaixo.

Na primeira utilização, na pasta do projeto:

```powershell
initdb -D .local_pgdata -U gic_user --auth=trust --encoding=UTF8 --locale=C
```

Abre três terminais PowerShell na pasta do projeto.

**Terminal 1 — Base de dados:**

```powershell
postgres -D .local_pgdata -p 5433 -k .
```

**Terminal 2 — Backend:**

```powershell
createdb -h 127.0.0.1 -p 5433 -U gic_user gic_db
cd backend
uv sync --python 3.12 --extra dev
$env:DATABASE_URL="postgresql+psycopg://gic_user:gic_dev_password_change_me@127.0.0.1:5433/gic_db"
$env:STORAGE_ROOT="../.local_storage"
$env:HF_HOME="../.local_hf_cache"
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Nas utilizações seguintes, ignora `initdb`, `createdb`, `uv sync` e `npm ci`.

**Terminal 3 — Site:**

```powershell
cd frontend
npm ci
npm run dev
```

Abre http://localhost:5173. Mantém os três terminais abertos.

### macOS (Terminal)

Instala o [Homebrew](https://brew.sh/), caso ainda não o tenhas, e depois instala **PostgreSQL 16**, **Python 3.12**, **uv** e **Node.js LTS**:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install postgresql@16 python@3.12 uv node
```

Fecha e volta a abrir o Terminal. Em Mac com Apple Silicon, executa também:

```bash
echo 'export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

Em Mac com Intel, executa:

```bash
echo 'export PATH="/usr/local/opt/postgresql@16/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

Na primeira utilização, na pasta do projeto:

```bash
initdb -D .local_pgdata -U gic_user --auth=trust --encoding=UTF8 --locale=C
```

Abre três terminais do macOS na pasta do projeto.

**Terminal 1 — Base de dados:**

```bash
postgres -D .local_pgdata -p 5433
```

**Terminal 2 — Backend:**

```bash
createdb -h 127.0.0.1 -p 5433 -U gic_user gic_db
cd backend
uv sync --python 3.12 --extra dev
export DATABASE_URL="postgresql+psycopg://gic_user:gic_dev_password_change_me@127.0.0.1:5433/gic_db"
export STORAGE_ROOT="../.local_storage"
export HF_HOME="../.local_hf_cache"
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Nas utilizações seguintes, ignora `initdb`, `createdb`, `uv sync` e `npm ci`.

**Terminal 3 — Site:**

```bash
cd frontend
npm ci
npm run dev
```

Abre http://localhost:5173. Mantém os três terminais abertos.
