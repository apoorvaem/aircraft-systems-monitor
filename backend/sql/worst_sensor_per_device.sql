-- Shows which sensor causes the most events on each aircraft.
-- Only sensors with at least 2 events are shown, so one-off events are left out.
SELECT
    devices.name AS aircraft,
    events.sensor AS sensor,
    COUNT(events.id) AS events
FROM events
JOIN devices ON devices.id = events.device_id
GROUP BY devices.name, events.sensor
HAVING COUNT(events.id) >= 2
ORDER BY devices.name, events DESC;
