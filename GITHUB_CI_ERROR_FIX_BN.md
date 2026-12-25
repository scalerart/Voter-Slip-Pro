# GitHub Actions Error Fix — VoterSlip Pro v5.3.5

আপনার screenshot-এ দুইটি independent failure ছিল।

## 1) WinError 32 — settings.db locked
Python-এর `sqlite3.Connection` context manager `with conn:` transaction commit/rollback করে, কিন্তু connection নিজে থেকে close করে না। পুরোনো `get_conn()` সাধারণ sqlite connection ফেরত দিত, তাই `with get_conn()` ব্যবহারের পরও Windows-এ database file handle খোলা থেকে যেতে পারত।

**Fix:** `ClosingConnection` subclass যোগ করা হয়েছে। `__exit__` transaction handling শেষে `finally`-তে `close()` করে। Regression test temporary database context exit-এর পর সঙ্গে সঙ্গে `os.remove()` করে।

## 2) `features.check("raqm") == False`
Pillow-এর RAQM হলো optional native text-shaping feature; সব Windows wheel-এ এটি উপস্থিত থাকবে—এমন নিশ্চয়তা নেই। আগের test এটিকে unconditional requirement করেছিল, তাই font file ঠিক থাকলেও test fail করত।

**Fix:** Test এখন bundled Bengali TTF ফাইলটি Pillow-তে load এবং text measurement করতে পারে কি না যাচাই করে। Runtime code RAQM থাকলে shaped rendering এবং না থাকলে fallback ব্যবহার করে।

**গুরুত্বপূর্ণ:** RAQM না থাকলে কিছু বাংলা যুক্তাক্ষর/কারের shaping ভিন্ন হতে পারে। তাই GitHub Actions test pass করলেই সব বাংলা যুক্তাক্ষর PDF-এ নিখুঁত—এমন দাবি করা হচ্ছে না। Release-এর আগে Windows installer-এ বাংলা যুক্তাক্ষরসহ visual PDF proof print করে যাচাই করুন। Production-grade shaping নিশ্চিত করতে RAQM-সহ Pillow build বা আলাদা HarfBuzz shaping implementation প্রয়োজন।

## Local validation
- Python unittest: 24/24 passed in this environment.
- Python syntax compile: run before commit.
- Windows Electron `.exe`: এই পরিবেশে build করা হয়নি; GitHub Actions-এ যাচাই করতে হবে।

## GitHub ব্যবহার
ZIP extract করে repository root-এ files replace/merge করুন, commit/push করুন, তারপর Actions-এ `build-windows` workflow চালান। Artifact name: `VoterSlip-Pro-Setup-v5.3.5`.
