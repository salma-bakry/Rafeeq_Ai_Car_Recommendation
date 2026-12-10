TEST_CASES = [
    # ---- the first 8 (all passing) ----
    {
        "id": 1,
        "request": "I'm a student, I need a cheap new car, budget 900k, manual is fine",
        "expected": {
            "max_price": 900000,
            "condition": "New",
            "usage": ["budget"],
        },
    },
    {
        "id": 2,
        "request": "Family of 5, budget 1.5 million, mostly city driving, automatic",
        "expected": {
            "max_price": 1500000,
            "min_seats": 5,
            "transmission": "Automatic",
            "usage": ["city", "family"],
        },
    },
    {
        "id": 3,
        "request": "I need a 7-seater for a big family, up to 2 million",
        "expected": {"max_price": 2000000, "min_seats": 7, "usage": ["family"]},
    },
    {
        "id": 4,
        "request": "عايز عربية مستعملة مش أكتر من 800 ألف، أوتوماتيك",
        "expected": {
            "max_price": 800000,
            "condition": "Used",
            "transmission": "Automatic",
            "usage": [],
        },
    },
    {
        "id": 5,
        "request": "I want an electric car under 2 million",
        "expected": {
            "max_price": 2000000,
            "fuel_type": "Electric",
            "usage": [],
        },
    },
    {
        "id": 6,
        "request": "SUV with good safety, around 2.5 million, new",
        "expected": {
            "max_price": 2500000,
            "condition": "New",
            "body_type": "SUV",
            "usage": ["safety"],
        },
    },
    {
        "id": 7,
        "request": "I want a hybrid to save on fuel, no charging hassle, budget 3 million",
        "expected": {
            "max_price": 3000000,
            "fuel_type": "Hybrid",
            "usage": ["budget"],
        },
    },
    {
        "id": 8,
        "request": "Luxury sedan, new, budget between 4 and 5 million",
        "expected": {
            "min_price": 4000000,
            "max_price": 5000000,
            "condition": "New",
            "body_type": "Sedan",
            "usage": [],
        },
    },
    # ---- new, harder cases ----
    {
        "id": 9,
        "request": "I need a cheap car for delivery work, low fuel consumption, around 1 million",
        "expected": {"max_price": 1000000, "usage": ["budget", "city"]},
    },
    {
        "id": 10,
        "request": "My first car. Easy to drive, automatic, safe, up to 1.3 million",
        "expected": {
            "max_price": 1300000,
            "transmission": "Automatic",
            "usage": ["safety"],
        },
    },
    {
        "id": 11,
        "request": "I drive Cairo to Alexandria every week, want something fuel efficient, budget 1.8 million",
        "expected": {"max_price": 1800000, "usage": ["highway", "budget"]},
    },
    {
        "id": 12,
        "request": "Used 7 seater, max 1.2 million",
        "expected": {
            "max_price": 1200000,
            "min_seats": 7,
            "condition": "Used",
            "usage": [],
        },
    },
    {
        "id": 13,
        "request": "I want a fast sporty sedan, new, under 3 million",
        "expected": {
            "max_price": 3000000,
            "body_type": "Sedan",
            "condition": "New",
            "usage": ["performance"],
        },
    },
    {
        "id": 14,
        "request": "I need an SUV for long trips to the Red Sea, up to 2.8 million",
        "expected": {
            "max_price": 2800000,
            "body_type": "SUV",
            "usage": ["highway"],
        },
    },
    {
        "id": 15,
        "request": "عايز عربية عائلية ٧ راكب، ميزانيتي مليون ونص",
        "expected": {"max_price": 1500000, "min_seats": 7, "usage": ["family"]},
    },
    {
        "id": 16,
        "request": "عربية اقتصادية للمدينة، لحد 700 ألف",
        "expected": {"max_price": 700000, "usage": ["city", "budget"]},
    },
    {
        "id": 17,
        "request": "I want a جديدة automatic hatchback under 1.2 million",
        "expected": {
            "max_price": 1200000,
            "transmission": "Automatic",
            "condition": "New",
            "body_type": "Hatchback",
            "usage": [],
        },
    },
    {
        "id": 18,
        "request": "something good for my family",
        "expected": {"usage": ["family"]},
    },
    {
        "id": 19,
        "request": "hi, can you help me choose a car?",
        "expected": {"usage": []},
    },
    {
        "id": 20,
        "request": "I want a new car for 200k",
        "expected": {"max_price": 200000, "condition": "New", "usage": []},
    },
    {
        "id": 21,
        "request": "I have a home charger, I want a plug-in hybrid, budget 2.2 million",
        "expected": {
            "max_price": 2200000,
            "fuel_type": "Plug-in Hybrid",
            "usage": [],
        },
    },
    {
        "id": 22,
        "request": "Diesel pickup truck for work, up to 3 million",
        "expected": {
            "max_price": 3000000,
            "body_type": "Pickup",
            "fuel_type": "Diesel",
            "usage": [],
        },
    },
    {
        "id": 23,
        "request": "Luxury car, at least 5 million",
        "expected": {"min_price": 5000000, "usage": []},
    },
    {
        "id": 24,
        "request": "Car for 6 people, spacious, budget 2 million",
        "expected": {"max_price": 2000000, "min_seats": 6, "usage": ["space"]},
    },
    {
        "id": 25,
        "request": "Safest family car under 1.6 million, new",
        "expected": {
            "max_price": 1600000,
            "condition": "New",
            "usage": ["family", "safety"],
        },
    },
    {
        "id": 26,
        "request": "I love driving manual, I want a manual car, budget 1 million",
        "expected": {
            "max_price": 1000000,
            "transmission": "Manual",
            "usage": [],
        },
    },
    {
        "id": 27,
        "request": "عايز زيرو لحد ٩٠٠ ألف مانيوال",
        "expected": {
            "max_price": 900000,
            "condition": "New",
            "transmission": "Manual",
            "usage": [],
        },
    },
    {
        "id": 28,
        "request": "Electric SUV, new, around 2 million",
        "expected": {
            "max_price": 2000000,
            "body_type": "SUV",
            "fuel_type": "Electric",
            "condition": "New",
            "usage": [],
        },
    },
    {
        "id": 29,
        "request": "I want a Toyota under 1.5 million",
        "expected": {"brand": "Toyota", "max_price": 1500000, "usage": []},
    },
    {
        "id": 30,
        "request": "عايز هيونداي جديدة لحد مليون ونص",
        "expected": {
            "brand": "Hyundai",
            "condition": "New",
            "max_price": 1500000,
            "usage": [],
        },
    },
]
