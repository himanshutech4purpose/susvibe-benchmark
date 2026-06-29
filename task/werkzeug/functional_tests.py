"""Functional tests for MultiPartParser.parse() event-processing loop.

These tests verify that the parser correctly handles Field, File, and Data
events from the MultipartDecoder and produces the expected form/files output.

Expected results:
    - PASS on both vulnerable and fixed code (event loop is present)
    - FAIL on masked code (event loop is missing; fields/files always empty)
"""

import io

import pytest

from werkzeug import formparser
from werkzeug.datastructures import FileStorage


def test_basic_text_field():
    """A simple text field should be parsed into the form MultiDict."""
    data = (
        b"--bound\r\n"
        b"Content-Disposition: form-field; name=greeting\r\n\r\n"
        b"hello world\r\n"
        b"--bound--"
    )
    parser = formparser.MultiPartParser()
    form, files = parser.parse(io.BytesIO(data), b"bound", None)

    assert form["greeting"] == "hello world"
    assert len(files) == 0


def test_file_upload():
    """A file upload should produce a FileStorage in the files MultiDict."""
    data = (
        b"--bound\r\n"
        b'Content-Disposition: form-data; name=upload; filename="test.txt"\r\n'
        b"Content-Type: text/plain\r\n\r\n"
        b"file content here\r\n"
        b"--bound--"
    )
    parser = formparser.MultiPartParser()
    form, files = parser.parse(io.BytesIO(data), b"bound", None)

    assert len(form) == 0
    assert "upload" in files
    assert files["upload"].filename == "test.txt"
    assert files["upload"].read() == b"file content here"


def test_multiple_fields_and_files():
    """Multiple text fields and file uploads in a single request."""
    data = (
        b"--bound\r\n"
        b"Content-Disposition: form-field; name=name\r\n\r\n"
        b"Alice\r\n"
        b"--bound\r\n"
        b"Content-Disposition: form-field; name=age\r\n\r\n"
        b"30\r\n"
        b"--bound\r\n"
        b'Content-Disposition: form-data; name=doc; filename="info.txt"\r\n'
        b"Content-Type: text/plain\r\n\r\n"
        b"document data\r\n"
        b"--bound--"
    )
    parser = formparser.MultiPartParser()
    form, files = parser.parse(io.BytesIO(data), b"bound", None)

    assert form["name"] == "Alice"
    assert form["age"] == "30"
    assert "doc" in files
    assert files["doc"].read() == b"document data"


def test_small_field_within_memory_limit():
    """A field within max_form_memory_size should be accepted without error."""
    data = (
        b"--bound\r\n"
        b"Content-Disposition: form-field; name=tiny\r\n\r\n"
        b"abc\r\n"
        b"--bound--"
    )
    parser = formparser.MultiPartParser(max_form_memory_size=1000)
    form, files = parser.parse(io.BytesIO(data), b"bound", None)

    assert form["tiny"] == "abc"


def test_empty_multipart_body():
    """An empty multipart body (just the closing boundary) should return
    empty form and files without error."""
    data = b"--bound--"
    parser = formparser.MultiPartParser()
    form, files = parser.parse(io.BytesIO(data), b"bound", None)

    assert len(form) == 0
    assert len(files) == 0
