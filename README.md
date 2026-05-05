# DuckLake Python Tutorial

Steg-för-steg guide för att ansluta till DuckLake via Python på en KTH Cloud-deployment.

**Krav:** En aktiv nyckel (`.env`) — hämtas från [ducklake-access-manager.app.cloud.cbh.kth.se](https://ducklake-access-manager.app.cloud.cbh.kth.se/)

> **OBS — Linux-distribution:** Det går att välja olika Linux-distributioner när du skapar en deployment på KTH Cloud. Det här tutorialet är skrivet för **Ubuntu** och använder `apt` som pakethanterare. Använder du en annan distro (t.ex. Fedora, Debian, Arch) kan kommandona för att installera paket se annorlunda ut.

---

## Hur DuckLake fungerar

DuckLake kombinerar två komponenter:

- **PostgreSQL (ducklake-catalog)** — lagrar metadata: vilka tabeller som finns, schemat, partitionering
- **Garage S3 (ducklake-garage)** — lagrar själva datan som Parquet-filer i din bucket

DuckDB läser metadata från PostgreSQL och hämtar sedan datafiler direkt från din tilldelade S3-bucket. Det är därför viktigt att du använder DuckLake-extensionen — kopplar du rakt mot PostgreSQL ser du bara metadata, inte den faktiska datan, och bucket-isoleringen fungerar inte.

```
Din kod (DuckDB + ducklake-extension)
    │
    ├── PostgreSQL (ducklake-catalog) — metadata: tabeller, schema
    └── Garage S3  (ducklake-garage)  — data: Parquet-filer i din bucket
```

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

Verifiera installationen:

```bash
python3 --version
pip3 --version
```

### Skapa en virtuell miljö (god praxis)

```bash
python3 -m venv venv
source venv/bin/activate
```

> Din prompt ska nu börja med `(venv)` vilket visar att miljön är aktiv.

---

## Steg 4 — Installera bibliotek

```bash
pip3 install duckdb pandas python-dotenv
```

| Bibliotek | Syfte |
|---|---|
| `duckdb` | Analytisk databas-motor med DuckLake-stöd |
| `pandas` | Datahantering och visning av resultat |
| `python-dotenv` | Läser `.env`-filer |

> `psycopg2` behövs inte — DuckLake-extensionen hanterar PostgreSQL-anslutningen internt.

---

## Steg 5 — Konfigurera anslutning

### 5a. Skapa en `.env`-fil

Kopiera värdena från det genererade DuckDB-scriptet i access-managern och lägg in dem i en `.env`-fil:

```env
# --- S3/Garage-uppgifter ---
AWS_ACCESS_KEY_ID=GKxxxxxxxxxxxxxxxx
AWS_SECRET_ACCESS_KEY=ditt-hemliga-nyckel
# Viktigt: host:port utan protokoll (ingen https://)
AWS_ENDPOINT_URL=ducklake-garage:3900
AWS_DEFAULT_REGION=garage
# Bucket-namnet varierar — se vilket namn du fick tilldelat i access-managern
S3_BUCKET=<ditt-bucket-namn>

# --- PostgreSQL-katalog ---
PGHOST=ducklake-catalog
PGPORT=5432
PGDATABASE=ducklake
PGUSER=dl_ro_xxxxxxxx
PGPASSWORD=ditt-lösenord
```

> **Viktigt — endpoint-format:** `AWS_ENDPOINT_URL` ska vara `host:port` utan protokoll. Skriv `ducklake-garage:3900`, inte `https://ducklake-garage:3900`. DuckDB lägger till protokoll baserat på `USE_SSL`-inställningen.

> **Säkerhet:** Lägg till `.env` i din `.gitignore` så att nycklar aldrig pushas till Git.

### 5b. Anslutningsskript

Skriptet `connect.py` i det här repot ansluter till DuckLake i fyra steg:

```python
import os
import duckdb
from dotenv import load_dotenv

load_dotenv()

key_id      = os.getenv('AWS_ACCESS_KEY_ID')
secret_key  = os.getenv('AWS_SECRET_ACCESS_KEY')
endpoint    = os.getenv('AWS_ENDPOINT_URL')   # host:port, ingen https://
region      = os.getenv('AWS_DEFAULT_REGION')
s3_bucket   = os.getenv('S3_BUCKET')

pg_host     = os.getenv('PGHOST')
pg_port     = os.getenv('PGPORT', '5432')
pg_database = os.getenv('PGDATABASE')
pg_user     = os.getenv('PGUSER')
pg_password = os.getenv('PGPASSWORD')

conn = duckdb.connect()

# Steg 1: Ladda DuckLake- och PostgreSQL-extension
conn.execute("INSTALL ducklake")
conn.execute("INSTALL postgres")
conn.execute("LOAD ducklake")
conn.execute("LOAD postgres")

# Steg 2: Skapa PostgreSQL-hemlighet (katalogen)
conn.execute(f"""
    CREATE OR REPLACE SECRET pg_secret (
        TYPE postgres,
        HOST '{pg_host}',
        PORT {pg_port},
        DATABASE '{pg_database}',
        USER '{pg_user}',
        PASSWORD '{pg_password}'
    )
""")

# Steg 3: Skapa S3/Garage-hemlighet
# URL_STYLE 'path' och USE_SSL false krävs för Garage
conn.execute(f"""
    CREATE OR REPLACE SECRET garage_secret (
        TYPE s3,
        PROVIDER config,
        KEY_ID '{key_id}',
        SECRET '{secret_key}',
        REGION '{region}',
        ENDPOINT '{endpoint}',
        URL_STYLE 'path',
        USE_SSL false
    )
""")

# Steg 4: Koppla DuckLake mot din bucket
# DATA_PATH styr vilken bucket som används — det är här bucket-isoleringen sker
conn.execute(f"""
    ATTACH 'ducklake:postgres:dbname={pg_database}' AS my_ducklake (
        DATA_PATH 's3://{s3_bucket}/'
    )
""")

# Lista tillgängliga tabeller
tables = conn.execute("SHOW ALL TABLES").df()
print(tables)

conn.close()
```

### 5c. Kör skriptet

```bash
python3 connect.py
```

---

## Steg 6 — Fråga data

När anslutningen fungerar frågar du tabeller via prefixet `my_ducklake`:

```python
# Lista alla tillgängliga tabeller
conn.execute("SHOW ALL TABLES").df()

# Hämta de första raderna ur en tabell
df = conn.execute("SELECT * FROM my_ducklake.titanic LIMIT 10").df()
print(df)

# Aggregering
conn.execute("""
    SELECT survived, COUNT(*) AS antal
    FROM my_ducklake.titanic
    GROUP BY survived
""").df()
```

> Tabellnamnen beror på vad som finns i din bucket. Kör `SHOW ALL TABLES` för att se vad som är tillgängligt.

---

## Felsökning

| Fel | Möjlig orsak | Åtgärd |
|---|---|---|
| `ModuleNotFoundError` | Saknat paket | `pip3 install duckdb pandas python-dotenv` |
| `Extension "ducklake" not found` | Gammal DuckDB-version | `pip3 install --upgrade duckdb` |
| `Connection refused` | Fel `PGHOST` eller körs lokalt | Skriptet måste köras inifrån KTH Cloud-clustret |
| `AuthorizationHeaderMalformed` | `AWS_ENDPOINT_URL` har `https://`-prefix | Ta bort protokollet — bara `host:port` |
| `InvalidSignatureError` | Fel `AWS_DEFAULT_REGION` | Ska vara `garage`, inte `us-east-1` |
| `NoSuchBucket` | Fel `S3_BUCKET`-namn | Kontrollera exakt bucket-namn i access-managern |
| `No tables found` | Rätt anslutning men bucket är tom | Kontakta kursadministratören |

### Vanligaste misstaget — fel anslutningsmetod

Det räcker inte att koppla mot PostgreSQL direkt. Följande kod kopplar **förbi** DuckLake och ger samma resultat oavsett vilken bucket du har tillgång till:

```python
# FEL — kopplar rakt mot PostgreSQL, bucket-tilldelning spelar ingen roll
conn.execute(f"""
    ATTACH 'dbname={pg_database} host={pg_host} ...' AS pg_catalog (TYPE postgres)
""")
conn.execute("SELECT * FROM pg_catalog.information_schema.tables")
```

Använd alltid DuckLake-connectorn med `ducklake:postgres:dbname=...` och `DATA_PATH 's3://{bucket}/'`.
