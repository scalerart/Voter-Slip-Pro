# VoterSlip Pro v5.9.1 — Mouse Multi-Select & Group Transform

## Slip Designer পরিবর্তন
- পাঁচটি ডেটা লেয়ার (ভোটার তথ্য, ভোট কেন্দ্র, ভোটার এলাকা, ওয়ার্ড নম্বর, ভোট গ্রহণের তারিখ) এখন Ctrl/Shift + Mouse Click দিয়ে একাধিক নির্বাচন করা যায়।
- নির্বাচিত লেয়ারগুলোর চারপাশে একক Group Selection Box এবং আটটি Resize Handle দেখা যায়।
- চার কোণার Handle টানলে নির্বাচিত লেয়ারগুলোর অবস্থান ও মাপ একই অনুপাতে/দিকনির্দেশে একসঙ্গে বদলায়।
- বাম/ডান পাশের Handle টানলে নির্বাচিত লেয়ারগুলো আড়াআড়ি (horizontal) লম্বা বা ছোট হয়।
- উপর/নিচের Handle টানলে উল্লম্ব (vertical) মাপ বদলায়।
- নির্বাচিত লেয়ারের ভেতরে ড্র্যাগ করলে পুরো গ্রুপ একসঙ্গে সরানো যায়।
- গ্রুপ সরানো ও Resize করার সময় সব লেয়ার ক্যানভাসের ০–১০০% সীমার মধ্যে রাখা হয়।
- একক লেয়ার নির্বাচন, সব নির্বাচন, নির্বাচন বাতিল, Reset এবং আগের Width/Height ইনপুট নিয়ন্ত্রণ রাখা হয়েছে।
- বিদ্যমান DEFAULT_TEMPLATE_LAYOUT ও সংরক্ষিত template_layout schema অপরিবর্তিত; পুরোনো প্রোফাইলের অবস্থান হারাবে না।

## ব্যবহার
1. Upload Slip Design খুলুন।
2. একটি লেয়ারে সাধারণ ক্লিক করুন।
3. আরও লেয়ার যোগ করতে Ctrl অথবা Shift চেপে প্রতিটি লেয়ারে ক্লিক করুন।
4. চারপাশের Group Selection Box-এর কোণা বা পাশের Handle মাউস দিয়ে টানুন।
5. গ্রুপ সরাতে নির্বাচিত লেয়ারের ভেতর থেকে টানুন।

## যাচাই
- Python regression suite: 47 tests passed.
- npm dependency install এই build environment-এ timeout হওয়ায় পূর্ণ TypeScript/Vite/Electron build সম্পন্ন করা যায়নি। Windows installer-কে verified বলা হচ্ছে না।
