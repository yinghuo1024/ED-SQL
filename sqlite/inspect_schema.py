"""临时脚本：查看 california_schools.sqlite 表结构"""
import sqlite3
conn = sqlite3.connect("california_schools.sqlite")
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cur.fetchall()
print("Tables:", [t[0] for t in tables])
for t in tables:
    name = t[0]
    cur.execute(f'PRAGMA table_info("{name}")')
    cols = cur.fetchall()
    print(f"\n{name}:")
    for c in cols:
        print(f"  {c[1]} {c[2]}")
conn.close()
