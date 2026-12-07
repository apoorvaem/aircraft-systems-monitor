-- Compares the events that still need action with the ones that were already dealt with.
SELECT
    severity,
    SUM(CASE WHEN resolved = 0 THEN 1 ELSE 0 END) AS still_open,
    SUM(CASE WHEN resolved = 1 THEN 1 ELSE 0 END) AS resolved,
    COUNT(id) AS total
FROM events
GROUP BY severity
ORDER BY severity;
