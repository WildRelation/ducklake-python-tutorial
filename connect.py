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

conn.execute("INSTALL ducklake")
conn.execute("INSTALL postgres")
conn.execute("LOAD ducklake")
conn.execute("LOAD postgres")
print("✓ Extensions loaded")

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
print("✓ PostgreSQL secret created")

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
print("✓ S3/Garage secret created")

conn.execute(f"""
    ATTACH 'ducklake:postgres:dbname={pg_database}' AS my_ducklake (
        DATA_PATH 's3://{s3_bucket}/'
    )
""")
print(f"✓ DuckLake attached (bucket: {s3_bucket})")

tables = conn.execute("SHOW ALL TABLES").df()
print("\n✓ Tillgängliga tabeller i DuckLake:")
print(tables)

conn.close()
print("\n✓ Anslutning stängd")
