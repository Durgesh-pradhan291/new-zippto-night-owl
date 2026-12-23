# Zippto Night Owl: are late-night orders making or losing money?
**What I built:** a DuckDB cleaning and margin pipeline that answers the 12 questions, with an independent pandas check.    
**What I found:** nights lose ₹21.52 per order; free delivery lifted night orders 14.9% but the lift faded to zero by week 16.    
**What to do:** end the waiver, pause nights in Gurugram and Hyderabad, and gate Bengaluru and Mumbai on break-even.

- Live dashboard: https://new-zippto-night-owl-haedurymmvryxejusehtv8.streamlit.app/
- [Report](report/REPORT.pdf) · [CFO memo](report/CFO_MEMO.pdf) · [Answer table](report/ANSWERS.md)

## Ask the data (GenAI)
Create a free key in Google AI Studio and add `GEMINI_API_KEY = "your-key"` in the Streamlit app's Secrets (locally: `.streamlit/secrets.toml`). Never commit it. Score the chat with `GEMINI_API_KEY=your-key python tests/eval_chat.py`.

## Run
    pip install -r requirements-analysis.txt
    # unzip the challenge dataset's CSV and JSON files into data/raw/
    python run_pipeline.py
    python analysis/experiment.py && python analysis/economics.py && python analysis/scenarios_bonus.py
    python tests/verify.py && python tests/test_app.py
    python report/make_pdf.py      # needs DejaVu fonts (Linux path)
    streamlit run app.py
