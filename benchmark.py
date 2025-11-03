import psycopg2
import os
import time
import random
import csv
import argparse
from statistics import mean


DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "binbench",
    "user": "admin",
    "password": "admin",
}

OUTPUT_CSV = "benchmark_results.csv"
ITERATIONS_PER_LENGTH = 10


# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------

def execute_sql(conn, sql):
    """Run a SQL statement (DDL or DML)."""
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def run_query(conn, query_template, bin_number):
    """Run one benchmark query, substituting placeholders."""
    query = query_template

    if "{prefixes}" in query:
        prefixes = [bin_number[:i] for i in range(len(bin_number), 0, -1)]
        prefix_list = ",".join(f"'{p}'" for p in prefixes)
        query = query.replace("{prefixes}", prefix_list)

    elif "{bin_number}" in query:
        query = query.replace("{bin_number}", f"{bin_number}")

    else:
        raise ValueError("Query template must contain either {prefixes} or {bin_number}")

    with conn.cursor() as cur:
        start = time.perf_counter()
        cur.execute(query)
        cur.fetchall()
        end = time.perf_counter()

    return end - start


def benchmark_query(conn, query_template):
    """Run benchmark for prefix lengths 1–12, 10 iterations each."""
    timings = []
    for length in range(1, 13):
        for _ in range(ITERATIONS_PER_LENGTH):
            bin_number = ''.join(random.choices('0123456789', k=length))
            elapsed = run_query(conn, query_template, bin_number)
            timings.append(elapsed)
    return timings


# -------------------------------------------------------------------
# Main
# -------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Benchmark multiple index strategies.")
    parser.add_argument("folder", help="Path to folder containing .sql files")
    parser.add_argument("--output", default=OUTPUT_CSV, help="CSV file for results")
    args = parser.parse_args()

    conn = psycopg2.connect(**DB_CONFIG)

    results = []

    for filename in sorted(os.listdir(args.folder)):
        if not filename.endswith(".sql"):
            continue

        path = os.path.join(args.folder, filename)
        print(f"\n📘 Processing {filename}")

        # Read the SQL file and split index + query parts
        with open(path, "r") as f:
            content = f.read()

        if "---" not in content:
            print(f"⚠️ Skipping {filename}: missing separator '---'")
            continue

        index_sql, query_template = content.split("---", 1)
        index_sql = index_sql.strip()
        query_template = query_template.strip()

        # Drop all indexes first (except primary key)
        with conn.cursor() as cur:
            cur.execute("""
                DO $$
                DECLARE idx RECORD;
                BEGIN
                    FOR idx IN SELECT indexname FROM pg_indexes WHERE tablename = 'bin_table' AND indexname NOT LIKE '%pkey' LOOP
                        EXECUTE 'DROP INDEX IF EXISTS ' || idx.indexname;
                    END LOOP;
                END$$;
            """)
        conn.commit()

        # Create index
        print("→ Creating index...")
        execute_sql(conn, index_sql)

        # Warm up cache
        print("→ Warming up...")
        _ = benchmark_query(conn, query_template)

        # Benchmark proper
        print("→ Benchmarking...")
        timings = benchmark_query(conn, query_template)

        avg_t = mean(timings)
        min_t = min(timings)
        max_t = max(timings)

        print(f"✅ {filename}: avg={avg_t:.6f}s min={min_t:.6f}s max={max_t:.6f}s")

        results.append((filename, avg_t, min_t, max_t))

    # Write results to CSV
    with open(args.output, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["filename", "avg", "min", "max"])
        writer.writerows(results)

    conn.close()
    print(f"\n📊 Results saved to {args.output}")


if __name__ == "__main__":
    main()
