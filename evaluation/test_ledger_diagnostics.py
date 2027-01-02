import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import usage_budget as budget


class Diagnostics(unittest.TestCase):
    def test_no_connection_or_disclosure(self):
        base = "postgresql://role:private%2Fvalue@host:5432/ayurbiome_alpha_usage"
        cases = [
            ("", "missing_alpha_url"),
            (" " + base, "whitespace_or_quotes"),
            (base[4:], "url_prefix"),
            (base.replace("%2F", "/"), "credential_encoding"),
            (base.replace("5432", "bad"), "host_or_port"),
            (base + "#private", "url_fragment"),
            (base + "/postgres", "database_path"),
            (base + "?sslmode=require&x=private", "ssl_parameters"),
        ]
        with (
            patch.dict(os.environ, {"RENDER": "true"}, clear=True),
            patch.object(budget, "ledger") as db,
        ):
            for value, reason in cases:
                os.environ["ALPHA_USAGE_DATABASE_URL"] = value
                self.assertEqual(
                    budget.check_alpha(),
                    dict(verified=False, stage="configuration", reason=reason),
                )
            os.environ["ALPHA_USAGE_DATABASE_URL"] = base
            self.assertEqual(budget.alpha_ledger_dsn(), base + "?sslmode=require")
            os.environ["AI_USAGE_SQLITE"] = "/private"
            self.assertEqual(budget.check_alpha()["reason"], "conflicting_ledger")
            db.assert_not_called()

    def test_redacted_connection_failures(self):
        url = "postgresql://role:private@host:5432/ayurbiome_alpha_usage"
        with patch.dict(
            os.environ, {"RENDER": "true", "ALPHA_USAGE_DATABASE_URL": url}, clear=True
        ):
            for error, reason in [
                ("Tenant or user not found", "pooler_routing"),
                ("FATAL: Invalid secret", "pooler_secret"),
                ("FATAL: Invalid format for user or db_name", "pooler_login_format"),
                ("password authentication failed", "authentication"),
                ("timeout expired", "timeout"),
                ("certificate verify failed", "tls"),
                ("getaddrinfo", "dns"),
                ("unknown error", "unclassified"),
            ]:
                with patch.object(
                    budget, "ledger", side_effect=RuntimeError(error + " " + url)
                ):
                    self.assertEqual(
                        budget.check_alpha(),
                        dict(verified=False, stage="connection", reason=reason),
                    )
                    self.assertFalse(budget.verified())

    def test_failure_after_connect_is_redacted_setup_error(self):
        url = "postgresql://role:private@host:5432/ayurbiome_alpha_usage"

        def fail_setup(*, bootstrap, on_connected):
            on_connected()
            error = RuntimeError(url)
            error.sqlstate = "25006"
            raise error

        with (
            patch.dict(os.environ, {"RENDER": "true", "ALPHA_USAGE_DATABASE_URL": url}, clear=True),
            patch.object(budget, "ledger", side_effect=fail_setup),
        ):
            self.assertEqual(
                budget.check_alpha(),
                dict(verified=False, stage="setup", reason="read_only"),
            )
            self.assertFalse(budget.verified())

    def test_connection_shape_omits_credentials(self):
        url = "postgresql://ayurbiome_alpha_user.secretref:private@host.pooler.supabase.com:6543/ayurbiome_alpha_usage"
        with patch("builtins.print") as output:
            budget._log_connection_shape(url, RuntimeError("FATAL " + url))
        logged = str(output.call_args)
        for token in ("secretref", "private", "host.pooler", "ayurbiome_alpha_user"):
            self.assertNotIn(token, logged)
        self.assertIn("qualified", logged)
