"""
etl_incremental_production.py - Incremental Load (WorkOrder)
============================================================
Flow:
  OLTP (adventure_local) → STAGING → OLAP (production_eff_olap)

Strategi:
  - Dim_Date        : Skip
  - Dim_Product     : SCD Type 2 (bandingkan atribut → expire + insert)
  - Dim_ScrapReason : SCD Type 1 (overwrite)
  - Fact            : Delta (berdasarkan WorkOrder baru/berubah)

Cara pakai:
  python etl_incremental_production.py
"""

import psycopg2
import time
from datetime import datetime, date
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
# HELPER: WATERMARK
# ============================================================
def get_last_load_date(cur):
    cur.execute("""
        SELECT MAX(d.full_date)
        FROM starschema.fact_production f
        JOIN starschema.dim_date d ON f.date_key = d.date_key
    """)
    r = cur.fetchone()
    return r[0] if r and r[0] else date(1900,1,1)


# ============================================================
# PHASE 1: EXTRACT (DELTA)
# ============================================================
def run_extract(last_date):
    print(f"\n=== EXTRACT since {last_date} ===")

    o = conn_oltp()
    s = conn_stg()
    oc = o.cursor()
    sc = s.cursor()

    try:
        sc.execute("TRUNCATE staging.stg_workorder CASCADE;")
        sc.execute("TRUNCATE staging.stg_product CASCADE;")
        sc.execute("TRUNCATE staging.stg_scrapreason CASCADE;")

        # DELTA WORKORDER
        oc.execute("""
            SELECT workorderid, productid, orderqty, scrappedqty,
                   startdate, enddate, duedate, scrapreasonid
            FROM production.workorder
            WHERE enddate IS NOT NULL
              AND enddate > %s
        """, (last_date,))
        wo = oc.fetchall()

        if wo:
            sc.executemany("""
                INSERT INTO staging.stg_workorder
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, wo)

        print(f"  workorder: {len(wo)}")

        # FULL small dims
        oc.execute("SELECT productid, name, productnumber, color FROM production.product")
        sc.executemany("INSERT INTO staging.stg_product VALUES (%s,%s,%s,%s)", oc.fetchall())

        oc.execute("SELECT scrapreasonid, name FROM production.scrapreason")
        sc.executemany("INSERT INTO staging.stg_scrapreason VALUES (%s,%s)", oc.fetchall())

        s.commit()
        return len(wo)

    except Exception as e:
        s.rollback()
        raise e
    finally:
        o.close()
        s.close()


# ============================================================
# PHASE 2: DIMENSIONS
# ============================================================
def incr_dim_product(sc, oc):
    print("\n[DIM_PRODUCT SCD2]")

    sc.execute("SELECT productid, name, productnumber, color FROM staging.stg_product")
    rows = sc.fetchall()

    today = date.today()
    ins, scd2, upd = 0, 0, 0

    for pid, name, num, color in rows:

        oc.execute("""
            SELECT product_key, product_name, product_number, color
            FROM starschema.dim_product
            WHERE product_id=%s AND scd_is_current=TRUE
        """, (pid,))
        ex = oc.fetchone()

        if ex is None:
            oc.execute("""
                INSERT INTO starschema.dim_product
                (product_id, product_name, product_number, color, scd_effective_date)
                VALUES (%s,%s,%s,%s,%s)
            """, (pid, name, num, color, today))
            ins += 1

        else:
            key, oname, onum, ocolor = ex

            if (oname != name) or (onum != num) or (ocolor != color):
                # expire
                oc.execute("""
                    UPDATE starschema.dim_product
                    SET scd_expiry_date=%s, scd_is_current=FALSE
                    WHERE product_key=%s
                """, (today, key))

                # insert new
                oc.execute("""
                    INSERT INTO starschema.dim_product
                    (product_id, product_name, product_number, color, scd_effective_date)
                    VALUES (%s,%s,%s,%s,%s)
                """, (pid, name, num, color, today))
                scd2 += 1
            else:
                upd += 1

    print(f"  new={ins}, scd2={scd2}, unchanged={upd}")


def incr_dim_scrap(sc, oc):
    print("\n[DIM_SCRAP TYPE1]")

    sc.execute("SELECT scrapreasonid, name FROM staging.stg_scrapreason")
    rows = sc.fetchall()

    ins, upd = 0, 0

    for sid, name in rows:
        oc.execute("""
            SELECT scrapreason_name
            FROM starschema.dim_scrapreason
            WHERE scrapreason_id=%s
        """, (sid,))
        ex = oc.fetchone()

        if ex is None:
            oc.execute("""
                INSERT INTO starschema.dim_scrapreason
                VALUES (%s,%s)
            """, (sid, name))
            ins += 1
        elif ex[0] != name:
            oc.execute("""
                UPDATE starschema.dim_scrapreason
                SET scrapreason_name=%s
                WHERE scrapreason_id=%s
            """, (name, sid))
            upd += 1

    print(f"  new={ins}, updated={upd}")


def run_dim():
    print("\n=== DIM LOAD ===")

    s = conn_stg()
    o = conn_olap()
    sc = s.cursor()
    oc = o.cursor()

    try:
        incr_dim_product(sc, oc)
        incr_dim_scrap(sc, oc)

        o.commit()

    except Exception as e:
        o.rollback()
        raise e
    finally:
        s.close()
        o.close()


# ============================================================
# PHASE 3: FACT
# ============================================================
def run_fact():
    print("\n=== FACT LOAD ===")

    s = conn_stg()
    o = conn_olap()
    sc = s.cursor()
    oc = o.cursor()

    try:
        sc.execute("SELECT COUNT(*) FROM staging.stg_workorder")
        if sc.fetchone()[0] == 0:
            print("  no new data")
            return

        # lookup
        oc.execute("""
            SELECT product_id, product_key
            FROM starschema.dim_product
            WHERE scd_is_current=TRUE
        """)
        product_lk = dict(oc.fetchall())

        sc.execute("""
            SELECT workorderid, productid, orderqty,
                   scrappedqty, enddate, scrapreasonid
            FROM staging.stg_workorder
            WHERE enddate IS NOT NULL
        """)

        rows = sc.fetchall()

        # delete existing
        wo_ids = list(set(r[0] for r in rows))
        if wo_ids:
            fmt = ",".join(["%s"]*len(wo_ids))
            oc.execute(f"""
                DELETE FROM starschema.fact_production
                WHERE workorder_id IN ({fmt})
            """, wo_ids)

        fact_rows = []

        for wo, pid, oq, sq, ed, sr in rows:

            pk = product_lk.get(pid)
            if not pk:
                continue

            dk = int(ed.strftime("%Y%m%d"))
            success = oq - sq
            yield_rate = (success*100/oq) if oq else 0

            fact_rows.append((
                dk, pk, sr, wo, oq, sq, success, yield_rate
            ))

        oc.executemany("""
            INSERT INTO starschema.fact_production
            (date_key, product_key, scrapreason_id, workorder_id,
             order_qty, scrapped_qty, success_qty, yield_rate)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, fact_rows)

        o.commit()

        print(f"  inserted: {len(fact_rows)}")

    except Exception as e:
        o.rollback()
        raise e
    finally:
        s.close()
        o.close()


# ============================================================
# MAIN
# ============================================================
def main():
    print("=== INCREMENTAL ETL (PRODUCTION) ===")

    o = conn_olap()
    cur = o.cursor()
    last = get_last_load_date(cur)
    cur.close()
    o.close()

    print(f"Last load: {last}")

    new_rows = run_extract(last)
    run_dim()

    if new_rows > 0:
        run_fact()
    else:
        print("No new fact data")

    print("DONE")


if __name__ == "__main__":
    main()