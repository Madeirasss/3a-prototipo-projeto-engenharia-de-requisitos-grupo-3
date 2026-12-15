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
