from django.test import SimpleTestCase

from bookings.views import _booking_phone_variants


class BookingPhoneVariantsTests(SimpleTestCase):
    def test_local_number_matches_supported_saudi_formats(self):
        variants = _booking_phone_variants("0540849409")
        self.assertIn("0540849409", variants)
        self.assertIn("540849409", variants)
        self.assertIn("966540849409", variants)

    def test_international_number_matches_local_format(self):
        variants = _booking_phone_variants("+966 54 084 9409")
        self.assertIn("0540849409", variants)

    def test_empty_phone_has_no_variants(self):
        self.assertEqual(_booking_phone_variants(""), set())
