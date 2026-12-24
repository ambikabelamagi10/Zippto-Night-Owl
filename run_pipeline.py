"""Raw CSVs -> cleaned tables -> 12 answers. Usage: python run_pipeline.py <raw_data_folder>"""
import re, sys, pathlib, duckdb
root = pathlib.Path(__file__).parent
raw = sys.argv[1] if len(sys.argv) > 1 else str(root / "raw")
db = root / "outputs" / "zippto.duckdb"
db.parent.mkdir(exist_ok=True); db.unlink(missing_ok=True)
con = duckdb.connect(str(db))
con.execute((root / "sql/01_clean.sql").read_text().replace("{raw}", raw))

# Row counts before and after each cleaning step
q = lambda s: con.execute(s).fetchone()[0]
steps = [("Raw rows", q("select count(*) from raw_orders")),
         ("After removing duplicates", q("select count(*) from dedup_orders")),
         ("After removing test orders", q("select count(*) from dedup_orders where not is_test")),
         ("After moving refund rows to their own table", q("select count(*) from dedup_orders where not is_test and status<>'REFUNDED'")),
         ("After removing cancelled orders (final)", q("select count(*) from orders"))]
for s in steps: print(f"{s[1]:>9,}  {s[0]}")
assert steps[-1][1] == q("select count(*) from dedup_orders where status='DELIVERED' and not is_test")
assert q("select count(*) from std_orders where city is null or created_ist is null") == 0
assert q("select count(*) from orders") == steps[-1][1]
# Night store cost shares must add up to the full bill (minus any store-night with zero orders)
print("Store-nights with zero orders:", q("select count(*) from store_nights where orders=0"))
assert abs(q("select sum(store_cost_share) from orders") - q("select sum(store_cost) from store_nights where orders>0")) < 1

out = []
for part in re.split(r"\n(?=-- Q\d+ )", (root / "sql/02_answers.sql").read_text()):
    title, sql = part.strip().split("\n", 1)
    res = con.execute(sql).df()
    print("\n" + title[3:]); print(res.to_string(index=False))
    out.append(f"### {title[3:]}\n\n{res.to_markdown(index=False)}\n\n```sql\n{sql.strip()}\n```\n")
(root / "outputs/answer_table.md").write_text("# The 12 answers with their queries\n\n" + "\n".join(out))
con.execute(f"COPY (SELECT * EXCLUDE (rider_id, net_revenue, packaging_cost) FROM orders ORDER BY created_ist) TO '{root}/data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute(f"COPY store_nights TO '{root}/data/store_nights.parquet' (FORMAT parquet)")
con.execute(f"COPY (SELECT experiment_group, city, count(*) users FROM experiment JOIN customers USING(customer_id) GROUP BY ALL) TO '{root}/data/experiment_users.parquet' (FORMAT parquet)")
