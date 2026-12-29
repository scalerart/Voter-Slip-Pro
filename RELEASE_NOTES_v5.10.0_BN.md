# VoterSlip Pro v5.10.0 — বাড়িভিত্তিক Word ভোটার তালিকা

## নতুন ফিচার
- এক বা একাধিক ইম্পোর্ট করা ভোটার PDF নির্বাচন করে পূর্ণ ভোটার রেকর্ড সংগ্রহ।
- PDF-এর text layer আগে পড়া হয়; text layer না থাকলে PATH-এ Bengali+English language data-সহ Tesseract থাকলে OCR fallback চলে।
- সিরিয়াল, নাম, ভোটার নম্বর, পিতা, মাতা, পেশা, জন্ম তারিখ, পূর্ণ ঠিকানা ও বাড়ির নাম আলাদা ফিল্ডে সংরক্ষণ।
- প্রতিটি রেকর্ড সম্পাদনা, মূল OCR/text output দেখা এবং ম্যানুয়ালি Verified করা যায়।
- যাচাই না করা, অসম্পূর্ণ বা duplicate voter number থাকা রেকর্ড দিয়ে Word Export করা যায় না।
- বাড়ির নাম বাংলা বর্ণক্রমে সাজানো হয়; একই নামের বাড়ি ভিন্ন জেলা/উপজেলা/ইউনিয়ন/ওয়ার্ডে থাকলে আলাদা গ্রুপ হয়।
- A4 Portrait DOCX; প্রতিটি বাড়ির জন্য আলাদা শিরোনাম, মোট ভোটার সংখ্যা এবং নির্দিষ্ট ৮ কলামের টেবিল।

## গুরুত্বপূর্ণ নির্ভুলতা নীতি
OCR স্বয়ংক্রিয়ভাবে ১০০% নির্ভুল নয়। তাই কোনো OCR-ফলাফলকে স্বয়ংক্রিয়ভাবে Verified করা হয় না। Word Export-এর আগে প্রতিটি রেকর্ড মূল PDF দেখে যাচাই করতে হবে।

## Scanned PDF OCR
PDF-এ text layer না থাকলে Bengali+English Tesseract OCR ব্যবহার করা হয়, যদি `tesseract` executable এবং `ben` ও `eng` traineddata Windows PATH-এ পাওয়া যায়। না থাকলে রেকর্ড Pending/অসম্পূর্ণ থাকবে; মূল PDF দেখে হাতে তথ্য পূরণ করতে হবে।

## Build / Test
- Python regression suite: `python -m unittest discover -s tests -v`
- Full validation: `npm run check`
- Windows package: `npm run dist:win`
