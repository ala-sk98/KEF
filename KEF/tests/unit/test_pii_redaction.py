"""Unit tests for log PII redaction."""

from __future__ import annotations

import logging

from src.utils.pii_redaction import PiiRedactionFilter


def _record(msg: str, args: tuple | None = None) -> logging.LogRecord:
    return logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="/tmp/x.py",
        lineno=1,
        msg=msg,
        args=args,
        exc_info=None,
    )


class TestStandalonePatterns:
    def test_redacts_email_address(self):
        rec = _record("User contacted at jane.doe@example.com today")
        PiiRedactionFilter().filter(rec)
        assert "<EMAIL_REDACTED>" in rec.getMessage()
        assert "jane.doe@example.com" not in rec.getMessage()

    def test_redacts_ssn_dashed(self):
        rec = _record("SSN 123-45-6789 on file")
        PiiRedactionFilter().filter(rec)
        assert "<SSN_REDACTED>" in rec.getMessage()

    def test_redacts_us_phone(self):
        rec = _record("Call back at (555) 123-4567 tomorrow")
        PiiRedactionFilter().filter(rec)
        assert "<PHONE_REDACTED>" in rec.getMessage()


class TestCustomerIdPatterns:
    def test_redacts_customer_phrase(self):
        rec = _record("Sending context for customer 1010043615")
        PiiRedactionFilter().filter(rec)
        assert "1010043615" not in rec.getMessage()
        assert "<CUSTOMER_ID_REDACTED>" in rec.getMessage()

    def test_redacts_customer_id_kv(self):
        rec = _record("customer_id=001c000001tqEM5AAM")
        PiiRedactionFilter().filter(rec)
        assert "001c000001tqEM5AAM" not in rec.getMessage()

    def test_redacts_customer_id_json_shape(self):
        rec = _record('payload: {"customer_id": "1010043615", "session": "abc-xyz"}')
        PiiRedactionFilter().filter(rec)
        out = rec.getMessage()
        assert "1010043615" not in out
        assert "abc-xyz" in out


class TestPreservesNonPii:
    def test_preserves_session_id(self):
        rec = _record("session_id=abc-def-123 started")
        PiiRedactionFilter().filter(rec)
        assert "abc-def-123" in rec.getMessage()

    def test_preserves_english_after_customer_word(self):
        rec = _record("Granting customer access to the dashboard")
        PiiRedactionFilter().filter(rec)
        assert "access" in rec.getMessage()

    def test_filter_returns_true(self):
        rec = _record("Sending context for customer 1010043615")
        assert PiiRedactionFilter().filter(rec) is True


class TestLazyArgs:
    def test_redacts_value_passed_via_args(self):
        rec = _record("Sending context for customer %s", ("1010043615",))
        PiiRedactionFilter().filter(rec)
        assert "1010043615" not in rec.getMessage()
        assert "<CUSTOMER_ID_REDACTED>" in rec.getMessage()


class TestSetupLoggingWiresPiiFilter:
    def test_setup_logging_attaches_pii_filter_to_handler(self):
        import src.utils.logging_config as lc

        root, _ = lc.setup_logging(level="INFO", use_rich=False)
        assert root.handlers
        for handler in root.handlers:
            filter_types = {type(f).__name__ for f in handler.filters}
            assert "PiiRedactionFilter" in filter_types
