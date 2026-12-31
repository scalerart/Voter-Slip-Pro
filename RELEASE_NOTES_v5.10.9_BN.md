# VoterSlip Pro v5.10.9 — Batch Metadata Isolation

## সংশোধন
- ব্যাচ PDF তৈরির সময় UI-তে নির্বাচিত একক PDF-এর কেন্দ্র/এলাকা/ওয়ার্ড override আর সব PDF-তে পাঠানো হয় না।
- RPC স্তরেও batch request থেকে single-PDF override উপেক্ষা করা হয়; প্রতিটি PDF নিজস্ব import record-এর কেন্দ্র, এলাকা ও ওয়ার্ড ব্যবহার করে।
- দুইটি ভিন্ন import-এর metadata পৃথক থাকার regression test যোগ করা হয়েছে।
- package version 5.10.9-এ উন্নীত করা হয়েছে।

## যাচাই
- Python regression suite: 81/81 passed.
- Python compileall: passed.
- npm install এই পরিবেশে timeout হয়েছে; TypeScript/Vite/Electron build এবং Windows installer এখানে যাচাই করা যায়নি।
- বাস্তব ইউনিয়ন PDF দিয়ে OCR ও visual acceptance test এখনো প্রয়োজন।
