# WordPress Webinar/Seminar Field Extractor

Streamlit app to extract (not rewrite) WordPress LP fields from `.docx` or pasted text.

## Features

- `.docx` upload (primary) and pasted text fallback
- One-click extraction (`Run extraction` button)
- OpenAI-based structured extraction with strict no-paraphrase validation + retry
- WordPress field outputs shown in separate copy-friendly code boxes
- JSON download + concatenated TXT download
- Sidebar KPI metrics persisted in `data/kpi.json`

## Requirements

- Python 3.10+
- OpenAI API key

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Set API key in `.env`:

```env
OPENAI_API_KEY=your_api_key_here
```

## Run

```bash
streamlit run app.py
```

## Notes

- `Strict extraction mode` is enabled by default.
- If paraphrasing is detected, the app retries with a stricter prompt.
- `contact_html` is enforced as a fixed constant.
- Defaults:
  - `fee`: `無料`
  - `language`: `日本語`
  - Webinar `location`: `オンラインウェビナー（ツール：ZOOM）`

## File Layout

- `app.py`: Streamlit UI and app flow
- `extractor.py`: DOCX parsing, OpenAI extraction, post-processing
- `validators.py`: paraphrase checks and schema validation
- `config.py`: constants and defaults
- `data/kpi.json`: auto-created KPI storage
- `.env.example`: environment variable template
- `requirements.txt`: dependencies
