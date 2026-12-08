# Raseed — Demo Video Script

**Duration:** ~3 minutes

---

## Scene 1: Introduction (0:00–0:30)

**Visual:** Terminal window + Streamlit browser tab side by side

**Narration:**
"Meet Raseed — a Bill and Receipt Analyzer that reads receipt images, extracts structured data, and logs it to a growing CSV expense file. It handles three key outputs: validated JSON, a growing CSV log, and automatic flagging when the total doesn't match the sum of items."

---

## Scene 2: CLI Demo (0:30–1:15)

**Visual:** Terminal showing CLI commands

**Narration:**
"Let's start with the CLI. We'll run a normal receipt first:"

```bash
python raseed.py sample_receipts/04_local_kirana.png --verbose
```

**Visual:** Show output — shop name, date, 4 items, total 442.00, ✓ match

**Narration:**
"All checks pass. Now let's run a receipt with a wrong total:"

```bash
python raseed.py sample_receipts/05_mismatch_freshmart.png --verbose
```

**Visual:** Show output — 🚩 TOTAL MISMATCH, gap=33.0, mismatch_note

**Narration:**
"The total says 100 rupees but the items only add up to 67. Raseed flags this with a mismatch note: 'gap equals 33, possible tax or service charge.'"

---

## Scene 3: Three Outputs (1:15–2:00)

**Visual:** Show three files side by side

**Narration:**
"Every receipt produces three outputs. First, validated JSON:"

```bash
cat receipts_json/sharma_kirana_store_2024-12-12.json
```

**Visual:** Show JSON with shop_name, date, items, total, mismatch fields

**Narration:**
"Second, the CSV expense log keeps growing with every receipt:"

```bash
cat expenses.csv
```

**Visual:** Show CSV with headers and rows

**Narration:**
"Each row has a fingerprint for duplicate detection, the shop name, date, item count, totals, and the mismatch flag. Third, flagged receipts are clearly marked in both formats."

---

## Scene 4: Streamlit UI (2:00–2:45)

**Visual:** Streamlit running at localhost:8501

**Narration:**
"For a more visual experience, Raseed comes with a Streamlit web interface:"

```bash
streamlit run app.py
```

**Visual:** Upload a receipt → show extracted data panel

**Narration:**
"Upload any receipt image — JPG, PNG, or WebP. The UI shows the original image alongside the extracted data."

**Visual:** Click through the three tabs — JSON, CSV, Flagged

**Narration:**
"Three tabs show the validated JSON, the full CSV log, and any flagged receipts with their mismatch details."

---

## Scene 5: Test Suite & Wrap (2:45–3:00)

**Visual:** Test suite output

```bash
python tests/test_full_pipeline.py
```

**Narration:**
"The full test suite runs all 12 sample receipts and reports 100% accuracy across every field. Raseed is ready for real-world expense tracking."

**Visual:** Fade to project logo + GitHub link

**Narration:**
"Raseed — because manual receipt entry is slow. Find it at github.com/itsdivyaXhiii11/Raseed."

---

## End
