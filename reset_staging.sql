-- ============================================================
-- reset_staging_production.sql
-- Jalankan di database: production_eff_staging
-- Schema: staging
-- Menghapus semua data di staging tables
-- ============================================================

-- ============================================================
-- 1. TRUNCATE STAGING TABLES
-- ============================================================

TRUNCATE TABLE staging.stg_workorder CASCADE;
TRUNCATE TABLE staging.stg_product CASCADE;
TRUNCATE TABLE staging.stg_scrapreason CASCADE;

-- ============================================================
-- 2. VERIFIKASI
-- ============================================================

SELECT 'stg_workorder' AS tabel, COUNT(*) FROM staging.stg_workorder
UNION ALL
SELECT 'stg_product', COUNT(*) FROM staging.stg_product
UNION ALL
SELECT 'stg_scrapreason', COUNT(*) FROM staging.stg_scrapreason;