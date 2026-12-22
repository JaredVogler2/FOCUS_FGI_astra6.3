"""Opt-in internal service rehearsal using only the synthetic FGI release.

No listener, principal, role grants, clock or scheduler starts at import time.
The public web worker cannot reach this package.
"""
