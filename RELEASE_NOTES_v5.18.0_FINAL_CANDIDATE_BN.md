# VoterSlip Pro v5.18.0 — House-wise Word QA update

## এই সংস্করণে
- House-wise Word export A4 Portrait (21 × 29.7 cm) বজায় রাখা হয়েছে।
- ৩০ হাজারের বেশি রেকর্ডের জন্য bounded batch extraction flow বজায় আছে; export-এর আগে UI ব্যাচ ধরে extraction সম্পন্ন করে।
- Word export-এর QA ফলাফল RPC স্তরে আর মুছে ফেলা হয় না।
- অসম্পূর্ণ, unverified, duplicate voter number বা duplicate serial থাকলে `source_review_recommended` এবং `manual_verification_required` সত্য হয়; UI-তে সতর্কতা দেখায়।
- OCR/স্বয়ংক্রিয় structural check-কে factual verification হিসেবে উপস্থাপন করা হয় না।

## সীমাবদ্ধতা
- OCR থেকে বাংলা বানানের শতভাগ নির্ভুলতা কোনো স্বয়ংক্রিয় পরীক্ষায় প্রমাণ করা যায় না।
- সন্দেহজনক তথ্যের মূল PDF crop দেখে যাচাই প্রয়োজন হতে পারে।
- বাস্তব বড় ইউনিয়ন PDF এবং Windows installer-এ end-to-end QA ছাড়া একে শতভাগ নির্ভুল বা production-certified বলা যাবে না।
