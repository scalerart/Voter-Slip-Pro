# VoterSlip Pro 5.3.4 — বাস্তব PDF Audit ও Test ফলাফল

## সরবরাহ করা দুটি ভোটার তালিকা পরীক্ষা

### PDF A
`510406_com_1860_male_without_photo_109_2023-10-1(2).pdf`
- মোট ১১১ পৃষ্ঠা।
- পৃষ্ঠা ১: নির্বাচন কমিশনের তালিকা-সারাংশ / এলাকা ও মোট ভোটার তথ্য।
- পৃষ্ঠা ২: সম্পূর্ণ ফাঁকা; Import স্বয়ংক্রিয়ভাবে এড়িয়ে যায়।
- পৃষ্ঠা ৩: ১৫টি cell position; ১৪টি বৈধ voter record এবং ১টি `কর্তন করা হয়েছে` cell।
- পৃষ্ঠা ৪ থেকে পরবর্তী পৃষ্ঠাগুলো: ৩ কলামে সর্বোচ্চ ১৮টি cell position; শেষ পৃষ্ঠায় ৩টি রেকর্ড।
- PDF text-layer parser দিয়ে ১,৮৬০টি বৈধ ভোটার শনাক্ত হয়েছে। Serial range ০০০১–১৯৪৪; ৮৪টি cancelled/absent serial position বৈধ voter হিসেবে import হয়নি।

### PDF B
`510409_com_869_male_without_photo_49_2026-12-9.pdf`
- মোট ৫১ পৃষ্ঠা।
- পৃষ্ঠা ১: নির্বাচন কমিশনের তালিকা-সারাংশ।
- পৃষ্ঠা ২: ফাঁকা; Import এড়িয়ে যায়।
- পৃষ্ঠা ৩: ১৫টি ভোটার রেকর্ড। Serial format তিন অঙ্কের, যেমন ০০১।
- পৃষ্ঠা ৪ থেকে: ৩ কলামে সর্বোচ্চ ১৮টি রেকর্ড; শেষ পৃষ্ঠায় ৯টি রেকর্ড।
- মোট ৮৬৯টি বৈধ ভোটার শনাক্ত হয়েছে। Serial range ০০১–৮৭০; একটি serial position অনুপস্থিত/কর্তিত।

## এই রান-এ বাস্তব Import ফলাফল

| PDF | Pages | Preview page | Page 3 preview cells | Imported voters | Verified serials | Unverified |
|---|---:|---:|---:|---:|---:|---:|
| PDF A | 111 | 3 | 14 | 1,860 | 1,860 | 0 |
| PDF B | 51 | 3 | 15 | 869 | 869 | 0 |

- PDF A import runtime: প্রায় 5.67 সেকেন্ড (এই sandbox VM-এ)।
- PDF B import runtime: প্রায় 2.94 সেকেন্ড (এই sandbox VM-এ)।
- Preview crop-এর নমুনা serial ০০০১ ও ০০১ উভয়ই সঠিকভাবে পাওয়া গেছে।
- Crop sample inspection-এ voter-এর লেখা দৃশ্যমান; বাইরের cell border বা পাশের voter-এর লেখা crop-এ দেখা যায়নি।
- Text-layer geometry ব্যবহার হয়েছে; OCR accuracy দাবি করা হয়নি।
- PDF B-তে serial ০০১–০১০ বেছে ১০টি স্লিপ generate করে ৩ পৃষ্ঠার PDF output যাচাই হয়েছে।

## Automated tests
- Python unit tests: 23/23 PASS.
- Python syntax compile: PASS.
- Windows installer build: এই Linux sandbox-এ চালানো হয়নি; GitHub Actions Windows runner-এ build করতে হবে।
- Real printer hardware test: চালানো হয়নি।

## Scope / limitations
- নির্ভুল ফলাফল এই দুটি Election Commission PDF-এর text-layer layout-এ যাচাই করা হয়েছে। অন্য ধরনের scan-only/image-only PDF-এ OCR model দিয়ে serial verification এখনো সম্পূর্ণ নয়; সেক্ষেত্রে preview/validation ছাড়া production export করা উচিত নয়।
- UI font family selector screen-এর font বদলায়; generated PDF-এর text font বদলাতে `.ttf` font picker ব্যবহার করুন। OTF/WOFF/variable fonts এখনো গ্রহণ করা হয় না।
- Candidate designer-এ existing uploaded image background + editable layer positions ব্যবহৃত হয়। পৃথক HTML/CSS template library with template save/duplicate/delete এই patch-এ সম্পূর্ণ যোগ করা হয়নি।
- Windows `.exe` artifact GitHub Actions-এ তৈরি হবে; এখানে `.exe` build হয়েছে বলে দাবি করা হচ্ছে না।
