# Failure risk score: specification

This is a simulated project score. It is not a real aircraft safety measure.

## Purpose
Turns the latest sensor values of one device into a single number from 0 to 100, and a level (low, medium or high).

## Step 1: severity of each sensor
Each sensor value is "critical", "warning" or "normal", using these limits:

| Sensor | Warning | Critical |
| --- | --- | --- |
| engine_temp_c | at or above 90 | at or above 100 |
| engine_rpm | at or above 4500 | at or above 5500 |
| fuel_level_pct | at or below 20 | at or below 10 |
| fuel_pressure_psi | at or below 40 | at or below 10 |
| bus_voltage_v | at or below 26 | at or below 24 |

A value is critical if it passes the critical limit. Otherwise it is a warning if it passes the warning limit. Otherwise it is normal.

## Step 2: points of each sensor
Each sensor has a weight. Its points are the weight multiplied by a factor: critical = 1, warning = 0.5, normal = 0.

| Sensor | Weight |
| --- | --- |
| bus_voltage_v | 30 |
| fuel_pressure_psi | 25 |
| engine_temp_c | 25 |
| fuel_level_pct | 15 |
| engine_rpm | 5 |

The weights add up to 100. The electrical system has the highest weight because the fuel pump depends on it.

## Step 3: interaction
If bus_voltage_v and fuel_pressure_psi are both critical, add 10 points. This is because a power failure that has already cut the fuel pressure is worse than two separate problems.

## Step 4: total and level
Add all the points and the interaction. The score is at most 100. Round it to 1 decimal.

- below 20: low
- 20 to below 50: medium
- 50 or more: high

## Missing and invalid readings
A sensor with no valid reading adds 0 points and is listed as unknown.
