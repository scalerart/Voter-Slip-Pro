# VoterSlip Pro v5.6.1 — RPC Fix

## সংশোধন
- `get_candidates` RPC handler যোগ করা হয়েছে।
- Candidate profile তালিকা SQLite থেকে `id DESC` ক্রমে ফেরত দেয়।
- কোনো candidate না থাকলে খালি array ফেরত দেয়।
- populated ও empty database-এর জন্য regression test যোগ করা হয়েছে।

## কেন সমস্যা হচ্ছিল
Import Voter PDF পেজ খোলার সময় React startup-এ `get_candidates` RPC কল করত। কিন্তু Python engine-এর `handle_request()`-এ ওই method অনুপস্থিত ছিল। ফলে `Unknown method: get_candidates` ত্রুটি আসত।

## পরীক্ষা
Windows Electron installer এই প্যাচ তৈরির পরিবেশে তৈরি/চালানো হয়নি। Windows-এ `npm install`, `npm run typecheck`, `npm run test:python`, `npm run dist:win` চালিয়ে যাচাই করতে হবে।
