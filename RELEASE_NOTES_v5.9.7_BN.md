# VoterSlip Pro v5.9.7 — Fixed-Box Auto-Fit Text

## ব্যবহারকারীর অনুরোধ অনুযায়ী পরিবর্তন
- ভোট কেন্দ্র, ভোটার এলাকা, ভোট গ্রহণের তারিখ ও ওয়ার্ড নম্বরের saved x/y/width/height অপরিবর্তিত থাকে।
- প্রতিটি বাংলা Text Box-এ লেখা তার নির্ধারিত আয়তক্ষেত্রের ভেতরেই auto-fit হয়; বক্স সরানো, বড় করা বা পাশের ফিল্ডের জায়গা বদলানো হয় না।
- ফন্ট ১২ pt থেকে শুরু হয়। নির্ধারিত বক্সে ১২ pt না ধরলে সবচেয়ে বড় মানানসই ফন্ট বেছে নেয় (সর্বনিম্ন ৮ pt); ৮ pt-এও না ধরলে পরিষ্কার Error দেয়।
- Rendered image-এর pixel size নির্ধারিত Text Box-এর সমান এবং PDF clip path অতিরিক্ত নিরাপত্তা হিসেবে থাকে।
- Date ও Ward একই সারিতে এবং আগের saved layout অনুযায়ী থাকে।
- Preview-তে responsive font sizing যোগ করা হয়েছে।

## গুরুত্বপূর্ণ Typography Note
একটি নির্দিষ্ট ছোট বক্সে ১২ pt অপরিবর্তিত রেখে যেকোনো দৈর্ঘ্যের লেখা সম্পূর্ণ দেখানো গাণিতিকভাবে সম্ভব নয়। তাই ১২ pt হলো সর্বোচ্চ/প্রাধান্যপ্রাপ্ত মাপ; প্রয়োজন হলে ৮–১২ pt-এর মধ্যে স্বয়ংক্রিয়ভাবে মানিয়ে নেয়। বক্সের অবস্থান ও মাপ কখনো বদলায় না।

## পরীক্ষা
- Python regression tests: 56 passed.
- Python compilation: passed.
- Long Bengali text auto-fit PDF generation: passed.
- Exact output image dimensions match assigned text box: covered by regression test.
- Windows Electron installer / TypeScript build: not verified in this environment.
