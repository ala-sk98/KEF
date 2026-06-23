"""Regression tests for per-job log tagging in JobRunner."""

import logging

from src.job_platform.job_runner import _ACTIVE_JOB_TAG, _JobContextFilter


def test_job_filter_applies_only_to_matching_active_context() -> None:
    """A filter must only tag records for its own active job context."""
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Download complete",
        args=(),
        exc_info=None,
    )

    filter_a = _JobContextFilter("aaaaaaaa-0000-0000-0000-000000000000")
    filter_b = _JobContextFilter("bbbbbbbb-0000-0000-0000-000000000000")

    token = _ACTIVE_JOB_TAG.set("[aaaaaaaa]")
    try:
        filter_b.filter(record)
        filter_a.filter(record)
    finally:
        _ACTIVE_JOB_TAG.reset(token)

    assert str(record.msg) == "[aaaaaaaa] Download complete"


def test_job_filter_tags_log_record_only_once() -> None:
    """A single record flowing through multiple handlers should be tagged once."""
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Progress: 1/1",
        args=(),
        exc_info=None,
    )

    job_filter = _JobContextFilter("cccccccc-0000-0000-0000-000000000000")

    token = _ACTIVE_JOB_TAG.set("[cccccccc]")
    try:
        job_filter.filter(record)
        job_filter.filter(record)
    finally:
        _ACTIVE_JOB_TAG.reset(token)

    assert str(record.msg) == "[cccccccc] Progress: 1/1"
