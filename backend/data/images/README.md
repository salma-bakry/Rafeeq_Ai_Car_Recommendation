# Egypt car image dataset

This companion dataset links every `car_id` in `data/raw/egypt_cars_dataset.csv` to an image.

- Source rows: 400
- Distinct make/model image assets: 103
- Downloaded display-ready WebP files: 101
- Remote-only image links (source host blocks local download): 2
- Egyptian-market source pages and original image URLs are included in both CSV files.

## Files

- `car_id_image_map.csv`: one row per input `car_id`; use `image_file` in the frontend.
- `model_image_catalog.csv`: one row per make/model image, with its source and remote URL.
- The downloaded WebP files live in `frontend/public/car-images/` (normalized onto a neutral 4:3 canvas without cropping the vehicle).

Rows for the same make/model share a single image asset. The selected photo is representative of the model and may not match each row's year, trim, paint color, or condition. The source image is from an Egyptian market listing or Egypt-focused automotive page. One exception is the dataset's `Kia Soluto` label: its image uses a local Kia Pegas listing as the closest local-market visual match; the CSV notes the differing listing name.

Two sources block local downloading, so those rows keep their source `image_url` and have an empty `image_file`: Mitsubishi ASX (Egypt listing) and Lada Vesta (Egyptian article discussing possible market entry; this is a model reference, not evidence of an active local listing).

The downloaded files retain the original car and listing photography; the neutral margins only standardize their frontend presentation. Source pages and original image URLs are provided for attribution and rights review. Confirm each source's reuse terms before publishing the images commercially.
