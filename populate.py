import psycopg2
import random
import uuid
import hashlib
import io
import argparse
import sys

# -------------------------
# Database configuration
# -------------------------
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "binbench",
    "user": "admin",
    "password": "admin"
}

# -------------------------
# Helpers
# -------------------------

# Changed default total_len from 19 to 12
def pad_right(value: str, pad_char: str, total_len: int = 12) -> str:
    """Pad a string on the right with a specific character up to total_len (now 12)."""
    return value.ljust(total_len, pad_char)

def generate_row(existing, allow_duplicates):
    """Generate a single row of bin data."""
    while True:
        # Max prefix length changed from 19 to 12 digits to fit in INT8RANGE (bigint)
        prefix_len = random.randint(1, 12)
        # Ensure first digit is 1-9 (no leading zero)
        first_digit = random.choice('123456789')
        if prefix_len == 1:
            bin_prefix = first_digit
        else:
            bin_prefix = first_digit + ''.join(random.choices('0123456789', k=prefix_len - 1))

        # Check for duplicates if duplicates are not allowed
        if not allow_duplicates and bin_prefix in existing:
            continue

        if not allow_duplicates:
            existing.add(bin_prefix)

        # Derived fields
        # bin_8: First 8 digits, padded to 8 zeros for consistent numeric value
        bin_8 = int(bin_prefix[:8].ljust(8, '0'))
        
        # bin_lower: The bin_prefix padded on the right with '0' to 12 digits
        bin_lower = int(pad_right(bin_prefix, '0'))
        
        # bin_upper: The bin_prefix padded on the right with '9' to 12 digits
        bin_upper = int(pad_right(bin_prefix, '9'))
        
        # bin_range: The PostgreSQL int8range literal
        bin_range = f"[{bin_lower},{bin_upper}]"
        
        # bin_data: Random MD5 hash for arbitrary data
        bin_data = hashlib.md5(str(uuid.uuid4()).encode()).hexdigest()

        # NOTE: All values are converted to strings, separated by \t in the caller
        return (
            str(uuid.uuid4()),  # 1. id (UUID)
            bin_prefix,         # 2. bin_prefix (TEXT)
            str(bin_8),         # 3. bin_8 (NUMERIC)
            str(bin_lower),     # 4. bin_lower_bound (NUMERIC)
            str(bin_upper),     # 5. bin_upper_bound (NUMERIC)
            bin_range,          # 6. bin_range (INT8RANGE)
            bin_data            # 7. bin_data (TEXT)
        )

def create_table(conn):
    """Creates the bin_table if it doesn't already exist."""
    print("Ensuring 'bin_table' exists...")
    create_table_sql = """
    CREATE EXTENSION IF NOT EXISTS btree_gist; -- Required for GIST index on range

    CREATE TABLE IF NOT EXISTS bin_table (
        id UUID PRIMARY KEY,
        bin_prefix TEXT NOT NULL,          -- The original variable length BIN prefix
        bin_8 NUMERIC(8) NOT NULL,         -- Numeric representation of first 8 digits
        bin_lower_bound NUMERIC(12) NOT NULL, -- The lower bound as a 12-digit number (UPDATED)
        bin_upper_bound NUMERIC(12) NOT NULL, -- The upper bound as a 12-digit number (UPDATED)
        bin_range INT8RANGE NOT NULL,      -- The range for efficient range lookups
        bin_data TEXT NOT NULL             -- Arbitrary MD5 hash data
    );
    -- Adding indexes that might be used for queries
    CREATE INDEX IF NOT EXISTS idx_bin_8 ON bin_table (bin_8);
    CREATE INDEX IF NOT EXISTS idx_bin_prefix ON bin_table (bin_prefix);
    CREATE INDEX IF NOT EXISTS idx_bin_range_gist ON bin_table USING GIST (bin_range);
    """
    try:
        with conn.cursor() as cur:
            cur.execute(create_table_sql)
        conn.commit()
        print("Table 'bin_table' setup complete.")
    except psycopg2.Error as e:
        print(f"Error creating table: {e}", file=sys.stderr)
        conn.rollback()
        raise

def populate_data(conn, total_rows=10_000_000, batch_size=100_000, allow_duplicates=True):
    """Populate bin_table table with generated rows in batches."""
    print(f"Populating {total_rows:,} rows into bin_table (duplicates={'allowed' if allow_duplicates else 'rejected'})")

    existing = set() if not allow_duplicates else None
    
    # We use the tab character as the delimiter because it is the default for
    # PostgreSQL's COPY command with FORMAT TEXT. This fixes the import issue.
    DELIMITER = '\t'

    # The column list MUST match the order of fields returned by generate_row
    COPY_CMD = (
        f"COPY bin_table (id, bin_prefix, bin_8, bin_lower_bound, bin_upper_bound, bin_range, bin_data) "
        f"FROM STDIN WITH (FORMAT TEXT, DELIMITER '{DELIMITER}')"
    )

    with conn.cursor() as cur:
        inserted = 0
        while inserted < total_rows:
            buf = io.StringIO()
            
            # Determine the batch size, ensuring we don't exceed total_rows
            current_batch_count = min(batch_size, total_rows - inserted)

            for _ in range(current_batch_count):
                row = generate_row(existing, allow_duplicates)
                # Join row elements using the tab delimiter
                buf.write(DELIMITER.join(row) + "\n")

            buf.seek(0)
            
            # Execute the batch COPY operation
            cur.copy_expert(COPY_CMD, buf)
            conn.commit()

            inserted += current_batch_count
            print(f"Inserted {inserted:,}/{total_rows:,}")

    print("✅ Population complete.")


# -------------------------
# Main entry point
# -------------------------

def main():
    parser = argparse.ArgumentParser(description="Populate bin_table table with random data")
    parser.add_argument("--rows", type=int, default=10_000_000, help="Number of rows to insert (default: 10,000,000)")
    parser.add_argument("--batch-size", type=int, default=100_000, help="Batch size for COPY inserts (default: 100,000)")
    parser.add_argument("--allow-duplicates", action="store_true", help="Allow duplicate bin_prefix values (recommended for large scale benching)")
    args = parser.parse_args()

    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        
        # 1. Ensure the required table exists
        create_table(conn)
        
        # 2. Populate the data
        populate_data(
            conn,
            total_rows=args.rows,
            batch_size=args.batch_size,
            allow_duplicates=args.allow_duplicates,
        )
    except psycopg2.OperationalError as e:
        print(f"\n❌ Database Connection Error: {e}", file=sys.stderr)
        print("Please check your DB_CONFIG settings (host, port, dbname, user, password) and ensure the PostgreSQL service is running.", file=sys.stderr)
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {e}", file=sys.stderr)
    finally:
        if conn:
            conn.close()
            print("\nConnection closed.")


if __name__ == "__main__":
    main()
