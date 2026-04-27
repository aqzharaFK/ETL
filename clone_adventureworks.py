

import pandas as pd
from sqlalchemy import create_engine, text, inspect
import time

# Konfigurasi
SRC_URL = "postgresql://dlhstudent:passworddlh@10.183.26.99:5432/adventureworks"
DEST_URL = "postgresql://postgres:jashujan1@localhost:5432/adventure_local"

def duplicate_database():
    try:
        print("Connecting to engines...")
        src_engine = create_engine(SRC_URL)
        dest_engine = create_engine(DEST_URL)
        inspector = inspect(src_engine)

        # Ambil semua schema kecuali yang bawaan sistem
        schemas = [s for s in inspector.get_schema_names() 
                   if s not in ['information_schema', 'pg_catalog']]
        
        print(f"Schemas found: {schemas}")

        for schema in schemas:
            print(f"\n--- Processing Schema: {schema} ---")
            
            # PERBAIKAN DI SINI: Gunakan text() dan commit()
            with dest_engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
                conn.commit() # Penting di SQLAlchemy 2.0

            tables = inspector.get_table_names(schema=schema)
            
            for table in tables:
                start_time = time.time()
                print(f"  -> Copying {schema}.{table}...", end=" ", flush=True)
                
                try:
                    # EXTRACT
                    df = pd.read_sql_table(table, src_engine, schema=schema)
                    
                    # LOAD
                    df.to_sql(table, dest_engine, schema=schema, 
                              if_exists='replace', index=False, chunksize=10000)
                    
                    duration = round(time.time() - start_time, 2)
                    print(f"Done! ({len(df)} rows in {duration}s)")
                except Exception as table_err:
                    print(f"FAILED! Skip tabel ini. Error: {table_err}")

        print("\n✅ SELESAI! Database sudah diduplikasi ke lokal.")

    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")

if __name__ == "__main__":
    duplicate_database()