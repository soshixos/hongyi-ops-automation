"""Retry with exponential backoff + fallback + alert log.

Pattern mirrors the n8n Error Trigger / retry settings:
try -> wait 2s -> try -> wait 4s -> try -> fallback -> alert (logged).
"""
import time


class AlertLog:
    """In-memory alert sink; main.py persists it to outputs/run_log.json."""

    def __init__(self):
        self.alerts = []

    def alert(self, message, level="warning"):
        entry = {"level": level, "message": message}
        self.alerts.append(entry)
        print(f"[ALERT:{level}] {message}")


def run_with_retry(fn, fallback_fn=None, attempts=3, base_delay=2.0,
                   alert_log=None, label="step"):
    """Run fn(); on exception retry with exponential backoff.
    After `attempts` failures, run fallback_fn() if given, else re-raise.
    Every failure is recorded in alert_log."""
    delay = base_delay
    last_exc = None
    for i in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - retry wrapper by design
            last_exc = exc
            msg = f"{label}: attempt {i}/{attempts} failed ({exc})"
            print(msg)
            if alert_log is not None:
                alert_log.alert(msg, level="warning" if i < attempts else "error")
            if i < attempts:
                time.sleep(delay)
                delay *= 2
    if fallback_fn is not None:
        print(f"{label}: all attempts failed — using fallback")
        if alert_log is not None:
            alert_log.alert(f"{label}: fallback used after {attempts} failures",
                            level="error")
        return fallback_fn()
    raise last_exc
