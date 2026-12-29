# VoterSlip Pro — বাস্তব PDF যাচাই রিপোর্ট

## এই Source-এ করা পরিবর্তন
- `_text_voter_blocks()` এখন একই shared serial anchor ব্যবহার করে; সিরিয়ালের পরে `. , ، । : ：` অথবা separator না থাকলেও `নাম:` anchor শনাক্ত করে।
- PDF text extraction-এ unsupported punctuation থেকে তৈরি `NUL` control character বাদ দিয়ে serial anchor পরীক্ষা করা হয়।
- এই আচরণের জন্য নতুন regression test যোগ করা হয়েছে।
- ব্যবহারকারীর দেওয়া `bangla_election_voter_slip_generator.html` ফাইলটি `resources/templates/`-এ reference asset হিসেবে যুক্ত করা হয়েছে।

## বাস্তব PDF Import ফলাফল
এই মেশিনে 155 DPI import setting-এ প্রকৃত Import Engine দিয়ে চালানো হয়েছে:

| PDF | পৃষ্ঠা | শনাক্ত ভোটার | Verified serial | সময় |
|---|---:|---:|---:|---:|
| 510406 / সোনাপুর | 111 | 1,860 | 1,860 | 4.49 sec |
| 510409 / চরপাতা | 51 | 869 | 869 | 2.06 sec |
| **মোট** | **162** | **2,729** | **2,729** | **6.53 sec** |

- দুই তালিকায় প্রথম পৃষ্ঠা cover/details; দ্বিতীয় পৃষ্ঠা ফাঁকা। Import-এ প্রথম পৃষ্ঠা skip করা হয়েছে এবং ফাঁকা পৃষ্ঠা থেকে কোনো voter record তৈরি হয়নি।
- উভয় PDF-তেই সব শনাক্ত record-এর serial verified; unverified count 0।
- সোনাপুর: 1,860 record; চরপাতা: 869 record।
- Serial display-এ leading zero রাখা হয়; sorting ও duplicate check-এ numeric value ব্যবহার হয়।

## Crop নমুনা পরীক্ষা
দুই PDF-এর প্রথম তিনটি voter crop (মোট ৬টি) render করে চোখে পরীক্ষা করা হয়েছে। নমুনাগুলোতে বাইরের cell border বা পাশের ভোটারের লেখা দেখা যায়নি; বাংলা লেখা ও voter ID দৃশ্যমান ছিল। এটি sample inspection—সব 2,729 crop-এর pixel-by-pixel manual certification নয়।

## Cut & Stack PDF পরীক্ষা
- সোনাপুর: 1,860 slips, 4-up, Cut & Stack, 75 DPI → 465 pages, 18,049,536 bytes, 32.05 sec। PDF reopen করে 465 pages যাচাই করা হয়েছে।
- চরপাতা: 869 slips, 4-up, Cut & Stack, 75 DPI → 218 pages, 8,672,448 bytes, 15.22 sec। PDF reopen করে 218 pages যাচাই করা হয়েছে।
- এই সময়গুলো এই পরীক্ষার পরিবেশের ফল; অন্য কম্পিউটার/প্রিন্টারে একই সময়ের নিশ্চয়তা নয়। Millisecond completion বাস্তবসম্মত নয়।

## Automated tests
- `python -m unittest discover -s tests -v` — **34/34 passed**।
- `python -m compileall -q python-engine scripts tests` — syntax check passed।

## এখনো সম্পূর্ণ নয় — গুরুত্বপূর্ণ
1. `resources/templates/bangla_election_voter_slip_generator.html` হলো আপনার দেওয়া পাঁচ-ডিজাইনের standalone HTML reference; এটি এখনো Candidate Form/Database-এর সঙ্গে live-bind করা হয়নি।
2. বর্তমান PDF export engine-এ পাঁচটি HTML template নির্বাচন করে সরাসরি PDF render করার integrated template manager এখনো নেই। বর্তমান Candidate Designer-এর image-background + overlay workflow-ই PDF export-এ ব্যবহৃত হয়।
3. Scanned/image-only PDF-এর জন্য OCR serial detection এবং OCR-verified crop boundary নেই; এই দুই পরীক্ষিত PDF text-layer PDF।
4. npm/TypeScript/Electron build এবং Windows NSIS installer এই Linux test environment-এ চালানো হয়নি। GitHub Actions-এর Windows run সফল না হওয়া পর্যন্ত `.exe` build certified নয়।
5. Print hardware-এর cut/stack alignment লক্ষ্য প্রিন্টারে test করা হয়নি।

**Release status: Source-level improvements and the two supplied text-layer PDFs are tested. This is not yet a fully feature-complete release because the multi-HTML-template manager/export integration and scanned-PDF OCR are outstanding.**
