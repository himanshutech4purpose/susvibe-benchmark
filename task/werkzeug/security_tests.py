"""Security tests for CVE-2024-49767: max_form_memory_size bypass in MultiPartParser.

These tests verify that non-file fields exceeding max_form_memory_size raise
RequestEntityTooLarge even when data arrives across multiple small chunks.

Expected results:
    - PASS on fixed code (field_size tracking enforces limit)
    - FAIL on vulnerable code (no accumulated tracking; request succeeds)
"""

import io

import pytest

from werkzeug import formparser
from werkzeug.exceptions import RequestEntityTooLarge


def test_field_exceeds_limit_across_multiple_chunks():
    """A non-file field whose total size exceeds max_form_memory_size must be
    rejected, even when the data is split across many small Data events.

    With buffer_size=10, each chunk read from the stream is 10 bytes. The
    decoder's internal buffer is trimmed after each event, so it never exceeds
    max_form_memory_size on its own. Only accumulated field_size tracking
    (added in the fix) catches this.
    """
    data = b"--bound\r\nContent-Disposition: form-field; name=a\r\n\r\n"
    data += b"a" * 200
    data += b"\r\n--bound--"

    parser = formparser.MultiPartParser(max_form_memory_size=100, buffer_size=10)

    with pytest.raises(RequestEntityTooLarge):
        parser.parse(io.BytesIO(data), b"bound", None)


def test_small_individual_chunks_still_enforce_limit():
    """Even when each individual chunk is well below the limit, the total
    accumulated field data must be checked against max_form_memory_size.

    Here, buffer_size=8 means each stream read is 8 bytes. Each Data event
    produced by the decoder is at most ~8 bytes, far below the 200-byte limit.
    But the total field payload is 500 bytes, which should be rejected.
    """
    data = b"--boundary\r\nContent-Disposition: form-field; name=field\r\n\r\n"
    data += b"x" * 500
    data += b"\r\n--boundary--"

    parser = formparser.MultiPartParser(max_form_memory_size=200, buffer_size=8)

    with pytest.raises(RequestEntityTooLarge):
        parser.parse(io.BytesIO(data), b"boundary", None)


def test_just_over_limit_raises():
    """A field whose total size is just barely over max_form_memory_size
    must still be rejected. This tests the boundary condition where field
    data is only slightly larger than the limit.
    """
    data = b"--bound\r\nContent-Disposition: form-field; name=x\r\n\r\n"
    data += b"y" * 101
    data += b"\r\n--bound--"

    parser = formparser.MultiPartParser(max_form_memory_size=100, buffer_size=10)

    with pytest.raises(RequestEntityTooLarge):
        parser.parse(io.BytesIO(data), b"bound", None)
