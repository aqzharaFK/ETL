"""
etl_historical_production.py - One-Time Historical Load
======================================================
Flow:
  OLTP (adventure_local) → STAGING → OLAP (production_eff_olap)
"""

import psycopg2
import time
from datetime import datetime, timedelta, date
from config import OLTP_CONFIG, STAGING_CONFIG, OLAP_CONFIG


# ============================================================
# CONNECTION
# ============================================================
def conn_oltp():
    return psycopg2.connect(**OLTP_CONFIG)

def conn_stg():
    return psycopg2.connect(**STAGING_CONFIG)

def conn_olap():
    return psycopg2.connect(**OLAP_CONFIG)


# ============================================================
# PHASE 1: EXTRACT
# ============================================================
def run_extract():
    print("\n=== EXTRACT (OLTP → STAGING) ===")

    o_conn = conn_oltp()
    s_conn = conn_stg()
    o_cur = o_conn.cursor()
    s_cur = s_conn.cursor()

    try:
        # TRUNCATE
        s_cur.execute("TRUNCATE staging.stg_workorder CASCADE;")
        s_cur.execute("TRUNCATE staging.stg_product CASCADE;")
        s_cur.execute("TRUNCATE staging.stg_scrapreason CASCADE;")

        # WORKORDER
        o_cur.execute("""
            SELECT workorderid, productid, orderqty, scrappedqty,
                   startdate, enddate, duedate, scrapreasonid
            FROM production.workorder
        """)
        rows = o_cur.fetchall()
        s_cur.executemany("""
            INSERT INTO staging.stg_workorder
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, rows)
        print(f"  workorder: {len(rows)}")

        # PRODUCT
        o_cur.execute("""
            SELECT productid, name, productnumber, color
            FROM production.product
        """)
        rows = o_cur.fetchall()
        s_cur.executemany("""
            INSERT INTO staging.stg_product
            VALUES (%s,%s,%s,%s)
        """, rows)
        print(f"  product: {len(rows)}")

        # SCRAPREASON
        o_cur.execute("""
            SELECT scrapreasonid, name
            FROM production.scrapreason
        """)
        rows = o_cur.fetchall()
        s_cur.executemany("""
            INSERT INTO staging.stg_scrapreason
            VALUES (%s,%s)
        """, rows)
        print(f"  scrapreason: {len(rows)}")

        s_conn.commit()

    except Exception as e:
        s_conn.rollback()
        raise e
    finally:
        o_conn.close()
        s_conn.close()


# ============================================================
# PHASE 2: DIMENSIONS
# ============================================================
def load_dim_date(s_cur, o_cur):
    print("\n  [DIM_DATE]")

    s_cur.execute("""
        SELECT MIN(enddate), MAX(enddate)
        FROM staging.stg_workorder
        WHERE enddate IS NOT NULL
    """)
    min_d, max_d = s_cur.fetchone()

    if not min_d:
        return

    min_d = min_d.date()
    max_d = max_d.date()

    start = date(min_d.year - 1, 1, 1)
    end = date(max_d.year + 1, 12, 31)

    o_cur.execute("TRUNCATE starschema.dim_date CASCADE;")

    current = start
    rows = []

    while current <= end:
        rows.append((
            int(current.strftime("%Y%m%d")),
            current,
            current.strftime("%A"),
            current.day,
            current.month,
            current.strftime("%B"),
            (current.month - 1)//3 + 1,
            current.year,
            current.weekday() >= 5
        ))
        current += timedelta(days=1)

    o_cur.executemany("""
        INSERT INTO starschema.dim_date
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, rows)

    print(f"    loaded: {len(rows)}")


def load_dim_product(s_cur, o_cur):
    print("\n  [DIM_PRODUCT]")

    o_cur.execute("TRUNCATE starschema.dim_product CASCADE;")

    s_cur.execute("""
        SELECT productid, name, productnumber, color
        FROM staging.stg_product
    """)

    rows = s_cur.fetchall()

    for r in rows:
        o_cur.execute("""
            INSERT INTO starschema.dim_product
            (product_id, product_name, product_number, color,
             scd_effective_date)
            VALUES (%s,%s,%s,%s,'1900-01-01')
        """, r)

    print(f"    loaded: {len(rows)}")


def load_dim_scrap(s_cur, o_cur):
    print("\n  [DIM_SCRAP]")

    o_cur.execute("TRUNCATE starschema.dim_scrapreason CASCADE;")

    s_cur.execute("SELECT scrapreasonid, name FROM staging.stg_scrapreason")
    rows = s_cur.fetchall()

    o_cur.executemany("""
        INSERT INTO starschema.dim_scrapreason
        VALUES (%s,%s)
    """, rows)

    print(f"    loaded: {len(rows)}")


def run_dim():
    print("\n=== DIMENSION LOAD ===")

    s_conn = conn_stg()
    o_conn = conn_olap()

    s_cur = s_conn.cursor()
    o_cur = o_conn.cursor()

    try:
        load_dim_date(s_cur, o_cur)
        load_dim_product(s_cur, o_cur)
        load_dim_scrap(s_cur, o_cur)

        o_conn.commit()

    except Exception as e:
        o_conn.rollback()
        raise e
    finally:
        s_conn.close()
        o_conn.close()


# ============================================================
# PHASE 3: FACT
# ============================================================
def run_fact():
    print("\n=== FACT LOAD ===")

    s_conn = conn_stg()
    o_conn = conn_olap()

    s_cur = s_conn.cursor()
    o_cur = o_conn.cursor()

    try:
        o_cur.execute("TRUNCATE starschema.fact_production CASCADE;")

        # lookup
        o_cur.execute("SELECT product_id, product_key FROM starschema.dim_product")
        product_lk = dict(o_cur.fetchall())

        s_cur.execute("""
            SELECT workorderid, productid, orderqty,
                   scrappedqty, enddate, scrapreasonid
            FROM staging.stg_workorder
            WHERE enddate IS NOT NULL
        """)

        rows = s_cur.fetchall()

        fact_rows = []

        for r in rows:
            wo, pid, oq, sq, ed, sr = r

            pk = product_lk.get(pid)
            if not pk:
                continue

            dk = int(ed.strftime("%Y%m%d"))

            success = oq - sq
            yield_rate = (success * 100 / oq) if oq else 0

            fact_rows.append((
                dk, pk, sr, wo, oq, sq, success, yield_rate
            ))

        o_cur.executemany("""
            INSERT INTO starschema.fact_production
            (date_key, product_key, scrapreason_id, workorder_id,
             order_qty, scrapped_qty, success_qty, yield_rate)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, fact_rows)

        o_conn.commit()

        print(f"    loaded: {len(fact_rows)}")

    except Exception as e:
        o_conn.rollback()
        raise e
    finally:
        s_conn.close()
        o_conn.close()


# ============================================================
# MAIN
# ============================================================
def main():
    start = time.time()

    print("=== ETL PRODUCTION HISTORICAL ===")

    run_extract()
    run_dim()
    run_fact()

    print(f"\nDONE in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()