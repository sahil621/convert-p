# Document Router

A local-first, AI-powered document classification and routing service.

Drop in a document (PDF, DOCX, or TXT), and the service:

1. **Extracts text** from the file.
2. **Classifies** it into one of your configured categories using a local LLM
   (via [Ollama](https://ollama.com) — no data leaves your machine, no API keys).
3. **Routes** it — moves the file into a destination folder (and/or calls a
   webhook) based on rules you define in `routing_rules.yaml`.

Built with FastAPI. No cloud AI dependency required.

## Why local?

Everything runs on your machine. The classifier talks to a locally-running
Ollama server (`http://localhost:11434` by default) — nothing is sent to a
third-party API. This makes it a good fit for sensitive documents
(contracts, invoices, HR paperwork, medical intake forms, etc.).

## Quickstart

```bash
# 1. Install Ollama and pull a model (one-time setup)
#    https://ollama.com/download
ollama pull llama3.2

# 2. Install Python deps
pip install -r requirements.txt

# 3. Copy the example env file and adjust if needed
cp .env.example .env

# 4. Run the API
uvicorn app.main:app --reload

# 5. Try it
curl -X POST http://localhost:8000/documents/route \
  -F "file=@sample_docs/sample_invoice.txt"
```

Interactive API docs: http://localhost:8000/docs

## Configuring categories & routing

Edit `routing_rules.yaml`:

```yaml
categories:
  - name: invoice
    description: Bills, invoices, or payment requests from a vendor
    destination: ./routed/invoices
  - name: contract
    description: Legal agreements, contracts, or terms of service
    destination: ./routed/contracts
  - name: resume
    description: A CV or job application resume
    destination: ./routed/resumes
  - name: other
    description: Anything that doesn't clearly fit another category
    destination: ./routed/other

# Optional: POST classification results to a webhook after routing
webhook_url: null
```

Add as many categories as you like — the classifier prompt is built
dynamically from this file, so no code changes are needed.

## API

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Liveness check |
| `/categories` | GET | List configured categories |
| `/documents/classify` | POST | Upload a file, get back category + confidence + reasoning (no routing) |
| `/documents/route` | POST | Upload a file, classify it, and move it to its destination folder |

## Project layout

```
document-router/
├── app/
│   ├── main.py         # FastAPI app & routes
│   ├── config.py        # Loads routing_rules.yaml
│   ├── models.py         # Pydantic schemas
│   ├── parsers.py        # PDF / DOCX / TXT text extraction
│   ├── classifier.py      # Ollama-backed classification
│   └── router.py         # Routing logic (move file, webhook, audit log)
├── tests/                 # pytest suite (classifier is mocked, no Ollama needed to run tests)
├── routing_rules.yaml     # Your categories + destinations
├── requirements.txt
└── .env.example
```

## Running tests

```bash
pip install -r requirements.txt
pytest
```

Tests mock the Ollama client, so the full suite runs without a local model
installed.

## Swapping the model

Set `OLLAMA_MODEL` in `.env` to any model you've pulled (e.g. `mistral`,
`llama3.2`, `qwen2.5`). Set `OLLAMA_HOST` if Ollama runs on a different
host/port.

## Notes / limitations

- Classification quality depends on the local model you choose — smaller
  models will need more prompt tuning for tricky documents.
- No OCR: scanned image-only PDFs won't extract text. Add a tool like
  `pytesseract` if you need that.
- Routing currently supports "move to folder" + optional webhook. Extend
  `app/router.py` for things like email or a message queue.

## License

MIT — do whatever you want with it.
