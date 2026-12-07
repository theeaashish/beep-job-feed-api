# Notes

- City alias lookup and duplicate detection treated capitalization as significant.
- Experience parsing used the upper end of ranges, hiding jobs that accept freshers.
- I normalized city and duplicate comparisons and used the minimum experience value.
- Filtering before deduplication preserved 12 additional eligible jobs (176 versus 164).
- I added search and a FastAPI endpoint backed by the bundled JSON loaded at startup.
- I skipped a database, caching, and pagination because the dataset has 325 static records.
- Dataset updates require a restart. The app is configured for Vercel and was verified locally.
