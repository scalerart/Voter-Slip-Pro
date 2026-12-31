# VoterSlip Pro v5.10.8 — Regression Fix

- Default Dark mode বজায় রাখা হয়েছে।
- First-page gender classifier সংশোধন: voter count-এ উভয় লিঙ্গের উল্লেখ থাকলে ভুল করে Female নির্বাচন করবে না; explicit gender title/label ব্যবহার করবে এবং ambiguous হলে gender অনির্ধারিত রাখবে।
- Gender parsing-এর জন্য দুটি regression test যুক্ত হয়েছে।
- Python regression suite: 79/79 passed; Python compileall passed.
- Frontend/Electron/Windows build এই প্যাকেজিং পরিবেশে dependency installation timeout-এর কারণে যাচাই করা যায়নি। এটি source package, validated Windows installer নয়।
