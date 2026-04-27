-- ============================================================
-- 01d_create_olap_tables.sql
-- Jalankan SETELAH terkoneksi ke database: production_eff_olap
--
-- Star Schema: Fact_Production + 3 Dimension Tables
-- ============================================================
CREATE SCHEMA IF NOT EXISTS starschema;
-- ============================================================
-- 1. DIMENSION TABLES
-- ============================================================

-- ============================================================
-- Dim_Date (SCD Type 0 - Static / Generated)
-- Sumber: staging.stg_workorder.enddate
-- ============================================================
CREATE TABLE starschema.dim_date (
    date_key        INT PRIMARY KEY,
    full_date       DATE NOT NULL UNIQUE,
    day_name        VARCHAR(10) NOT NULL,
    day             SMALLINT NOT NULL,
    month_number    SMALLINT NOT NULL,
    month_name      VARCHAR(15) NOT NULL,
    quarter         SMALLINT NOT NULL,
    year            SMALLINT NOT NULL,
    is_weekend      BOOLEAN NOT NULL
);

CREATE TABLE starschema.dim_product (
    product_key         SERIAL PRIMARY KEY,
    product_id          INT NOT NULL,
    product_name        VARCHAR(100) NOT NULL,
    product_number      VARCHAR(50) NOT NULL,
    color               VARCHAR(50),
    scd_effective_date  DATE NOT NULL,
    scd_expiry_date     DATE NOT NULL DEFAULT '9999-12-31',
    scd_is_current      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE starschema.dim_scrapreason (
    scrapreason_id      INT PRIMARY KEY,
    scrapreason_name    VARCHAR(100) NOT NULL
);

-- ============================================================
-- FACT TABLE
-- ============================================================

CREATE TABLE starschema.fact_production (
    fact_id            SERIAL PRIMARY KEY,

    date_key           INT NOT NULL 
        REFERENCES starschema.dim_date(date_key),

    product_key        INT NOT NULL 
        REFERENCES starschema.dim_product(product_key),

    scrapreason_id     INT 
        REFERENCES starschema.dim_scrapreason(scrapreason_id),

    workorder_id       INT NOT NULL,

    order_qty          INT NOT NULL,
    scrapped_qty       INT NOT NULL,
    success_qty        INT NOT NULL,
    yield_rate         DECIMAL(5,2)
);

-- ============================================================
-- INDEX
-- ============================================================

CREATE INDEX idx_fact_date 
ON starschema.fact_production(date_key);

CREATE INDEX idx_fact_product 
ON starschema.fact_production(product_key);

CREATE INDEX idx_fact_scrapreason 
ON starschema.fact_production(scrapreason_id);