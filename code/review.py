"""Tiny deterministic policy for the fictional English freezer example only."""
import re


def review(report, draft):
    """Enforce the sample store and alarm rules without trusting model questions."""
    store = re.search(r'\bstore\s*#?\s*([0-9]{1,5})\b', report, re.I)
    alarm = re.search(r'\b(?:beep(?:ing|ed|s)?|alarm)\b', report, re.I)
    state = re.search(r'\b(?:the )?alarm is (?:still active|active|off|silent|no longer active)\b',
                      report, re.I)
    missing = []
    if not store:
        missing.append("Which store is this?")
    if alarm and not state:
        missing.append("Is the alarm still active?")
    return {**draft, 'store': 'Store ' + store[1] if store else '', 'question': ' '.join(missing)}
