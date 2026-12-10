"""Cleans the raw car dataset and writes the file the backend reads.

Run from the ``backend/`` folder after changing the raw dataset::

    python -m scripts.prepare_data

Input:  data/raw/egypt_cars_dataset.csv
Output: data/processed/cars_clean.csv
"""

import pandas as pd

from app import config


def clean_cars(cars: pd.DataFrame) -> pd.DataFrame:
    """Fixes known problems of the raw dataset.

    Args:
        cars: The raw dataset.

    Returns:
        A cleaned copy with an extra boolean column ``is_ev``.
    """
    cars = cars.copy()

    # The Song Plus DM-i is mis-labeled as "Hybrid" in the original dataset.
    # It is the only plug-in hybrid; all other hybrids are regular ones and
    # are fine under the label "Hybrid".
    cars.loc[cars.model == "Song Plus DM-i", "fuel_type"] = "Plug-in Hybrid"

    cars["mileage_km"] = cars["mileage_km"].fillna(0)

    # Remove accidental spaces. Without this, "Sedan " and "Sedan" would
    # count as two different body types.
    for column in cars.select_dtypes(include=["object", "string"]).columns:
        cars[column] = cars[column].str.strip()

    # EVs use kWh/100km, so flag them to avoid comparing them with petrol
    # L/100km.
    cars["is_ev"] = cars.fuel_type == "Electric"
    return cars


def main() -> None:
    """Reads the raw CSV, cleans it, prints checks and saves the result."""
    cars = clean_cars(pd.read_csv(config.RAW_CARS_CSV))

    missing = cars.isna().sum()
    print("Shape:", cars.shape)
    print("\nMissing values:\n", missing[missing > 0])
    print("\nNew vs used:\n", cars.condition.value_counts())
    print("\nFuel types:\n", cars.fuel_type.value_counts())
    print("\nPrice range:", cars.price_egp.min(), "-", cars.price_egp.max())
    print("\nDuplicate car_ids:", cars.car_id.duplicated().sum())

    config.CLEAN_CARS_CSV.parent.mkdir(parents=True, exist_ok=True)
    cars.to_csv(config.CLEAN_CARS_CSV, index=False)
    print(f"\nSaved {config.CLEAN_CARS_CSV}")


if __name__ == "__main__":
    main()
