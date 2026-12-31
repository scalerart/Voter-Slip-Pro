# VoterSlip Pro v5.11.0 — QA Candidate (not a certified final release)

## এই সংস্করণে সংশোধন
- ওয়ার্ড নম্বর import-এর সময় ASCII digit থাকলেও বাংলা অঙ্কে normalize হয়।
- Import metadata edit RPC-তেও ওয়ার্ড নম্বর বাংলা অঙ্কে normalize হয়।
- PDF slip generation-এ ward override ও সংরক্ষিত ward বাংলা অঙ্কে render হয়।
- House-wise Word export-এর location heading-এ ward বাংলা অঙ্কে দেখানো হয়।
- UI-তে ওয়ার্ড ইনপুটে ইংরেজি অঙ্ক টাইপ করলেও বাংলা অঙ্কে রূপান্তর হয়; তালিকা ও preview-তেও ward বাংলা অঙ্কে দেখানো হয়।
- UI language preference restart-এর পর সংরক্ষিত থাকে।
- Bengali digit conversion-এর regression tests যোগ হয়েছে।

## পরীক্ষার ফল
- Python compileall: PASS
- Python unit tests: 84/84 PASS
- ZIP integrity: verified after packaging
- Frontend TypeScript/Vite/Electron build: NOT VERIFIED — npm install environment-এ timeout হয়েছে।
- Windows installer/EXE: NOT BUILT OR TESTED.
- Full bilingual UI audit: NOT COMPLETE; some hard-coded Bengali UI strings remain in English mode.
- Real-world multi-PDF OCR accuracy and large-scale performance benchmarks: NOT COMPLETE.

এই কারণে v5.11.0-কে সম্পূর্ণ Final Release বলা হচ্ছে না।
