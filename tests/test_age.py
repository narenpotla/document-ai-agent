import unittest
from datetime import date

from src.schemas import ExtractedData, calculate_age


class AgeTests(unittest.TestCase):
    def test_birthday_boundary(self):
        today = date(2026, 6, 15)
        self.assertEqual(calculate_age("2000-06-16", today), 25)
        self.assertEqual(calculate_age("2000-06-15", today), 26)
        self.assertEqual(calculate_age("2000-06-14", today), 26)

    def test_leap_day(self):
        self.assertEqual(calculate_age("2000-02-29", date(2025, 2, 28)), 24)
        self.assertEqual(calculate_age("2000-02-29", date(2025, 3, 1)), 25)

    def test_dob_overrides_printed_age_in_output(self):
        dob = date.today().isoformat()
        for age in (None, 5):
            result = ExtractedData.model_validate({"date_of_birth": dob, "age": age})
            self.assertEqual(result.model_dump()["age"], 0)

    def test_unusable_dob_preserves_fallback(self):
        for dob in (None, "2000", "2001-02-29", "9999-12-31"):
            with self.subTest(dob=dob):
                self.assertIsNone(ExtractedData(date_of_birth=dob).age)
                self.assertEqual(ExtractedData(date_of_birth=dob, age=30).age, 30)
