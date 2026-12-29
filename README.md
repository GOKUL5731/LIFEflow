# LIFEflow · Personal information management

LIFEflow turns shared text and receipts into searchable records, tasks and reminders. A confirmation step lets users review suggested actions. The backend also tracks warranties and recurring costs.

[Intelligence services](backend/app/intelligence) · [Finance tests](backend/test_finance_v14.py) · [Evaluation data](backend/tests/benchmark_data/dataset_v1.json)

## Run locally

Use Python in a virtual environment and Node.js. Supply your own Firebase web settings in web/.env.local. Configure Google OAuth separately for Drive.

```powershell
cd backend
python -m pip install -r requirements.txt pytest
python -m pytest tests test_finance_v14.py test_llm.py -q
cd ../web
npm ci
npm run build
```

## Evaluation and limits

Tests cover action confirmation, reminder persistence, receipts, duplicate detection and provider fallback. Real reminder delivery and Drive synchronization require account-level tests.
