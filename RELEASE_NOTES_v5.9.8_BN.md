# VoterSlip Pro v5.9.8 — বাংলা টেক্সট কাটাছেঁড়া রোধ ও বাম-এলাইনমেন্ট

## ব্যবহারকারীর রিপোর্ট অনুযায়ী সংশোধন
- ভোট কেন্দ্র, ভোটার এলাকা, ভোট গ্রহণের তারিখ এবং ওয়ার্ড নম্বরের PDF metadata এখন বাম দিক থেকে align হয়।
- প্রতিটি Text Box-এর ভেতরে horizontal ও vertical safe padding যোগ করা হয়েছে, যাতে বাংলা যুক্তাক্ষর/মাত্রা বক্সের কিনারায় লেগে কাটা না যায়।
- Text wrapping-এ `overflow-wrap:anywhere` এবং `word-break:break-word` যোগ করা হয়েছে; লম্বা শব্দও বক্সের মধ্যে ভাঙতে পারে।
- line-height 1.18 করা হয়েছে এবং auto-fit সর্বোচ্চ 12pt থেকে প্রয়োজন হলে 6pt পর্যন্ত যায়।
- Date এবং Ward-এর আলাদা Box-এর মাঝে layout gutter বজায় রাখা হয়েছে; দুই দিকের inner padding দৃশ্যমান gap বাড়ায়।
- PDF-এ metadata image আর measured line-height অনুযায়ী vertically crop/shift করা হয় না; সম্পূর্ণ fixed box-এ render হয়।
- Designer ও print preview উভয় জায়গায় metadata label বাম-এলাইনমেন্ট ও padding দেখায়।

## Overflow আচরণ
লেখা 6pt-এও নির্ধারিত বক্সে না ধরলে PDF export কাটা লেখা দিয়ে সফল হবে না; নির্দিষ্ট Box বড় করা বা লেখা সংক্ষিপ্ত করার validation error দেবে। Box-এর x/y/width/height স্বয়ংক্রিয়ভাবে বদলায় না।

## যাচাই
- Python Regression Tests: 58 passed.
- Bengali text visual-bound checks: passed.
- Long Bengali metadata wrapping: passed.
- Left alignment and date/ward gutter checks: passed.
- ZIP integrity: verified.
- Windows Electron installer: এই পরিবেশে build করা হয়নি।
