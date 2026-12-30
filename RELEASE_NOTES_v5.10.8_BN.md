# VoterSlip Pro v5.10.8 — Bulk metadata isolation

## সংশোধন
- Batch PDF generation এখন প্রতিটি নির্বাচিত voter-list import record-এর নিজস্ব polling center, voter area ও ward ব্যবহার করে। এক তালিকার metadata অন্য তালিকায় override হয়ে যাওয়ার ঝুঁকি বন্ধ করা হয়েছে।
- Batch generation UI থেকে shared metadata override পাঠানো বন্ধ করা হয়েছে।
- Batch PDF ফাইলের নামে জেলা, উপজেলা, ইউনিয়ন, বাংলা ওয়ার্ড নম্বর, ভোটার এলাকা, ভোট কেন্দ্র এবং পুরুষ/মহিলা অন্তর্ভুক্ত করা হয়েছে।
- প্রথম পাতার labelled date থেকে ভোট গ্রহণের তারিখ শনাক্ত করে import record-এ সংরক্ষণ করা হয়; PDF তৈরির সময় তালিকার তারিখ থাকলে সেটি candidate-এর default date-এর আগে ব্যবহৃত হয়।
- পুরোনো ডাটাবেজে `election_date` কলাম স্বয়ংক্রিয়ভাবে যোগ হয়।
- Bulk import-এ ভোট কেন্দ্র বা ভোটার এলাকা শনাক্ত না হলে ইউনিয়নের নাম দিয়ে ভুলভাবে পূরণ না করে ফাইলটি review-এর জন্য বাদ দেওয়া হয়।

## যাচাই
- Python syntax compile সফল।
- Python unit tests: 78টি সফল।
- TypeScript/Web build এই পরিবেশে যাচাই করা যায়নি: npm dependencies অনুপস্থিত এবং dependency installation timeout হয়েছে।
- OCR-এর নির্ভুলতা প্রতিটি বাস্তব ভোটার PDF-এর প্রথম পাতার মান/স্ক্যানের ওপর নির্ভরশীল; `needs_metadata` রিপোর্টে যেসব ফাইলের পরিচয় স্পষ্ট নয় সেগুলো review করতে হবে।
