-- FuelFinder ADB verification. SELECT only; run as ADMIN or FUELFINDER_APP.
-- Execute a selected statement, or the whole file using Run Script (F5).

-- 1. Expected counts: 25 / 6 / 88 / 32319 / 0 / 0 / 0 after initial transfer.
SELECT 'STATIONS' AS table_name, COUNT(*) AS row_count FROM FUELFINDER_APP.STATIONS
UNION ALL SELECT 'FUEL_TYPES', COUNT(*) FROM FUELFINDER_APP.FUEL_TYPES
UNION ALL SELECT 'STATION_FUEL_TYPES', COUNT(*) FROM FUELFINDER_APP.STATION_FUEL_TYPES
UNION ALL SELECT 'PRICE_RECORDS', COUNT(*) FROM FUELFINDER_APP.PRICE_RECORDS
UNION ALL SELECT 'APP_USERS', COUNT(*) FROM FUELFINDER_APP.APP_USERS
UNION ALL SELECT 'USER_SESSIONS', COUNT(*) FROM FUELFINDER_APP.USER_SESSIONS
UNION ALL SELECT 'USER_PREFERENCES', COUNT(*) FROM FUELFINDER_APP.USER_PREFERENCES;

-- 2. P=primary key, R=foreign key, U=unique, C=check/NOT NULL.
-- Expected: ENABLED and VALIDATED for the application's constraints.
SELECT table_name, constraint_name, constraint_type, status, validated
FROM all_constraints
WHERE owner = 'FUELFINDER_APP'
ORDER BY table_name, constraint_type, constraint_name;

-- 3. Expected: VALID indexes, including PK/unique backing indexes.
SELECT table_name, index_name, uniqueness, status
FROM all_indexes
WHERE table_owner = 'FUELFINDER_APP' AND owner = 'FUELFINDER_APP'
ORDER BY table_name, index_name;

-- 4. Expected: five ID Identity columns (not sessions/preferences).
SELECT table_name, column_name, generation_type
FROM all_tab_identity_cols
WHERE owner = 'FUELFINDER_APP'
ORDER BY table_name;

-- 5. All four orphan counts must be zero.
SELECT 'PRICE_RECORDS -> STATIONS' AS relation_name, COUNT(*) AS orphan_count
FROM FUELFINDER_APP.PRICE_RECORDS p
LEFT JOIN FUELFINDER_APP.STATIONS s ON s.id = p.station_id
WHERE s.id IS NULL
UNION ALL
SELECT 'PRICE_RECORDS -> FUEL_TYPES', COUNT(*)
FROM FUELFINDER_APP.PRICE_RECORDS p
LEFT JOIN FUELFINDER_APP.FUEL_TYPES f ON f.id = p.fuel_type_id
WHERE f.id IS NULL
UNION ALL
SELECT 'STATION_FUEL_TYPES -> STATIONS', COUNT(*)
FROM FUELFINDER_APP.STATION_FUEL_TYPES sf
LEFT JOIN FUELFINDER_APP.STATIONS s ON s.id = sf.station_id
WHERE s.id IS NULL
UNION ALL
SELECT 'STATION_FUEL_TYPES -> FUEL_TYPES', COUNT(*)
FROM FUELFINDER_APP.STATION_FUEL_TYPES sf
LEFT JOIN FUELFINDER_APP.FUEL_TYPES f ON f.id = sf.fuel_type_id
WHERE f.id IS NULL;

-- 6. Public demo sample; no account/session information is selected.
SELECT id, name, brand, city
FROM FUELFINDER_APP.STATIONS
ORDER BY id
FETCH FIRST 5 ROWS ONLY;
