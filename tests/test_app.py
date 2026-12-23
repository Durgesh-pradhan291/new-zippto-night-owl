from pathlib import Path
from streamlit.testing.v1 import AppTest
APP = str(Path(__file__).resolve().parents[1] / "app.py")
at = AppTest.from_file(APP, default_timeout=60).run()
m = lambda: {x.label: x.value for x in at.metric}
assert not at.exception, at.exception
assert m()["Orders"] == "173,726", m()
at.multiselect(key="hour_band").set_value(["00-04 Night"]).run()
assert not at.exception
assert (m()["Orders"], m()["Margin / order"], m()["Repeat rate"], m()["On-time"]) == ("29,343", "₹-21.52", "85.7%", "80.3%"), m()
at.multiselect(key="city").set_value(["Hyderabad"]).run()
assert m()["Margin / order"] == "₹-52.14", m()
at.slider(key="week").set_value((1, 8)).run()
assert not at.exception and at.warning, "night before launch should be empty"
print("DASHBOARD CHECKS PASSED")
# Ask the data: safety and flow, with a stand-in for the LLM
import sys
sys.path.insert(0, str(Path(APP).parent))
import genai
con = genai.connect()
for bad in ["DROP TABLE orders", "SELECT 1; DELETE FROM orders", "SELECT * FROM read_csv('/etc/passwd')",
            "COPY orders TO 'x.csv'", "SET enable_external_access=true", "ATTACH 'x.db'"]:
    try:
        genai.run_sql(con, bad); raise SystemExit("UNSAFE query ran: " + bad)
    except SystemExit:
        raise
    except Exception:
        pass
replies = iter(["SELECT nope FROM orders", "```sql\nSELECT count(*) AS n FROM orders\n```", "316,981 orders."])
sql, table, text = genai.ask(con, "how many?", lambda p: next(replies))
assert table.n[0] == 316981 and text == "316,981 orders."
assert genai.ask(con, "weather?", lambda p: "NO_ANSWER")[0] is None
for q in genai.EXAMPLES.values():
    assert len(genai.run_sql(con, q))
# What-if defaults and scenarios must match the memo
at = AppTest.from_file(APP, default_timeout=90).run()
assert m()["Night profit after refunds"] == "₹-10.11 lakh", m()
at.toggle[0].set_value(False).run()
assert m()["Night profit after refunds"] == "₹-7.23 lakh", m()
next(x for x in at.multiselect if x.label == "Cities open at night").set_value(["Bengaluru", "Mumbai"]).run()
assert m()["Night profit after refunds"] == "₹-1.77 lakh" and not at.exception, m()
next(b for b in at.button if b.label.startswith("Are night")).click().run()
assert not at.exception and at.code
print("CHAT SAFETY, CHAT FLOW AND WHAT-IF CHECKS PASSED")
