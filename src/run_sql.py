from pathlib import Path
import os
import sys
import psycopg2

HOST = os.getenv("PGHOST", "localhost")
PORT = int(os.getenv("PGPORT", "5432"))
USER = os.getenv("PGUSER", "postgres")
DB_NAME = os.getenv("PGDATABASE", "olist_analytics")


def print_table(headers, rows):
    if not rows:
        print("(0 rows returned)")
        return
    str_rows = [["" if v is None else str(v) for v in row] for row in rows]
    widths = [
        max(len(str(h)), *(len(r[i]) for r in str_rows))
        for i, h in enumerate(headers)
    ]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    sep = "-+-".join("-" * w for w in widths)
    print(fmt.format(*headers))
    print(sep)
    for r in str_rows:
        print(fmt.format(*r))
    print(f"\n({len(rows)} row(s))")


def main():
    if len(sys.argv) < 2:
        print("Usage: python src/run_sql.py <path-to-sql-file>")
        sys.exit(1)

    sql_path = Path(sys.argv[1])
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    sql_text = sql_path.read_text(encoding="utf-8-sig")
    password = os.getenv("PGPASSWORD") or input(f"Password for {USER} (visible): ")

    conn = psycopg2.connect(
        host=HOST, port=PORT, user=USER, password=password, dbname=DB_NAME
    )
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(sql_text)
            if cur.description is not None:
                headers = [d[0] for d in cur.description]
                rows = cur.fetchall()
                print(f"\n=== OUTPUT: {sql_path} ===\n")
                print_table(headers, rows)
            else:
                print(f"Executed successfully: {sql_path}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
