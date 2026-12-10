"""Loads the cleaned car dataset once for the whole backend.

``CARS`` is a pandas DataFrame with one row per car (400 rows). It is
produced from ``data/raw/egypt_cars_dataset.csv`` by
``scripts/prepare_data.py``. Every other module that needs car data
imports this one, so the CSV is read a single time at start-up.
"""

import pandas as pd

from app import config

CARS = pd.read_csv(config.CLEAN_CARS_CSV)
