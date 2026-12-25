"""Plays one match at real speed and shows it to whoever connects. Training never uses this."""

import os

# NumPy would start a thread for every core as soon as it is loaded, and nothing here needs them.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
