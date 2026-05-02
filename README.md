# DuckLake Python Tutorial

Steg-för-steg guide för att ansluta till DuckLake via Python på en KTH Cloud-deployment.

**Krav:** En aktiv nyckel (`.env`) — hämtas från [ducklake-access-manager.app.cloud.cbh.kth.se](https://ducklake-access-manager.app.cloud.cbh.kth.se/)

> **OBS — Linux-distribution:** Det går att välja olika Linux-distributioner när du skapar en deployment på KTH Cloud. Det här tutorialet är skrivet för **Ubuntu** och använder `apt` som pakethanterare. Använder du en annan distro (t.ex. Fedora, Debian, Arch) kan kommandona för att installera paket se annorlunda ut.

---

## Steg 1 — Skapa SSH-nyckel och lägg till din KTH Cloud-profil

Generera ett SSH-nyckelpar lokalt:

```bash
ssh-keygen -t ed25519 -C "din@epost.se"
```

Kopiera den publika nyckeln:

```bash
cat ~/.ssh/id_ed25519.pub
```

Lägg till nyckeln i din KTH Cloud-profil under **Settings → SSH Keys**.

---

## Steg 2 — Anslut till din deployment

Öppna din deployment via SSH i valfritt verktyg:

- **VS Code** — Remote-SSH extension (`Ctrl+Shift+P` → `Remote-SSH: Connect to Host`)
- **Terminal** — `ssh <användarnamn>@<din-server-ip>`
- **IntelliJ** — Tools → SSH Sessions

Se till att du använder **bash** som shell.

---

## Steg 3 — Uppdatera OS och installera Python

Uppdatera paketlistan och installera Python 3:

```bash
sudo apt update
sudo apt install python3 python3-pip
```

> **OBS:** Använd `python3` och `pip3` — inte `python` eller `pip`. Det kan leda till att äldre versioner (Python 2) laddas ner.

Verifiera installationen:

```bash
python3 --version
pip3 --version
```

### Skapa en virtuell miljö (god praxis)

Isolera dina beroenden med en virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

> Din prompt ska nu börja med `(venv)` vilket visar att miljön är aktiv.

---

## Steg 4 — Installera bibliotek

```bash
pip3 install duckdb pandas numpy python-dotenv psycopg2-binary
```

| Bibliotek | Syfte |
|---|---|
| `duckdb` | Analytisk databas-motor |
| `pandas` | Datahantering |
| `numpy` | Numeriska beräkningar |
| `python-dotenv` | Läser `.env`-filer |
| `psycopg2-binary` | PostgreSQL-koppling |

---

## Steg 5 — Konfigurera anslutning

### 5a. Skapa en `.env`-fil

Skapa en fil som heter `.env` i din projektkatalog och fyll i dina uppgifter från access-managern:

```env
# --- Storage Settings (S3/Garage) ---
# Ditt unika Access Key ID (t.ex. GKb...)
AWS_ACCESS_KEY_ID=<DIN_ACCESS_KEY_ID>

# Din hemliga nyckel
AWS_SECRET_ACCESS_KEY=<DIN_SECRET_ACCESS_KEY>

# URL till lagringstjänsten (t.ex. ducklake-garage:3900)
AWS_ENDPOINT_URL=<DIN_ENDPOINT_URL>

# Regionen (ofta 'garage' eller 'us-east-1')
AWS_DEFAULT_REGION=<DIN_REGION>

# Namnet på din bucket
S3_BUCKET=<DITT_BUCKET_NAMN>

# --- Catalog Settings (Postgres) ---
# Hostnamn till katalogen (t.ex. ducklake-catalog)
PGHOST=<DIN_POSTGRES_HOST>

# Port (standard är 5432)
PGPORT=5432

# Databasens namn
PGDATABASE=<DITT_DATABAS_NAMN>

# Ditt användarnamn (t.ex. dl_ro_...)
PGUSER=<DITT_ANVÄNDARNAMN>

# Ditt lösenord
PGPASSWORD=<DITT_LÖSENORD>
```

> **Säkerhet:** Lägg till `.env` i din `.gitignore` så att nycklar aldrig pushas till Git.

### 5b. Anslut till DuckLake

Skapa en fil, t.ex. `connect.py`, med följande kod:

```python
import os
import duckdb
import pandas as pd
from dotenv import load_dotenv

# Läs in miljövariabler från .env
load_dotenv()

# S3/Garage-uppgifter
aws_access_key  = os.getenv('AWS_ACCESS_KEY_ID')
aws_secret_key  = os.getenv('AWS_SECRET_ACCESS_KEY')
aws_endpoint_url = os.getenv('AWS_ENDPOINT_URL')
aws_region      = os.getenv('AWS_DEFAULT_REGION')
s3_bucket       = os.getenv('S3_BUCKET')

# PostgreSQL-uppgifter (katalog)
pg_host     = os.getenv('PGHOST')
pg_port     = os.getenv('PGPORT')
pg_database = os.getenv('PGDATABASE')
pg_user     = os.getenv('PGUSER')
pg_password = os.getenv('PGPASSWORD')

try:
    # Öppna DuckDB-anslutning
    conn = duckdb.connect()

    # Installera och ladda PostgreSQL-extension
    conn.execute("INSTALL postgres")
    conn.execute("LOAD postgres")
    print("✓ PostgreSQL extension loaded")

    # Konfigurera S3/Garage-uppgifter
    conn.execute(f"""
        CREATE SECRET (
            TYPE S3,
            KEY_ID '{aws_access_key}',
            SECRET '{aws_secret_key}',
            ENDPOINT '{aws_endpoint_url}',
            REGION '{aws_region}'
        )
    """)
    print("✓ S3/Garage credentials configured")

    # Koppla PostgreSQL-katalogen
    conn.execute(f"""
        ATTACH 'dbname={pg_database} host={pg_host} port={pg_port} user={pg_user} password={pg_password}'
        AS pg_catalog (TYPE postgres)
    """)
    print("✓ PostgreSQL catalog attached")

    # Exempelfråga — lista tabeller
    result = conn.execute(
        "SELECT * FROM pg_catalog.information_schema.tables LIMIT 5"
    ).df()
    print("\n✓ Data retrieved from PostgreSQL:")
    print(result)

    conn.close()
    print("\n✓ Connection closed successfully")

except Exception as e:
    print(f"✗ Error: {e}")
```

### 5c. Kör skriptet

```bash
python3 connect.py
```

---

## Felsökning

| Fel | Möjlig orsak |
|---|---|
| `ModuleNotFoundError` | Kör `pip3 install <paket>` eller aktivera venv |
| `Connection refused` | Fel `PGHOST` eller `PGPORT` i `.env` |
| `InvalidSignatureError` | Fel `AWS_ACCESS_KEY_ID` eller `AWS_SECRET_ACCESS_KEY` |
| `NoSuchBucket` | Fel `S3_BUCKET`-namn i `.env` |
