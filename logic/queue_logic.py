from datetime import datetime, timedelta
from typing import Tuple

def calculate_delay(n):
    if n <= 2:   return 0
    elif n <= 5: return 15
    elif n <= 8: return 30
    else:        return 45

def delay_label(n):
    d = calculate_delay(n)
    return "No delay" if d == 0 else "+" + str(d) + " min"

def apply_delay(t, n):
    d = calculate_delay(n)
    return t + timedelta(minutes=d), d

def hybrid_patient_count(detected, checked_in, alpha=0.4):
    if detected == 0 and checked_in == 0:
        return 0, 0
    blended    = alpha * detected + (1 - alpha) * checked_in
    active     = max(checked_in, int(round(blended)))
    companions = max(0, detected - checked_in)
    return active, companions

def queue_severity(n):
    if n <= 2: return "Low"
    if n <= 5: return "Moderate"
    if n <= 8: return "High"
    return "Critical"

def queue_color(n):
    return {"Low":"#22c55e","Moderate":"#f59e0b","High":"#f97316","Critical":"#ef4444"}[queue_severity(n)]
