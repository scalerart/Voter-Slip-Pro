# VoterSlip Pro v5.7.0 — Final source package

এই রিলিজে PDF export-এর অপ্রয়োজনীয় per-text SQLite lookup সরানো হয়েছে, দ্রুত ডিফল্ট DPI 100 করা হয়েছে, ভোট কেন্দ্রের টেক্সট বক্স বড় করা হয়েছে এবং ছয়টি বাংলা ফন্টের selector যোগ করা হয়েছে।

## Windows-এ চালানোর নিয়ম
1. ZIP Extract করুন।
2. প্রথমবার ইন্টারনেট সংযোগ চালু রাখুন।
3. PowerShell-এ `Set-ExecutionPolicy -Scope Process Bypass` চালান।
4. `scripts\setup-windows.ps1` চালান — এটি প্রয়োজনীয় চারটি অতিরিক্ত ফন্ট ডাউনলোড করবে এবং Python/Node dependencies ইনস্টল করবে।
5. `scripts\build-windows.ps1` চালান — এটি font pack যাচাই, Python engine, frontend, Electron এবং Windows installer build করবে।
6. Installer `dist-installer` ফোল্ডারে তৈরি হওয়ার কথা।

## Font pack status in this source ZIP
Noto Sans Bengali (Regular/Bold) এবং Noto Serif Bengali (Regular) ফাইলসহ দেওয়া হয়েছে। Hind Siliguri, Baloo Da 2, Tiro Bangla এবং Kalpurush `scripts\download-fonts.ps1` দিয়ে Windows setup/build-এর সময় ডাউনলোড হবে। Build script সব ফন্ট উপস্থিত না থাকলে থেমে যাবে; অসম্পূর্ণ font pack দিয়ে EXE বানাবে না।

## Validation
- Python unit tests: 47/47 passed.
- Python compile checks: passed.
- Real supplied PDF tests: 1,860 voters and 869 voters; page count, blank-page count and searchable polling-center field checked.
- This environment did not have npm dependencies or Windows PowerShell, so TypeScript/Electron/NSIS build and remote font downloads are not claimed as verified here.
- Benchmark details: `PERFORMANCE_PATCH_v5.7.0_BN.md`.
