# VoterSlip Pro v5.10.5 — Bulk Union Folder Import

## নতুন ফিচার
- Import Voter PDF স্ক্রিনে একটি ইউনিয়নের সম্পূর্ণ PDF ফোল্ডার একবারে নির্বাচন ও Import করার ব্যবস্থা।
- নির্বাচিত ফোল্ডারের ভিতরের সাবফোল্ডারসহ সব `.pdf` ফাইল খোঁজা হয়।
- প্রতিটি PDF-এর প্রথম পাতার Text Layer থেকে জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড, ভোটকেন্দ্র, ভোটার এলাকা ও লিঙ্গ শনাক্ত করা হয়।
- প্রথম পাতায় ব্যবহারযোগ্য Text Layer না থাকলে Tesseract `ben+eng` দিয়ে শুধু প্রথম পাতা OCR করে পরিচয় শনাক্ত করার চেষ্টা করা হয়।
- SHA-256 hash দিয়ে একই ফাইল দ্বিতীয়বার Import প্রতিরোধ করা হয়।
- জেলা/উপজেলা/ইউনিয়ন/ওয়ার্ড/লিঙ্গ নিশ্চিতভাবে শনাক্ত না হলে ফাইল ভুল শ্রেণিতে না রেখে বাদ দিয়ে রিপোর্ট করা হয়।
- প্রতিটি সফল PDF আগের একক Import pipeline দিয়েই সংরক্ষিত হয়; তাই crop, archive ও database behavior একই থাকে।

## পরীক্ষা
- First-page Bengali metadata parsing: 3 regression tests passed.
- Full Python suite: 73 tests passed.
- Python compile check passed.
- Electron/React production build এই পরিবেশে যাচাই করা যায়নি; npm dependency installation timed out.

## সীমাবদ্ধতা
- Scanned first page OCR classification-এর জন্য Tesseract এবং `ben` ও `eng` traineddata প্রয়োজন।
- কোনো ফাইলে পরিচয় স্পষ্টভাবে শনাক্ত না হলে স্বয়ংক্রিয়ভাবে ভুল শ্রেণিবিন্যাস করা হয় না; সেটি skipped report-এ দেখানো হয়।
- সংরক্ষিত মূল PDF-এর নাম এখন `জেলা_উপজেলা_ইউনিয়ন_ওয়ার্ড-নং_পুরুষ-বা-মহিলা.pdf` কাঠামোয় তৈরি হয়; মূল PDF-এর কনটেন্ট অপরিবর্তিত থাকে এবং hash-keyed আলাদা ফোল্ডারে রাখা হয়।
