# Checks a value against a sensor's threshold.
# Returns "critical", "warning", or None if the value is fine.
# Critical is checked first so a value that is past both limits is reported as critical.
def check_reading(threshold, value):

    if threshold.crit_high is not None and value >= threshold.crit_high:
        return "critical"

    if threshold.crit_low is not None and value <= threshold.crit_low:
        return "critical"

    if threshold.warn_high is not None and value >= threshold.warn_high:
        return "warning"

    if threshold.warn_low is not None and value <= threshold.warn_low:
        return "warning"

    return None
