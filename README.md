# BillWise AI

> **"Understand your bill. Verify your usage. Know your rights."**

BillWise AI is an AI-powered household utility bill investigation platform designed to solve **"The Bill That Doubled."** Households can upload their current bill, an optional previous bill, and a photograph of their utility meter to investigate sudden bill spikes, verify consumption and tariff calculations, and generate an evidence-backed report.

---

## Key Features

- **Multimodal Document Extraction (Google Gemini):** Extracts structured billing fields from PDF, JPG, JPEG, and PNG utility bills using the official `google-genai` SDK without fabricating missing values.
- **Meter Photograph Analysis (Gemini Vision):** Reads visible meter digits and meter type as supporting evidence, flagging blurry/ambiguous images and comparing readings against billed values.
- **Deterministic Python Investigation Engine:** All arithmetic (consumption deltas, percentage increases, meter reading math, progressive tariff slabs, billing cycle lengths, and surcharge checks) runs in pure Python.
- **Honest 3-Tier Verdicts:**
  - `LIKELY CORRECT` — Usage, cycle length, or tariff slabs explain the increase.
  - `POSSIBLE BILLING ERROR` — Concrete arithmetic, meter, tariff, or surcharge discrepancy detected.
  - `NEEDS VERIFICATION` — Insufficient historical, meter, or tariff evidence.
- **Plain-Language AI Explanations & Evidence Checklists:** Gemini translates verified Python findings into clear answers and generates a tailored checklist (distinguishing general supporting evidence from provider-specific requirements).
- **Interactive Fintech Dashboard & PDF Export:** Plotly comparison charts and one-click downloadable PDF investigation reports.

---

## Project Structure

```text
billwiseai/
├── app.py                      # Streamlit SaaS frontend
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
├── .gitignore                  # Git ignore rules (.env, secrets, venv)
├── .streamlit/
│   └── config.toml             # Streamlit theme & upload settings
├── data/
│   └── sample_tariffs.json     # Synthetic demo tariff schedules
├── modules/
│   ├── __init__.py
│   ├── models.py               # Dataclasses for bills, meter analysis, results
│   ├── gemini_client.py        # Official google-genai SDK wrapper
│   ├── bill_extractor.py       # PDF/image validation & Gemini bill extraction
│   ├── meter_reader.py         # Gemini Vision meter photo analyzer
│   ├── tariff_engine.py        # Slab-based Python tariff verification
│   ├── bill_analyzer.py        # Deterministic Python investigation engine
│   ├── explainer.py            # Gemini plain-language explanation & checklist
│   ├── report_generator.py     # PDF report generator (fpdf2)
│   └── sample_data.py          # 4 synthetic test/demo scenarios
└── tests/
    └── test_analyzer.py        # Automated unit tests
```

---

## Local Setup & Installation

1. **Clone the repository**
   ```bash
   git clone <your-github-repo-url>
   cd billwiseai
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   Copy `.env.example` to `.env` and add your Google Gemini API key (from [Google AI Studio](https://aistudio.google.com/apikey)):
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
   > Never commit `.env` or `.streamlit/secrets.toml` to version control.

5. **Run the application**
   ```bash
   streamlit run app.py
   ```

6. **Run automated tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

---

## Deploying to Streamlit Community Cloud

1. Push your repository to a public (or connected) GitHub repository—confirm `.env` is **not** committed.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your GitHub repository, branch, and set **Main file path** to `app.py`.
4. Open **Advanced settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your_actual_gemini_api_key"
   GEMINI_MODEL = "gemini-2.5-flash"
   ```
5. Click **Deploy**.

---

## Disclaimer

- Built-in demo scenarios and `data/sample_tariffs.json` contain **synthetic data** for demonstration and testing only.
- Meter photographs are treated as **supporting evidence**, not official utility proof.
- BillWise AI never submits complaints automatically.
