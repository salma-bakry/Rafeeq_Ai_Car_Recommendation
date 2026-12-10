import unittest
from app import config
from app.catalog.images import CAR_IMAGES, attach_images, image_fields


class CarImageCatalogTests(unittest.TestCase):
    def test_map_covers_all_dataset_car_ids(self):
        self.assertEqual(set(CAR_IMAGES), set(range(1, 401)))

    def test_bundled_car_image_is_a_frontend_public_path(self):
        car_id = 1
        result = image_fields(car_id)
        self.assertEqual(result["image_file"], "/car-images/suzuki-swift.webp")
        self.assertTrue((config.CAR_IMAGES_DIR / "suzuki-swift.webp").is_file())
        self.assertTrue(result["image_url"].startswith("https://"))

    def test_remote_only_models_keep_a_source_fallback(self):
        remote_only_ids = [
            car_id
            for car_id, row in CAR_IMAGES.items()
            if not (config.CAR_IMAGES_DIR / f"{row['image_id']}.webp").is_file()
        ]
        self.assertTrue(remote_only_ids)
        result = image_fields(remote_only_ids[0])
        self.assertIsNone(result["image_file"])
        self.assertTrue(result["image_url"].startswith("https://"))

    def test_attach_images_preserves_original_car_fields(self):
        original = {"car_id": 1, "brand": "Suzuki", "price_egp": 850000}
        result = attach_images(original)
        self.assertEqual(
            original, {"car_id": 1, "brand": "Suzuki", "price_egp": 850000}
        )
        self.assertEqual(result["brand"], "Suzuki")
        self.assertEqual(result["price_egp"], 850000)
        self.assertEqual(result["image_file"], "/car-images/suzuki-swift.webp")


if __name__ == "__main__":
    unittest.main()
