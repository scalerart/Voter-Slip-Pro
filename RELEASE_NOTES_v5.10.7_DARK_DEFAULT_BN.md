# VoterSlip Pro v5.10.7 — ডিফল্ট Dark Mode

## UI পরিবর্তন
- নতুন ইনস্টল বা আগে থিম পছন্দ সংরক্ষণ না থাকলে সফটওয়্যার Dark Mode-এ চালু হবে।
- ব্যবহারকারী Light Mode নির্বাচন করলে সেটি `voterslip-theme` সেটিংসে সংরক্ষিত থাকবে এবং পরবর্তী চালুতেও বজায় থাকবে।
- আগে থেকে সংরক্ষিত `light` পছন্দকে সম্মান করা হয়েছে; `dark` বা কোনো পছন্দ না থাকলে Dark Mode চালু হবে।

## যাচাই
- Python regression tests: 77/77 passed.
- Python byte-compilation: passed.
- TypeScript/Electron build: এই পরিবেশে npm dependencies ইনস্টল না হওয়ায় চালানো যায়নি।
- Windows installer: তৈরি/পরীক্ষা করা হয়নি।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
এই রিলিজে ডিফল্ট থিমের পরিবর্তন নিশ্চিত করা হয়েছে। এটি সব OCR, PDF batch, UI interaction এবং Windows packaging সমস্যার পূর্ণ সমাধানের সার্টিফিকেশন নয়। OCR-এর ফলাফল মূল PDF-এর সঙ্গে যাচাই করতে হবে; অস্পষ্ট তথ্যকে নিশ্চিত তথ্য হিসেবে ধরা যাবে না।
