# VoterSlip Pro — QA Status (2026-12-31)

## এই সোর্স প্যাকেজে যাচাইকৃত
- `python -m unittest discover -s tests -v`: **81/81 passed**.
- `python -m compileall -q python-engine scripts tests`: passed.
- নতুন ইনস্টলে Dark theme ডিফল্ট; সংরক্ষিত Light পছন্দ থাকলে তা অক্ষুণ্ণ থাকে।
- প্রথম পাতার gender parsing-এ একটি ভুল শ্রেণিবিন্যাসের ঝুঁকি সংশোধন করা হয়েছে: কভার পেজে পুরুষ ও মহিলা উভয় ভোটারের মোট সংখ্যা থাকলে শুধু সংখ্যা দেখে লিঙ্গ নির্ধারণ করা হবে না; স্পষ্ট তালিকা-শিরোনাম/লিঙ্গ লেবেলকে অগ্রাধিকার দেওয়া হবে। দ্ব্যর্থক হলে gender অনির্ধারিত থাকবে। এ জন্য ২টি regression test যোগ করা হয়েছে।
- ZIP integrity packaging-এর পরে পরীক্ষা করা হয়েছে।

## এখনো পূর্ণাঙ্গভাবে যাচাই করা হয়নি — এই প্যাকেজকে Windows final installer বলা যাবে না
- এই পরিবেশে npm dependency installation timeout হয়েছে; `node_modules` তৈরি হয়নি। তাই TypeScript typecheck, Vite web build ও Electron build চালানো যায়নি।
- Windows NSIS installer/EXE তৈরি এবং Windows-এ smoke-test করা হয়নি।
- ব্যবহারকারীর বাস্তব ইউনিয়নের সব ধরনের PDF-এ OCR ফল, প্রতিটি voter crop এবং generated PDF-এর visual/end-to-end acceptance test করা হয়নি।
- OCR ফলের কাঠামোগত পরীক্ষা পাস করলেও প্রতিটি নাম/ভোটার নম্বর শতভাগ সঠিক—এমন নিশ্চয়তা দেয় না। সন্দেহজনক OCR তথ্য যাচাই করা প্রয়োজন।
- বড় ফোল্ডারে import ও batch generation-এর নির্দিষ্ট হার্ডওয়্যারে benchmark করা হয়নি; তাই নির্দিষ্ট সময়ের performance guarantee দেওয়া হচ্ছে না।

## চালানোর আগে
1. Windows-এ Node.js 20+ এবং npm 10+ ইনস্টল করুন।
2. প্রজেক্ট ফোল্ডারে `npm install` চালান।
3. `npm run check` চালিয়ে TypeScript, web build এবং Python tests যাচাই করুন।
4. Windows installer তৈরির জন্য `npm run dist:win` চালান।
5. প্রথমে কপি করা পরীক্ষামূলক database ও কয়েকটি প্রতিনিধি PDF দিয়ে import, duplicate detection, crop এবং batch output যাচাই করুন।
