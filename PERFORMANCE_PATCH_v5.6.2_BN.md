# VoterSlip Pro v5.6.2 — Performance & Layout Patch

## এই প্যাচে যা পরিবর্তন হয়েছে

1. **PDF page rendering memory optimization:** MuPDF pixmap-এর RGB buffer Pillow-তে zero-copy `Image.frombuffer` দিয়ে ব্যবহার করা হয়েছে। আগের `Image.frombytes(..., pix.samples)` পদ্ধতিতে পূর্ণ source page-এর অতিরিক্ত memory copy হতো।
2. **Bounded memory:** আগের মতো একবারে একটি source page render/cache হয়; পরের source page-এ গেলে আগের page image বন্ধ করা হয়।
3. **Balanced default quality:** নতুন ইনস্টলে PDF raster quality default 200 DPI থেকে 150 DPI করা হয়েছে। Settings-এ 100 DPI দ্রুত output-এর জন্য এবং 200/300 DPI বেশি detail-এর জন্য বেছে নেওয়া যাবে। আগে থেকে সংরক্ষিত DPI setting ব্যবহারকারীর পছন্দ হিসেবে অপরিবর্তিত থাকবে।
4. **Polling-center clipping fix:** ভোট কেন্দ্রের লেখা এখন text box-এর মধ্যে wrap/auto-fit হয়; লম্বা নাম এক লাইনে বক্সের বাইরে কেটে যাওয়ার বদলে জায়গা অনুযায়ী একাধিক লাইনে বসবে। Standard slip layout-এও প্রথম metadata row wrap করতে পারবে।

## যাচাই

- Python unit tests: **45/45 passed**
- Python compileall: passed
- Windows Electron installer build: এই পরিবেশে চালানো হয়নি; `node_modules` ইনস্টল করা নেই।
- 1,860 স্লিপ / 310 পৃষ্ঠার বাস্তব PDF benchmark: মূল voter PDF ও Windows target machine ছাড়া যাচাই করা যায়নি। তাই কয়েক সেকেন্ডে PDF হবে—এমন দাবি করা হচ্ছে না।

## Font availability

এই source archive-এ আগে থেকে থাকা PDF fonts হলো Noto Sans Bengali Regular ও Bold। UI-তে TTF/OTF custom font import সুবিধা আছে। Screenshot-এ থাকা Hind Siliguri, Noto Serif Bengali, Baloo Da 2, Tiro Bangla এবং Kalpurush-এর font binary মূল archive-এ ছিল না; সেগুলোকে bundled বলা হচ্ছে না। এগুলো যুক্ত করতে সংশ্লিষ্ট বৈধ TTF/OTF ফাইল source-এ যোগ করে build/test করতে হবে। Kalpurush-এর redistribution terms আলাদাভাবে যাচাই করা প্রয়োজন।

## Build

Windows-এ Node.js 20+ এবং Python dependencies ইনস্টল করে `scripts\\setup-windows.ps1` ও `scripts\\build-windows.ps1` চালান। Build সফল না হওয়া পর্যন্ত এটিকে tested Windows installer হিসেবে বিবেচনা করবেন না.
