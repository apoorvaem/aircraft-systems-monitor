-- Checks the quality of the data. A reading is invalid when the value is outside what the sensor can measure.
-- A high percentage means the sensor is probably faulty.
SELECT
    sensor,
    COUNT(id) AS readings,
    SUM(CASE WHEN valid = 0 THEN 1 ELSE 0 END) AS invalid_readings,
    ROUND(100.0 * SUM(CASE WHEN valid = 0 THEN 1 ELSE 0 END) / COUNT(id), 1) AS invalid_percent
FROM readings
GROUP BY sensor
ORDER BY invalid_percent DESC;
