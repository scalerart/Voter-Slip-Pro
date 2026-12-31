# VoterSlip Pro v5.11.1 — QA Candidate

## এই প্যাচে কাজ
- UI build badge এবং package version 5.11.1-এ সমন্বয় করা হয়েছে।
- English mode-এ House-wise Word export, metadata guidance, import status, OCR controls, candidate fields, slip designer controls এবং batch PDF guidance-এর বেশ কিছু hard-coded বাংলা UI string-এর ইংরেজি অনুবাদ যোগ করা হয়েছে।
- SuggestionInput-এর helper text-ও নির্বাচিত ভাষা অনুযায়ী দেখানোর জন্য language translator prop সংযুক্ত করা হয়েছে।
- ওয়ার্ড নম্বরের UI normalization আগের মতোই বাংলা অঙ্কে রাখে; slip preview-তেও ward render করার সময় Bengali digit normalization প্রয়োগ করা হয়েছে।
- Ctrl/Shift multi-select ও group resize implementation অপরিবর্তিত রাখা হয়েছে; existing regression tests pass করেছে।

## পরীক্ষার ফল
- Python unit tests: 84/84 PASS
- Python compileall: PASS
- TypeScript/TSX syntax transpilation: PASS (global TypeScript transpileModule; এটি পূর্ণ typecheck নয়)
- বাস্তব PDF first-page metadata পরীক্ষা: ৩টি PDF ফাইলের প্রথম পৃষ্ঠা OCR করা হয়েছে; জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড ও লিঙ্গ শনাক্ত হয়েছে।
- Duplicate content check: একই কনটেন্টের দুইটি PDF-এর SHA-256 hash একই পাওয়া গেছে।
- First-page OCR সময়: এই পরিবেশে প্রতি PDF প্রায় 7.1–11.3 সেকেন্ড; এটি কেবল নমুনা benchmark, পুরো ফোল্ডার import benchmark নয়।
- npm install: environment timeout; dependencies ইনস্টল হয়নি।
- পূর্ণ TypeScript typecheck, Vite build, Electron build এবং Windows installer: NOT VERIFIED / NOT BUILT.
- English UI audit এখনো অসম্পূর্ণ; কিছু বাংলা string বাকি থাকতে পারে।
- Real OCR-এর voter-by-voter field accuracy এবং complete multi-PDF batch generation এখনো end-to-end যাচাই হয়নি।

**এই প্যাকেজ QA Candidate, Final Release নয়।** Windows build ও পূর্ণ bilingual UI audit পাস না করা পর্যন্ত Final বলা যাবে না।
