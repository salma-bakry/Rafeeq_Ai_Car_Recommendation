"""Maps dataset car ids to the car photos shown by the frontend.

The photos themselves live in ``frontend/public/car-images/`` (the browser
loads them from the frontend server). ``data/images/car_id_image_map.csv``
says which photo belongs to which ``car_id``.

Two cars of the same model share one photo. A few models have no local
file, because their source blocks downloads. For those the API returns
only the remote ``image_url`` and the frontend uses it as a fallback.
"""

import csv
import pathlib
from typing import Optional

from app import config

IMAGE_FIELDS = ("image_file", "image_url", "image_source_url")


def load_image_map(
    path: pathlib.Path = config.IMAGE_MAP_CSV,
) -> dict[int, dict[str, str]]:
    """Reads the image map CSV.

    Args:
        path: Location of ``car_id_image_map.csv``.

    Returns:
        Image metadata rows keyed by integer ``car_id``. An empty dict if
        the file does not exist.
    """
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        return {int(row["car_id"]): row for row in csv.DictReader(file)}


CAR_IMAGES = load_image_map()


def image_fields(car_id: Optional[int]) -> dict[str, Optional[str]]:
    """Returns the image fields of one car.

    Args:
        car_id: Dataset id of the car.

    Returns:
        A dict with ``image_file`` (a path served by the frontend, such as
        ``/car-images/suzuki-swift.webp``, or None when the file is not
        bundled), ``image_url`` (the remote fallback) and
        ``image_source_url`` (the source page, for attribution).
    """
    row = CAR_IMAGES.get(int(car_id)) if car_id is not None else None
    if not row:
        return dict.fromkeys(IMAGE_FIELDS)

    image_id = row.get("image_id", "")
    local_file = None
    if image_id and (config.CAR_IMAGES_DIR / f"{image_id}.webp").is_file():
        local_file = f"{config.CAR_IMAGES_URL_PREFIX}/{image_id}.webp"

    return {
        "image_file": local_file,
        "image_url": row.get("image_url") or None,
        "image_source_url": row.get("source_url") or None,
    }


def attach_images(car: dict) -> dict:
    """Adds the image fields to a car row without changing the original.

    Args:
        car: A car dict that contains ``car_id``.

    Returns:
        A copy of the car with ``image_file``, ``image_url`` and
        ``image_source_url`` added.
    """
    enriched = dict(car)
    enriched.update(image_fields(enriched.get("car_id")))
    return enriched
