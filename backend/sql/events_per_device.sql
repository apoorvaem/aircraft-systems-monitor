-- Counts how many events each aircraft has, split into critical and warning.
-- The aircraft with the most critical events comes first.
SELECT
    devices.name AS aircraft,
    COUNT(events.id) AS total_events,
    SUM(CASE WHEN events.severity = 'critical' THEN 1 ELSE 0 END) AS critical_events,
    SUM(CASE WHEN events.severity = 'warning' THEN 1 ELSE 0 END) AS warning_events
FROM devices
LEFT JOIN events ON events.device_id = devices.id
GROUP BY devices.name
ORDER BY critical_events DESC, total_events DESC;
