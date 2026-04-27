-- ============================================================
-- 01b_create_staging_tables_production.sql
-- Jalankan SETELAH terkoneksi ke database: adventure_local
--
-- Schema: staging
-- Tabel staging = mirror dari OLTP (hanya kolom yg dibutuhkan)
-- Sumber: Production schema (AdventureWorks)
-- ============================================================

-- ============================================================
-- 1. Dari Schema: Production (CORE FACT SOURCE)
-- ============================================================

-- WorkOrder (sumber utama Fact_Production)
CREATE TABLE staging.stg_workorder (
    workorderid        INT PRIMARY KEY,
    productid          INT,
    orderqty           INT,
    scrappedqty        SMALLINT,
    startdate          TIMESTAMP,
    enddate            TIMESTAMP,
    duedate            TIMESTAMP,
    scrapreasonid      INT
);

-- ============================================================
-- 2. Dari Schema: Production (Dim_Product)
-- ============================================================

CREATE TABLE staging.stg_product (
    productid          INT PRIMARY KEY,
    name               VARCHAR(100),
    productnumber      VARCHAR(50),
    color              VARCHAR(50)
);

-- ============================================================
-- 3. Dari Schema: Production (Dim_ScrapReason)
-- ============================================================

CREATE TABLE staging.stg_scrapreason (
    scrapreasonid      INT PRIMARY KEY,
    name               VARCHAR(100)
);