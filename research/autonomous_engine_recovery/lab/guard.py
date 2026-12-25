"""Barrier between development data and the HUMO catalogue (which contains the 64 reserved events).

The catalogue starts on 2023-11-03. Everything in this lab is developed with data before DEV_END, so no
reserved event, detection or label can enter. Loaders call `assert_dev` and fail loudly instead of filtering.
"""
import pandas as pd

DEV_END = pd.Timestamp("2023-07-01", tz="UTC")


class ReservedDataError(RuntimeError):
    pass


def assert_dev(times, what: str = "data"):
    t = pd.to_datetime(pd.Series(times), utc=True)
    if len(t) and t.max() >= DEV_END:
        raise ReservedDataError(f"{what}: {t.max()} >= {DEV_END}; the lab only accepts pre-catalogue data")
