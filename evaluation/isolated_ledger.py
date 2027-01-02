"""Non-billable integration on a NEW temporary local PostgreSQL cluster only."""

from concurrent.futures import ThreadPoolExecutor
import os, sys, subprocess, tempfile
from pathlib import Path
from unittest.mock import patch
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import usage_budget as budget


def exercise(folder):
    def run(*args):
        subprocess.run(args, check=True, stdout=subprocess.DEVNULL)

    db = folder + "/db"
    run(
        "initdb",
        "-D",
        db,
        "--locale=C",
        "--encoding=UTF8",
        "--auth-local=trust",
        "--auth-host=reject",
    )

    def start():
        run(
            "pg_ctl",
            "-D",
            db,
            "-l",
            folder + "/log",
            "-o",
            f"-k {folder} -h ''",
            "-w",
            "start",
        )

    def stop():
        run("pg_ctl", "-D", db, "-w", "stop")

    start()
    try:
        run("createdb", "-h", folder, "ayurbiome_alpha_usage")
        base = f"host={folder} dbname=ayurbiome_alpha_usage"
        role = "ayurbiome_alpha_user"
        with psycopg.connect(base, autocommit=True) as dbadmin:
            dbadmin.execute("CREATE ROLE ayurbiome_alpha_user LOGIN")
            with patch.object(budget, "alpha_ledger_dsn", return_value=base + " user=" + role):
                dbadmin.execute("GRANT CREATE ON DATABASE ayurbiome_alpha_usage TO ayurbiome_alpha_user")
                assert budget.check_alpha()["remaining_cents"] == 10
                dbadmin.execute("REVOKE CREATE ON DATABASE ayurbiome_alpha_usage FROM ayurbiome_alpha_user")
                assert budget.check_alpha()["maximum_attempts"] == 5
                dbadmin.execute("CREATE TABLE public.ayurbiome_ai_usage (id integer)")
                assert not budget.check_alpha()["verified"]
                dbadmin.execute("DROP TABLE public.ayurbiome_ai_usage")
                dbadmin.execute("DROP SCHEMA alpha_budget CASCADE")
            dbadmin.execute("""CREATE TABLE public.ayurbiome_ai_usage(
                request_id text PRIMARY KEY, day_utc text NOT NULL,provider text NOT NULL,
                prompt_bytes integer NOT NULL,input_tokens integer,output_tokens integer)""")
            with patch.object(budget, "alpha_ledger_dsn", return_value=base):
                assert budget.check_alpha() == dict(verified=False, stage="identity")
            dsn = base + " user=" + role
            with patch.object(budget, "alpha_ledger_dsn", return_value=dsn):
                assert budget.check_alpha() == dict(verified=False, stage="permissions")
                dbadmin.execute(Path(__file__).with_name("alpha_ledger.sql").read_text())
                print("restricted check", budget.check_alpha())
                assert budget.check_alpha() == dict(
                    verified=True, remaining_cents=10, maximum_attempts=5
                )

                from activation_check import exercise_session
                exercise_session(dsn)
                assert dbadmin.execute(
                    "SELECT count(*) FROM ayurbiome_ai_usage WHERE input_tokens=42 AND output_tokens=2"
                ).fetchone() == (1,)

                def attempt(size):
                    try:
                        return budget.reserve("openai", size)
                    except budget.BudgetBlocked:
                        return None

                assert not attempt(12001)
                with ThreadPoolExecutor(max_workers=8) as pool:
                    successful = list(filter(None, pool.map(attempt, [4000] * 16)))
                assert len(successful) == 4
                budget.record_tokens(successful[0], 100, 20)
                print("1 simulated request followed by 16 concurrent requests, 5 reserved in total")
        stop()
        start()
        with patch.object(budget, "alpha_ledger_dsn", return_value=dsn):
            status = budget.check_alpha()
            print("after restart", status)
            assert status == dict(verified=True, remaining_cents=0, maximum_attempts=0)
            assert not attempt(3000) and not budget.available()
            with budget.ledger() as sql:
                assert sql(
                    "SELECT count(*) FROM ayurbiome_ai_usage WHERE input_tokens=100 AND output_tokens=20"
                ).fetchone() == (1,)
    finally:
        stop()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as folder,
        patch.dict(
            os.environ,
            dict(
                PATH=os.environ["PATH"],
                RENDER="true",
                AI_TOTAL_CALL_LIMIT="100",
                AI_DAILY_CALL_LIMIT="100",
            ),
            clear=True,
        ),
    ):
        exercise(folder)
