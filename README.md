# Zippto Night Owl

Does midnight-to-4 AM delivery burn cash or build a habit? Analysis of 340,249 raw order rows over 16 weeks.

**Answer:** nights lose ₹21.52 per order. End free night delivery, keep nights in Bengaluru and Mumbai with the ₹25 fee, and pause Gurugram and Hyderabad.

- **Report and CFO memo:** [Zippto Night Owl Report](report/Zippto%20Night%20Owl%20Report.pdf)
- **Live dashboard:** https://zippto-night-owl-6xckvbsmdzbtsbbscxhgvj.streamlit.app/
- **12 answers with queries:** [outputs/answer_table.md](outputs/answer_table.md)

## Files

| File | What it does |
|---|---|
| `sql/01_clean.sql` | Cleans the raw data and works out margin |
| `sql/02_answers.sql` | The 12 questions |
| `run_pipeline.py` | Runs both SQL files and checks row counts |
| `verify.py` | Calculates all 12 answers again in pandas, separately |
| `experiment.py` | Experiment tests, novelty check, day-habit check |
| `bonus.py` | Fee scenario and 4-week forecast |
| `app.py`, `ask.py` | Streamlit dashboard and "ask the data" |
| `build_report.py` | Builds the PDF |

## Run it

Unzip the dataset into a folder called `raw`, then:

```
pip install -r requirements.txt -r requirements-analysis.txt
python run_pipeline.py raw
python verify.py raw
python experiment.py
python bonus.py
python build_report.py
streamlit run app.py
```
