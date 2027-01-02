# VoterSlip Pro v5.18.0 — PDF Extraction Safety Patch

## পরিবর্তন
- Legacy embedded-font/Bijoy-style PDF text (যেমন `Ïভাটার`) শনাক্ত করার নিয়ম উন্নত করা হয়েছে।
- এমন বিকৃত text-কে বৈধ বাংলা তথ্য হিসেবে parse না করে Bengali OCR-এ পাঠানো হয়।
- Tesseract বা Bengali `ben.traineddata` না থাকলে বিকৃত/ফাঁকা voter record সংরক্ষণ না করে স্পষ্ট error দেখানো হবে।
- `scripts/validate_voter_pdf.py` যোগ করা হয়েছে; এটি PDF-এর serial anchors, page-wise record count, duplicate এবং serial gaps পরীক্ষা করে।
- A4 Portrait Word export এবং বিদ্যমান house grouping workflow অপরিবর্তিত রাখা হয়েছে।

## সরবরাহকৃত PDF-এ structural QA
- মোট পৃষ্ঠা: ৯২
- শনাক্ত voter record: ১,৫৮২
- স্বতন্ত্র serial: ১,৫৮২
- duplicate serial: ০
- serial range: ১–১,৬০০
- range-এর মধ্যে অনুপস্থিত serial: ১৮
- প্রথম voter page (পৃষ্ঠা ৩): ১৫টি record
- শেষ পৃষ্ঠা (পৃষ্ঠা ৯২): ১টি record
- PDF-এর cover page-এ উল্লেখিত মহিলা ভোটার ১,৫৮২-এর সঙ্গে শনাক্ত record count মিলে গেছে।

## সীমাবদ্ধতা
- এই QA serial anchors এবং record layout যাচাই করে; বাংলা নাম, পিতা-মাতা, জন্মতারিখ, ঠিকানা বা বাড়ির নামের factual correctness যাচাই করে না।
- এই পরিবেশে Tesseract/বাংলা traineddata অনুপস্থিত থাকায় PDF-এর ১,৫৮২টি record-এর পূর্ণ OCR field extraction ও DOCX end-to-end যাচাই করা হয়নি।
- Windows build workflow-তে Tesseract + `ben` + `eng` model bundle করার বিদ্যমান ধাপের উপর runtime নির্ভরশীল।
- ৯৩টি Python unit test পাস করেছে। Node dependencies অনুপস্থিত থাকায় TypeScript/Web build এখানে চালানো যায়নি।
