# CodeSense AI

An AI-powered code review, bug detection, refactoring, and unit test generation web app built with **Python**, **Streamlit**, **tree-sitter**, **Pydantic**, and the **OpenAI API**.

## Features

- **Multi-language Input**: Paste code or upload `.py`, `.js`, or `.ts` files with automatic language detection, manual override, size limits, and one-click buggy samples.
- **Deterministic Syntax Pre-Check**: Uses `tree-sitter` to catch syntax errors before calling the AI.
- **Structured AI Review**: Detects logic bugs, security risks, and performance issues with line numbers, severity (`Critical`, `High`, `Medium`, `Low`), plain-language explanations, and suggested fixes—validated via Pydantic.
- **Optimized Code Diff**: Side-by-side diff view with one-click copy and file download.
- **Unit Test Generation**: Generates `pytest` suites for Python and `Jest` suites for JavaScript/TypeScript.
- **Consistent Python Quality Scoring**: Computes an overall `0–100` score and 5 category breakdowns (`Correctness`, `Security`, `Readability`, `Maintainability`, `Performance`) deterministically in Python from the findings.
- **Demo Mode**: Includes built-in realistic mock reviews when no OpenAI API key is configured.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit UI (app.py, src/ui)"] --> VAL["Input & Language Analyzer (src/analyzers/language.py)"]
    VAL --> TS["tree-sitter Syntax Check (src/analyzers/syntax.py)"]
    TS --> AI["OpenAI Structured Reviewer (src/ai/reviewer.py)"]
    AI --> PYD["Pydantic Validation (src/models.py)"]
    TS --> SCORE["Deterministic Python Scorer (src/scoring/calculator.py)"]
    PYD --> SCORE
    SCORE --> DASH["Dashboard, Diff & Tests Tabs"]
```

## Local Setup

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd aiprojects
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set your `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-4o-mini`).
   > Without an API key, the app automatically starts in **Demo Mode (Mock Data)** so you can explore the full UI immediately.

5. **Run the app**
   ```bash
   streamlit run app.py
   ```

## Running Tests

```bash
python -m pytest -v
```

GitHub Actions automatically runs the `pytest` suite on every push and pull request via `.github/workflows/tests.yml`.

## Screenshots

> Replace these placeholders with actual screenshots before publishing your portfolio.

- **Main Editor & Sidebar Settings**: `![CodeSense AI Editor](docs/screenshots/editor.png)`
- **Results Dashboard & Score Gauge**: `![CodeSense AI Dashboard](docs/screenshots/dashboard.png)`
- **Side-by-Side Optimized Diff**: `![CodeSense AI Diff](docs/screenshots/diff.png)`
- **Generated Unit Tests**: `![CodeSense AI Unit Tests](docs/screenshots/unit-tests.png)`

## Deploying to Streamlit Community Cloud

1. Push this repository to GitHub (ensure `.env` and `.streamlit/secrets.toml` are **not** committed—both are in `.gitignore`).
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch (`main`), and main file path (`app.py`).
4. Open **Advanced settings → Secrets** and add:
   ```toml
   OPENAI_API_KEY = "sk-..."
   OPENAI_MODEL = "gpt-4o-mini"
   ```
5. Click **Deploy**.
