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

    def test_explicit_gender_title_wins_over_both_gender_totals(self):
        text = 'ভোটার তালিকা - (পুরুষ)\nপুরুষ ভোটার: ১২৩\nমহিলা ভোটার: ১৩৪'
        self.assertEqual(parse_first_page_metadata(text).get('gender'), 'male')

    def test_both_gender_counts_without_list_title_are_ambiguous(self):
        text = 'পুরুষ ভোটার: ১২৩\nমহিলা ভোটার: ১৩৪'
        self.assertNotIn('gender', parse_first_page_metadata(text))

if __name__ == '__main__':
    unittest.main()

class ECFirstPageOCRRegressionTests(unittest.TestCase):
    def test_ec_cover_page_union_ward_gender_from_ocr_layout_a(self):
        from voterslip_engine.bulk_import import parse_first_page_metadata
        text = '''ভোটার তালিকা - (পুরুষ)
জেলা: লক্ষ্মীপুর
উপজেলা/থানা রায়পুর সিটি কর্পোরেশন/ পৌরসভা
ইউনিয়ন/ পৌর ওয়ার্ড সোনাপুর
ক্যান্টনমেন্ট বোর্ড ওয়ার্ড নম্বর (ইউনিয়ন পরিষদের জন্য) ৭
ভোটার এলাকা চর বগা সর্বমোট ভোটার সংখ্যা ৩৬৭০'''
        got = parse_first_page_metadata(text)
        self.assertEqual(got.get('district'), 'লক্ষ্মীপুর')
        self.assertEqual(got.get('upazila'), 'রায়পুর')
        self.assertEqual(got.get('union_name'), 'সোনাপুর')
        self.assertEqual(got.get('ward'), '7')
        self.assertEqual(got.get('gender'), 'male')

    def test_ec_cover_page_municipal_ward_layout_b(self):
        from voterslip_engine.bulk_import import parse_first_page_metadata
        text = '''ভোটার তালিকা - (পুরুষ)
জেলা: লক্ষ্মীপুর
উপজেলা/থানা
সিটি কর্পোরেশন/ পৌরসভা
রায়পুর
রায়পুর পৌরসভা
ইউনিয়ন/ পৌর ওয়ার্ড চরপাতা
ক্যান্টনমেন্ট বোর্ড
ওয়ার্ড নম্বর (ইউনিয়ন পরিষদের জন্য)
১
ভোটার এলাকা
চরপাতা (১ নং ওয়ার্ড)'''
        got = parse_first_page_metadata(text)
        self.assertEqual(got.get('district'), 'লক্ষ্মীপুর')
        self.assertEqual(got.get('union_name'), 'চরপাতা')
        self.assertEqual(got.get('ward'), '1')
        self.assertEqual(got.get('gender'), 'male')

