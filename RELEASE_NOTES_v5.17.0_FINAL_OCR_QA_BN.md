# VoterSlip Pro v5.17.0 — Enhanced OCR Recovery & A4 Word Export

## উন্নয়ন
- অসম্পূর্ণ/দুর্বল পৃষ্ঠা OCR ফলাফলের জন্য ভোটার-সেল crop 300 DPI-তে render করা হয়।
- Crop OCR-এর আগে grayscale, autocontrast, contrast enhancement ও unsharp-mask preprocessing প্রয়োগ করা হয়।
- Tesseract LSTM OEM 1 এবং PSM 6/11/4 recovery passes আগের quality gate-এর মাধ্যমে বাছাই হয়।
- PDF text layer থাকলে সেটি অগ্রাধিকার পায়; OCR দিয়ে অনুপস্থিত ক্ষেত্র পূরণ হয়, অন্ধভাবে সব text-layer মান প্রতিস্থাপন করা হয় না।
- Word export A4 Landscape, ৮ কলাম, বাড়িভিত্তিক টেবিল, repeat header ও row no-split বিন্যাস বজায় রাখে।
- Word report-এ অসম্পূর্ণ/সতর্কতাযুক্ত রেকর্ড, duplicate voter number এবং duplicate serial-এর হিসাব অন্তর্ভুক্ত।
- কোনো অনুপস্থিত তথ্য অনুমান করে পূরণ করা হয় না।

## পরীক্ষা
- Python unit tests: 92 passed.
- TypeScript / Vite / Windows installer: এখানে dependency ইনস্টল না থাকায় চালানো হয়নি।
- বাস্তব PDF-তে ground-truth-এর সঙ্গে সম্পূর্ণ field-by-field comparison এখনও প্রয়োজন।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
OCR confidence বা structural validation কোনো তথ্যের সত্যতা প্রমাণ করে না। শতভাগ নির্ভুলতার নিশ্চয়তা দেওয়া যায় না। অস্পষ্ট/সন্দেহজনক নাম, ভোটার নম্বর, জন্মতারিখ ও বাড়ির নাম মূল PDF দেখে যাচাই করতে হবে।
