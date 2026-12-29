import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'python-engine'))
from voterslip_engine.bulk_import import parse_first_page_metadata

class BulkImportMetadataTests(unittest.TestCase):
    def test_bengali_labelled_first_page(self):
        text = 'জেলা: লক্ষ্মীপুর\nউপজেলা: রায়পুর\nইউনিয়ন: সোনাপুর\nওয়ার্ড নং: ০৭\nভোট কেন্দ্র: চরপাতা সরকারি প্রাথমিক বিদ্যালয়\nভোটার এলাকা: চর বগা\nলিঙ্গ: মহিলা ভোটার'
        got = parse_first_page_metadata(text)
        self.assertEqual(got['district'], 'লক্ষ্মীপুর')
        self.assertEqual(got['upazila'], 'রায়পুর')
        self.assertEqual(got['union_name'], 'সোনাপুর')
        self.assertEqual(got['ward'], '07')
        self.assertEqual(got['gender'], 'female')
        self.assertEqual(got['polling_center'], 'চরপাতা সরকারি প্রাথমিক বিদ্যালয়')
        self.assertEqual(got['voter_area'], 'চর বগা')

    def test_same_line_labels_are_separated(self):
        got = parse_first_page_metadata('জেলা: লক্ষ্মীপুর উপজেলা: রায়পুর ইউনিয়ন: সোনাপুর ওয়ার্ড নং: ৭ পুরুষ ভোটার')
        self.assertEqual(got['district'], 'লক্ষ্মীপুর')
        self.assertEqual(got['upazila'], 'রায়পুর')
        self.assertEqual(got['union_name'], 'সোনাপুর')
        self.assertEqual(got['ward'], '7')
        self.assertEqual(got['gender'], 'male')

    def test_missing_gender_is_not_guessed(self):
        got = parse_first_page_metadata('জেলা: লক্ষ্মীপুর\nউপজেলা: রায়পুর\nইউনিয়ন: সোনাপুর\nওয়ার্ড নং: ৭')
        self.assertNotIn('gender', got)

if __name__ == '__main__':
    unittest.main()
