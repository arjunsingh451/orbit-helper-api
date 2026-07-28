# External dependencies
import argparse
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import time
import threading
import pandas as pd
from sqlalchemy import create_engine, text
from tqdm import tqdm
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

# ---------------------------------------------------------------------------- #
#                             Environment Variables                            #
# ---------------------------------------------------------------------------- #


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    DB_SERVER: str = Field(..., description="Server at which the database is deployed")
    DB_NAME: str = Field(
        ..., description="Database which contains the ticket threads data"
    )


# --- Configuration ---
QUERY_TIMEOUT = 600  # 10 minutes; abort a single batch if it exceeds this
MAX_RETRIES = 3  # retry a failed/timed-out DB query this many times before giving up
RETRY_BACKOFF = 15  # base seconds between retries (multiplied by the attempt number)

# --- Parallelism ---
# Ticket IDs are split into batches of BATCH_SIZE, and up to MAX_WORKERS batches
# run concurrently, each on its own pooled DB connection. Batching is also what
# fixes the timeout: a single query for 600+ tickets across these joins was
# regularly exceeding QUERY_TIMEOUT; a batch of BATCH_SIZE tickets finishes in a
# fraction of that. Tune both to match what the SQL Server instance can handle
# — MAX_WORKERS is effectively "how many simultaneous connections am I opening".
BATCH_SIZE = 40
MAX_WORKERS = 6

settings = Settings()

CONN_STR = (
    f"mssql+pyodbc:///?odbc_connect="
    f"DRIVER={{SQL Server}};"
    f"SERVER={settings.DB_SERVER};"
    f"DATABASE={settings.DB_NAME};"
    f"Trusted_Connection=yes;"
)

# One pooled engine, shared by all worker threads (SQLAlchemy engines are
# thread-safe; each thread checks out its own connection from the pool).
# pool_size should cover MAX_WORKERS so threads aren't waiting on each other
# for a free connection.
ENGINE = create_engine(
    CONN_STR,
    pool_size=MAX_WORKERS,
    max_overflow=MAX_WORKERS,
    pool_timeout=60,
    pool_pre_ping=True,
)

# Default folders (relative to this script). Both can be overridden via CLI
# flags: --input-dir / --output-dir.
INPUT_DIR = Path(__file__).parent / "input"
OUTPUT_DIR = Path(__file__).parent / "out"

# Only fetch tickets belonging to these product groups.
PRODUCT_FILTER = [
    "AEP",
]
_PRODUCTS_SQL = ", ".join(f"'{p}'" for p in PRODUCT_FILTER)

# EmailSource → human-readable note type
TYPE_MAP = {
    "ent_customernote": "customer-facing",
    "ent_internalnotes": "internal-note",
}

# ---------------------------------------------------------------------------- #
#                                   Main Body                                  #
# ---------------------------------------------------------------------------- #


def load_ticket_ids(input_dir: Path) -> list[str]:
    """Read every *.txt file in input_dir and return the ticket IDs found
    inside — one ticket ID per line, e.g.:

        E-002351499
        E-002356554
        E-002357599

    Blank lines are skipped. If the same ticket ID shows up more than once
    (within a file or across files) it's only kept once, in first-seen order.
    """
    if not input_dir.exists():
        raise FileNotFoundError(f"Input folder not found: {input_dir.resolve()}")

    txt_files = sorted(input_dir.glob("*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No .txt files found in: {input_dir.resolve()}")

    seen: set[str] = set()
    ticket_ids: list[str] = []
    for path in txt_files:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            ticket_id = raw_line.strip()
            if not ticket_id or ticket_id in seen:
                continue
            seen.add(ticket_id)
            ticket_ids.append(ticket_id)

    if not ticket_ids:
        raise ValueError(
            f"No ticket IDs found in any .txt file under: {input_dir.resolve()}"
        )

    return ticket_ids


def chunk(items: list, size: int) -> list:
    """Split a list into consecutive sublists of at most `size` items."""
    return [items[i : i + size] for i in range(0, len(items), size)]


def build_sql_for_tickets(ticket_ids: list[str]) -> str:
    # Quoted ticket IDs for the IN clause
    ids_sql = ", ".join(f"'{t}'" for t in ticket_ids)
    return f"""
SELECT en.Notes_SK, en.TicketNumber, p.Priority,
       en.createdon, en.createdbyname, en.EmailSource, en.description,
       r.RequestorName, r.EMAIL AS RequesterEmail,
       spg.ParentSuperProductGroup AS ParentSuperProductGroup,
       acc.IMSOrgID                AS IMS_ORG_ID,
       CASE WHEN c.IsEscalated_SK = 1 THEN 1 ELSE 0 END AS is_escalated
FROM dx.vw_tbl_EmailNotes AS en
JOIN dx.vw_td_Incident    AS i ON i.TicketNumber = en.TicketNumber
JOIN dx.vw_tf_Case        AS c ON c.Incident_SK  = i.Incident_SK
JOIN dx.vw_td_Priority    AS p ON p.Priority_SK  = c.Priority_SK
LEFT JOIN dx.td_Requestor            AS r   ON r.Requestor_SK         = c.Requestor_SK
LEFT JOIN dx.vw_td_SuperProductGroup AS spg ON spg.SuperProductGroup_SK = c.SuperProductGroup_SK
LEFT JOIN dx.vw_td_CRMAccount        AS acc ON acc.Account_SK           = c.Account_SK
WHERE en.TicketNumber IS NOT NULL
  AND en.description  IS NOT NULL
  AND en.TicketNumber IN ({ids_sql})
  AND spg.ParentSuperProductGroup IN ({_PRODUCTS_SQL})
ORDER BY en.TicketNumber, en.createdon ASC
"""


def build_comment(row) -> dict:
    ts = row["createdon"]
    author = row["createdbyname"]
    return {
        "date": None if pd.isna(ts) else ts.strftime("%Y-%m-%d %H:%M:%S"),
        "author": None if pd.isna(author) else author,
        "type": TYPE_MAP.get(row["EmailSource"], row["EmailSource"]),
        "text": row["description"],
    }


def dataframe_to_payload(df: pd.DataFrame) -> dict:
    """Group a batch's rows by ticket and build the same per-ticket dict shape
    the original script produced."""
    df = df.drop_duplicates(subset="Notes_SK")
    payload = {}
    for ticket, group in df.groupby("TicketNumber", sort=False):
        first = group.iloc[0]
        req_name = None if pd.isna(first["RequestorName"]) else first["RequestorName"]
        req_email = (
            None if pd.isna(first["RequesterEmail"]) else first["RequesterEmail"]
        )
        payload[ticket] = {
            "priority": first["Priority"],
            "requester_name": req_name,
            "requester_email": req_email,
            "ParentSuperProductGroup": (
                "Unknown"
                if pd.isna(first["ParentSuperProductGroup"])
                else first["ParentSuperProductGroup"]
            ),
            "IMS_ORG_ID": "" if pd.isna(first["IMS_ORG_ID"]) else first["IMS_ORG_ID"],
            "is_escalated": int(first["is_escalated"]),
            "comments": [build_comment(row) for _, row in group.iterrows()],
        }
    return payload


def _read_sql_once(sql: str) -> pd.DataFrame:
    """Run a single query in a worker thread with a hard QUERY_TIMEOUT.

    Raises TimeoutError if it overruns, or the underlying DB error on failure.
    Uses the shared, pooled ENGINE rather than creating a new engine per call.
    """
    result: list = []
    error: list = []

    def _query():
        try:
            with ENGINE.connect() as conn:
                # Set timeout at the pyodbc driver level so the connection is
                # actually closed when the limit fires, not just abandoned.
                conn.connection.timeout = QUERY_TIMEOUT
                result.append(pd.read_sql_query(text(sql), conn))
        except Exception as e:
            error.append(e)

    t = threading.Thread(target=_query, daemon=True)
    t.start()
    t.join(timeout=QUERY_TIMEOUT)

    if t.is_alive():
        raise TimeoutError(f"Query still running after {QUERY_TIMEOUT}s")
    if error:
        raise error[0]
    return result[0]


def read_sql_with_retry(sql: str, label: str = "") -> pd.DataFrame:
    """Run a query, retrying transient DB/connection failures with backoff."""
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return _read_sql_once(sql)
        except Exception as e:
            last_err = e
            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF * attempt
                tag = f"[{label}] " if label else ""
                tqdm.write(
                    f"  {tag}DB query failed (attempt {attempt}/{MAX_RETRIES}): "
                    f"{type(e).__name__}: {e}\n  Reconnecting in {wait}s ..."
                )
                time.sleep(wait)
    raise last_err


def fetch_batch(batch_ids: list[str], label: str) -> dict:
    """Fetch + shape one batch of ticket IDs. Runs inside a worker thread."""
    sql = build_sql_for_tickets(batch_ids)
    df = read_sql_with_retry(sql, label=label)
    return dataframe_to_payload(df)


def run(input_dir: Path = INPUT_DIR, output_dir: Path = OUTPUT_DIR) -> None:
    ticket_ids = load_ticket_ids(input_dir)
    print(
        f"Loaded {len(ticket_ids)} ticket ID(s) from .txt file(s) in: {input_dir.resolve()}"
    )
    print(f"Fetching {len(ticket_ids)} specific AEP tickets from the database...")

    batches = chunk(ticket_ids, BATCH_SIZE)
    print(
        f"Split into {len(batches)} batch(es) of up to {BATCH_SIZE} tickets, "
        f"{MAX_WORKERS} running in parallel."
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    final_output = output_dir / f"ticket_threads_{timestamp}.json"

    payload: dict = {}
    failed_batches: list = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(fetch_batch, batch, f"batch {i+1}/{len(batches)}"): (i, batch)
            for i, batch in enumerate(batches)
        }
        for future in tqdm(
            as_completed(futures), total=len(futures), desc="batches", unit="batch"
        ):
            i, batch = futures[future]
            try:
                batch_payload = future.result()
                payload.update(batch_payload)
            except Exception as e:
                failed_batches.append(batch)
                tqdm.write(
                    f"  batch {i+1}/{len(batches)} FAILED after {MAX_RETRIES} retries "
                    f"({len(batch)} tickets) — {type(e).__name__}: {e}"
                )

    # Write whatever succeeded, even if some batches failed, so a retry run
    # doesn't have to start from zero.
    final_output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    found_tickets = set(payload.keys())
    missing = [t for t in ticket_ids if t not in found_tickets]

    print(f"\nWrote {len(payload)} ticket(s) -> {final_output.resolve()}")
    if failed_batches:
        failed_ids = [t for batch in failed_batches for t in batch]
        print(
            f"FAILED: {len(failed_batches)} batch(es) / {len(failed_ids)} ticket(s) "
            f"errored out after {MAX_RETRIES} retries each: {failed_ids}"
        )
    if missing:
        print(
            f"WARNING: {len(missing)} requested ticket(s) not found "
            f"(no matching notes/product-group row, or don't exist): {missing}"
        )
    print(f"OUTPUT_FILE:{final_output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch note threads for ticket IDs listed in .txt files."
    )
    parser.add_argument(
        "--input-dir",
        metavar="PATH",
        default=str(INPUT_DIR),
        help=f"Folder containing .txt file(s) of ticket IDs, one per line (default: {INPUT_DIR}).",
    )
    parser.add_argument(
        "--output-dir",
        metavar="PATH",
        default=str(OUTPUT_DIR),
        help=f"Folder to write the resulting JSON file to (default: {OUTPUT_DIR}).",
    )
    args = parser.parse_args()

    run(input_dir=Path(args.input_dir), output_dir=Path(args.output_dir))


if __name__ == "__main__":
    main()
