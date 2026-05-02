import os
import duckdb
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

aws_access_key   = os.getenv('AWS_ACCESS_KEY_ID')
aws_secret_key   = os.getenv('AWS_SECRET_ACCESS_KEY')
aws_endpoint_url = os.getenv('AWS_ENDPOINT_URL')
aws_region       = os.getenv('AWS_DEFAULT_REGION')
s3_bucket        = os.getenv('S3_BUCKET')

pg_host     = os.getenv('PGHOST')
pg_port     = os.getenv('PGPORT')
pg_database = os.getenv('PGDATABASE')
pg_user     = os.getenv('PGUSER')
pg_password = os.getenv('PGPASSWORD')

try:
    conn = duckdb.connect()

    conn.execute("INSTALL postgres")
    conn.execute("LOAD postgres")
    print("✓ PostgreSQL extension loaded")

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

    conn.execute(f"""
        ATTACH 'dbname={pg_database} host={pg_host} port={pg_port} user={pg_user} password={pg_password}'
        AS pg_catalog (TYPE postgres)
    """)
    print("✓ PostgreSQL catalog attached")

    result = conn.execute(
        "SELECT * FROM pg_catalog.information_schema.tables LIMIT 5"
    ).df()
    print("\n✓ Data retrieved from PostgreSQL:")
    print(result)

    conn.close()
    print("\n✓ Connection closed successfully")

except Exception as e:
    print(f"✗ Error: {e}")
