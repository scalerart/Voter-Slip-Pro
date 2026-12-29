# VoterSlip Pro v5.10.1 — Windows Build Test Fix

## সমাধান
GitHub Actions-এর Windows build job-এ `test_export_requires_verified_records`-এর সময় `TemporaryDirectory` cleanup-এ SQLite database file locked (`PermissionError: [WinError 32]`) হচ্ছিল।

পরীক্ষার `get_conn` mock-গুলো এখন production-এর `ClosingSQLiteConnection` ব্যবহার করে। এতে transaction শেষ হলে SQLite handle deterministicভাবে close হয় এবং Windows-এ temporary database ফাইল মুছতে বাধা থাকে না।

## যাচাই
- `python -m unittest discover -s tests -v` — 63/63 passed
- Python compile check — passed
- সম্পূর্ণ Windows GitHub Actions/Installer build এই পরিবেশে চালানো হয়নি; GitHub Actions-এ পুনরায় চালিয়ে Windows confirmation নিতে হবে।
