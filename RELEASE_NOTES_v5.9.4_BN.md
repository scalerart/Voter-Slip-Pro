# VoterSlip Pro v5.9.4 — PDF স্থিতিশীলতা ও পারফরম্যান্স

## সংশোধন
- PDF Export-এর `try` ব্লকে ঢোকার আগেই `cached_page_no`, `cached_page_image` এবং `cached_page_pix` Initialize করা হয়েছে। ফলে Canvas তৈরি বা Metadata প্রস্তুতির সময় Error হলেও `finally` ব্লকে `UnboundLocalError` দিয়ে আসল Error আর ঢাকা পড়বে না।
- Temporary directory, Pillow Image এবং MuPDF Document বন্ধ করার সময় Cleanup Error যেন আসল PDF Error-কে আড়াল না করে, সে ব্যবস্থা করা হয়েছে।
- `Image.frombuffer`-এর ক্ষেত্রে Pillow Image বন্ধ করার পর তার MuPDF Pixmap buffer মুক্ত করা হয়।
- Canvas তৈরির সময় ইচ্ছাকৃত Error ঘটিয়ে Regression Test যোগ করা হয়েছে; আসল Error অক্ষত থাকে।

## সরবরাহ করা নমুনা PDF-এ মাপা পারফরম্যান্স
বর্তমান Linux পরীক্ষার পরিবেশে, আগের কথোপকথনে সরবরাহ করা দুটি বাস্তব ভোটার PDF এবং Local SQLite Storage ব্যবহার করে:

| কাজ | ভোটার | সময় |
|---|---:|---:|
| PDF Import | ৮৬৯ | ২.১৯ সেকেন্ড |
| PDF Import | ১,৮৬০ | ৪.২৭ সেকেন্ড |
| Slip PDF Export | ১,৮৬০ | ৩.৩৯ সেকেন্ড |

Export পরীক্ষা: প্রতি পৃষ্ঠায় ৬টি স্লিপ, ১০০ DPI, মোট ৩১০ পৃষ্ঠা, PDF প্রায় ২৪.৫১ MiB।

এগুলো পরীক্ষার পরিবেশে মাপা ফলাফল; সব কম্পিউটারে একই সময় নিশ্চিত নয়। হার্ডওয়্যার, অ্যান্টিভাইরাস, স্টোরেজ, DPI, টেমপ্লেটের আকার, OCR এবং স্ক্যান করা PDF অনুযায়ী সময় পরিবর্তিত হবে। OCR প্রয়োজন এমন স্ক্যান PDF-এ বেশি সময় লাগতে পারে।

## যাচাই
- চূড়ান্ত পুনঃপরীক্ষায় ৮৬৯ ভোটার Import: ২.১৯ সেকেন্ড; ১,৮৬০ ভোটার Import: ৪.২৭ সেকেন্ড; ১,৮৬০ ভোটারের PDF Export: ৩.৩৯ সেকেন্ড।
- Python Unit Test: ৫০টি সফল।
- Python Compilation: সফল।
- বাস্তব নমুনা PDF: ৮৬৯ ও ১,৮৬০টি সিরিয়াল সঠিকভাবে Import ও যাচাই।
- বাস্তব নমুনা Export: ১,৮৬০ স্লিপ / ৩১০ পৃষ্ঠা তৈরি ও যাচাই।
- ZIP Integrity: সফল।
- Windows Electron Installer / TypeScript Build এই পরিবেশে চালানো হয়নি। Windows Build মেশিনে `npm ci`, `npm run check`, `npm run dist:win` চালাতে হবে।

## Build Status
এই পরিবেশে `npm ci` চালানো যায়নি কারণ রিপোজিটরিতে package-lock.json নেই; `npm install` network/dependency resolution timeout হয়েছে। তাই Electron/TypeScript Windows Installer-কে পরীক্ষিত বলে দাবি করা হচ্ছে না। Windows build machine-এ `npm install`, `npm run check`, `npm run dist:win` চালিয়ে যাচাই করতে হবে।
