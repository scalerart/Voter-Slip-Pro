# VoterSlip Pro — v5.12.0

Publisher: ABDUL KADIR

## এই আপডেটে

- Batch PDF Generator-এ জেলা, উপজেলা, ইউনিয়ন ও ওয়ার্ড অনুযায়ী তালিকা ফিল্টার করে শুধু দৃশ্যমান/নির্বাচিত তালিকা ব্যাচে পাঠানো যায়।
- House-wise Word List-এ একই চারটি ভৌগোলিক ফিল্টার যুক্ত হয়েছে। নির্বাচিত এলাকার PDF-গুলো আলাদাভাবে নির্বাচন, OCR, রিফ্রেশ ও Word export করা যায়।
- House-wise extraction এখন ১২০টি voter crop করে ছোট ছোট batch-এ চলে; প্রতিটি ধাপের অগ্রগতি UI-তে দেখায়। Word export-ও সব batch সম্পন্ন না হওয়া পর্যন্ত পরবর্তী ধাপ চালায়।
- Page-level OCR word boxes persistent SQLite cache-এ সংরক্ষিত হয়; পুনরায় চালালে cached page data পুনর্ব্যবহার হয়। OCR একই পৃষ্ঠায় একবার চালিয়ে সেই পৃষ্ঠার voter crop-গুলোতে পুনর্ব্যবহার করার নীতি বহাল আছে।
- Import form-এর suggestion field-এ লেখা থাকা অবস্থাতেও সব সংরক্ষিত suggestion দেখা ও বেছে নেওয়া যায়; নতুন মান টাইপ করাও যায়।
- Import page header/sections আরও পরিষ্কারভাবে সাজানো হয়েছে।
- UI, window title ও HTML title থেকে version suffix সরানো হয়েছে; package version অভ্যন্তরীণভাবে 5.12.0। Publisher metadata: ABDUL KADIR.

## যাচাই

- Python source compile check সফল।
- Python unit tests: 88 tests passed.
- Windows Electron/React TypeScript build এখানে চালানো যায়নি: npm dependency install সময়সীমার মধ্যে সম্পন্ন হয়নি। তাই Windows installer বা frontend build সফল হয়েছে বলে দাবি করা হচ্ছে না।

## OCR সতর্কতা

OCR-এর structural auto-check কোনো সরকারি ভোটার ডাটাবেসের সঙ্গে তথ্য মিলিয়ে দেখে না। নাম, পিতা-মাতা, ঠিকানা বা ভোটার নম্বরের অক্ষরগত ভুল শূন্য-ত্রুটি নিশ্চিত করা সম্ভব নয়। যেসব রেকর্ডে সতর্কতা থাকে, সেগুলো যাচাই ছাড়া চূড়ান্ত নির্বাচনী কাজে ব্যবহার করবেন না।
