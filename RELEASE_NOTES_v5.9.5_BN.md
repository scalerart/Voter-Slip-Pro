# VoterSlip Pro v5.9.5 — বাংলা Text Box Auto-Fit Fix

## মূল সমস্যা
PDF Export-এর সময় দীর্ঘ বাংলা লেখা ১২ pt ফন্টে নির্ধারিত Text Box-এর উচ্চতায় না ধরলে `টেমপ্লেটের Text Box-এ সম্পূর্ণ বাংলা লেখা ধরানো যাচ্ছে না` Error দেখিয়ে Export বন্ধ হয়ে যেত।

## সমাধান
- ১২ pt বাংলা ফন্টের আকার অপরিবর্তিত রেখে Text Box-এর প্রস্থ অনুযায়ী স্বয়ংক্রিয় line wrapping করা হয়েছে।
- ১২ pt লেখার প্রয়োজনীয় উচ্চতা আগে মাপা হয়; ছোট height-এ লেখা জোর করে squeeze বা clip করা হয় না।
- প্রয়োজন অনুযায়ী ভোট কেন্দ্র, ভোটার এলাকা এবং তারিখ/ওয়ার্ডের row-এর উচ্চতা বাড়ে।
- Row-গুলো নির্ধারিত ক্রমে নিচের দিকে reflow হয়; কেন্দ্র → এলাকা → তারিখ/ওয়ার্ড → ভোটারের তথ্যের মধ্যে overlap করা হয় না।
- তারিখ ও ওয়ার্ড একই row-তে থাকে; ছোট লেখাটি row-এর মধ্যে vertically center করা হয়।
- ভোটারের তথ্যের crop বক্স অবশিষ্ট জায়গা অনুযায়ী সামঞ্জস্য হয়। জায়গা একেবারেই না থাকলে সাধারণ, ব্যাখ্যামূলক বাংলা Error দেখায়—পুরোনো অস্পষ্ট Text Box Error নয়।
- অত্যন্ত সরু Text Box হলে সেটি আড়াআড়ি বড় করার নির্দেশসহ validation দেওয়া হয়।

## পরীক্ষা
- Python Unit Tests: ৫৩টি সফল।
- Python Compilation: সফল।
- দীর্ঘ বাংলা ভোট কেন্দ্র ও ভোটার এলাকা দিয়ে metadata-mode PDF Export: সফল।
- Generated PDF পুনরায় খুলে text layer, page render ও metadata text যাচাই: সফল।
- Visual spot-check: কেন্দ্র, এলাকা, তারিখ/ওয়ার্ডের ক্রম ও wrapping দেখা হয়েছে।

## Build সীমাবদ্ধতা
এই রানটাইমে `node_modules` নেই এবং npm dependency install/Windows Electron build চালানো হয়নি। এটি Source ZIP; Windows Installer হিসেবে যাচাইকৃত নয়। Windows build machine-এ `npm install`, `npm run check`, `npm run dist:win` চালাতে হবে।
