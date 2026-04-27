# config.py - Database connection configuration
# ================================================
# Single PostgreSQL instance, 3 databases:
#   1. adventureworks            (OLTP - sudah ada)
#   2. production_eff_staging   (Staging)
#   3. production_eff_olap     (OLAP / Star Schema)
# ================================================
import psycopg2
import pandas as pd

OLTP_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "dbname": "adventure_local",
    "user": "postgres",
    "password": "jashujan1"
}

STAGING_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "dbname": "production_eff_staging",
    "user": "postgres",
    "password": "jashujan1"
}

OLAP_CONFIG = {
    "host": "127.0.0.1",
    "port": 5432,
    "dbname": "production_eff_olap",
    "user": "postgres",
    "password": "jashujan1"
}