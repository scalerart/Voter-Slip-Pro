# House-wise Word List — v5.11.2 QA Patch

## What changed
- House-name normalization now handles Bengali Unicode normalization, punctuation/spacing drift, common বাড়ি/বাড়ী variants, and selected common OCR spelling variants (including বেপারী/ব্যাপারী and পাটওয়ারী/পাটওয়ারী).
- Conservative fuzzy matching merges minor OCR/spelling variations while requiring agreement in the identifying first meaningful name token. A shared surname alone is not enough to merge households.
- Numbered addresses are grouped by their normalized house number. Different numbers remain separate; variants such as বাড়ি নং ১২ and বাড়ী নম্বর-১২ normalize to the same number.
- Records without a usable house name/number are kept separate instead of being silently merged into one unknown household.
- House grouping remains scoped by district, upazila, union and ward.
- Word output continues to put one table under each canonical house heading, with voters sorted numerically by voter serial.
- OCR still runs once per page and reuses word boxes for individual voter regions to avoid per-voter Tesseract process overhead.

## QA
- Added tests for spelling-variant merging, numbered-house separation, and avoiding merges based only on a shared family word.
- Python unit suite: 87 tests passed.
- Full desktop build/typecheck was not run in this environment because `node_modules` is not installed. Run `npm install` followed by `npm run check` on the build machine.

## Accuracy note
OCR cannot guarantee perfect recognition of every Bengali character or voter field. The application must preserve uncertain source text and flag incomplete/low-confidence records rather than inventing corrected voter data. Fuzzy house matching is intentionally conservative to reduce false household merges.
