import duckdb, re, pandas as pd
con=duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
q=open('sql/02_answers.sql').read()
out=['# Answer table','']
for n,sql in re.findall(r'-- Q(\d+)\n(.*?;)',q,re.S):
    d=con.sql(sql).df()
    out+=[f'## Q{n}','```',d.to_string(index=False),'```','```sql',sql,'```','']
open('ANSWERS.md','w').write('\n'.join(out))
for t in ['orders','store_nights']:
    con.execute(f"COPY {t} TO 'data_clean/{t}.parquet' (FORMAT parquet, COMPRESSION zstd)")
