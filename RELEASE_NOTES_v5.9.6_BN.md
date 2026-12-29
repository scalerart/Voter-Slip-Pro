# VoterSlip Pro v5.9.6 — Fixed Position Text Boxes

## পরিবর্তন
- ভোট কেন্দ্র, ভোটার এলাকা, ভোট গ্রহণের তারিখ, ওয়ার্ড নম্বর এবং ভোটারের তথ্যের সংরক্ষিত Text Box অবস্থান আর PDF Export-এর সময় স্বয়ংক্রিয়ভাবে সরানো বা বড় করা হয় না।
- প্রতিটি Metadata Text Box-এর জন্য নির্ধারিত আয়তক্ষেত্রের Clip Path প্রয়োগ করা হয়েছে; লেখা বক্সের বাইরে আঁকা যাবে না।
- ১২ pt ফন্ট অপরিবর্তিত থাকে। নির্ধারিত বক্সে লেখা না ধরলে Export বন্ধ করে সংশ্লিষ্ট ফিল্ড, প্রয়োজনীয় উচ্চতা ও করণীয় জানায়।
- একাধিক Text Box পরস্পরের ওপর পড়লে বা স্লিপের সীমানার বাইরে থাকলে Export validation ব্যর্থ হয়।
- UI-তে fixed-position ও overflow validation-এর নির্দেশনা যোগ করা হয়েছে।

## যাচাই
- Python regression tests: 55 passed.
- Python compilation: passed.
- Windows Electron installer / TypeScript build: এই পরিবেশে যাচাই করা হয়নি।
