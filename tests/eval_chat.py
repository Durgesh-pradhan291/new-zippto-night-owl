"""Scores the live chat against known answers. Run: GEMINI_API_KEY=... python tests/eval_chat.py"""
import os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import genai

CASES = [("How many delivered orders are there across all 16 weeks?", 316981),
         ("What share of orders since launch are night orders, in percent?", 16.89),
         ("What is the average order value of night orders?", 475.08),
         ("What is the on-time percentage at night?", 80.31),
         ("What is the contribution margin per night order?", -21.52),
         ("What is the contribution margin per night order in Hyderabad?", -52.14),
         ("Of customers with a night order, what percent placed 2 or more night orders?", 85.72),
         ("What is the night refund rate in percent?", 2.72),
         ("How many night orders did the free delivery group place?", 15754),
         ("What is the weather in Patna?", None)]

key = os.environ["GEMINI_API_KEY"]; model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
con, passed = genai.connect(), 0
for question, expected in CASES:
    try:
        sql, df, _ = genai.ask(con, question, lambda p: genai.gemini(p, key, model))
        ok = sql is None if expected is None else df is not None and any(
            abs(float(v) - expected) < 0.02 for v in df.select_dtypes("number").to_numpy().ravel())
    except Exception as e:
        ok, sql = False, f"ERROR {type(e).__name__}"
    passed += ok
    print("PASS" if ok else "FAIL", question, "|", sql)
    time.sleep(10)  # free-tier rate limit
print(f"{passed}/{len(CASES)} passed with {model}")
