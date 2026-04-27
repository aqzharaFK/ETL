-- ============================================================
-- reset_olap_production.sql
-- Jalankan di database: production_eff_olap
-- Schema: starschema
-- Menghapus semua data + reset sequence
-- ============================================================

-- ============================================================
-- 1. TRUNCATE FACT TABLE (karena FK ke dimensi)
-- ============================================================
TRUNCATE TABLE starschema.fact_production CASCADE;

-- ============================================================
-- 2. TRUNCATE DIMENSION TABLES
-- ============================================================
TRUNCATE TABLE starschema.dim_date CASCADE;
TRUNCATE TABLE starschema.dim_product CASCADE;
TRUNCATE TABLE starschema.dim_scrapreason CASCADE;

-- ============================================================
-- 3. RESET SEQUENCES (SERIAL)
-- ============================================================

-- dim_product (pakai SERIAL)
ALTER SEQUENCE starschema.dim_product_product_key_seq RESTART WITH 1;

-- fact_production (pakai SERIAL)
ALTER SEQUENCE starschema.fact_production_fact_id_seq RESTART WITH 1;

-- NOTE:
-- dim_scrapreason TIDAK perlu reset karena PK bukan SERIAL

-- ============================================================
-- 4. VERIFIKASI
-- ============================================================
SELECT 'dim_date' AS tabel, COUNT(*) FROM starschema.dim_date
UNION ALL
SELECT 'dim_product', COUNT(*) FROM starschema.dim_product
UNION ALL
SELECT 'dim_scrapreason', COUNT(*) FROM starschema.dim_scrapreason
UNION ALL
SELECT 'fact_production', COUNT(*) FROM starschema.fact_production;