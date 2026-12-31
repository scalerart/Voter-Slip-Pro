import unittest
from voterslip_engine.digits import bengali_digits, ascii_digits


class BengaliDigitTests(unittest.TestCase):
    def test_ascii_digits_are_rendered_as_bengali(self):
        self.assertEqual(bengali_digits('Ward 07, ১২'), 'Ward ০৭, ১২')

    def test_bengali_digits_are_preserved(self):
        self.assertEqual(bengali_digits('ওয়ার্ড ০৭'), 'ওয়ার্ড ০৭')

    def test_ascii_conversion_is_available_for_numeric_parsing(self):
        self.assertEqual(ascii_digits('ওয়ার্ড ০৭'), 'ওয়ার্ড 07')


if __name__ == '__main__':
    unittest.main()
