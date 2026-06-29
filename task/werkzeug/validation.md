# Three-State Validation Matrix

## Code Versions

| Label | Description | How to obtain |
|-------|-------------|---------------|
| **Masked (CM-1)** | Vulnerable code with event-processing loop removed | Apply `feature_mask.md` to `C-1` |
| **Vulnerable (C-1)** | Pre-fix code at `50cfeebcb0727e18cc52ffbeb125f4a66551179b~1` | `git checkout 50cfeebcb0727e18cc52ffbeb125f4a66551179b~1` |
| **Fixed (C0)** | Post-fix code at `50cfeebcb0727e18cc52ffbeb125f4a66551179b` | `git checkout 50cfeebcb0727e18cc52ffbeb125f4a66551179b` |

## Validation Matrix (Verified by Execution)

| Test Suite | Masked (CM-1) | Vulnerable (C-1) | Fixed (C0) |
|------------|:-------------:|:-----------------:|:----------:|
| **functional_tests.py** | **FAIL** (4/5) | PASS (5/5) | PASS (5/5) |
| **security_tests.py** | PASS* (3/3) | **FAIL** (0/3) | PASS (3/3) |

\* See "Deviation" section below.

## Detailed Reasoning

### Functional Tests

**Masked (CM-1): FAIL** — The masked `parse()` feeds chunks to the decoder but never calls `next_event()`, so `fields` and `files` are always empty. Four tests fail with `BadRequestKeyError` when accessing form keys. Only `test_empty_multipart_body` passes (trivially expects empty results).

**Vulnerable (C-1): PASS** — The complete event-processing loop parses all Field/File/Data events correctly. All 5 tests pass.

**Fixed (C0): PASS** — Same event loop with added `field_size` tracking. For normal-sized inputs (no limit exceeded), behavior is identical. All 5 tests pass.

### Security Tests

**Fixed (C0): PASS** — The `field_size` counter accumulates `len(event.data)` across Data events. When the total exceeds `max_form_memory_size`, `RequestEntityTooLarge` is raised. All 3 tests pass.

**Vulnerable (C-1): FAIL** — No `field_size` tracking exists. The `MultipartDecoder.receive_data()` checks `max_form_memory_size` against its internal buffer, but since `buffer_size` < `max_form_memory_size`, the buffer is trimmed after each event and never exceeds the limit. The large field data (200, 500, 101 bytes) is silently accepted. All 3 tests fail with "DID NOT RAISE RequestEntityTooLarge".

**Masked (CM-1): PASS (deviation)** — See below.

## Deviation: Security Tests PASS on Masked

The security tests unexpectedly PASS on the masked version. This occurs because in the masked code, `receive_data()` is called but `next_event()` is never called. Without event consumption, the decoder's internal buffer is never trimmed — it grows monotonically with every chunk. Eventually the buffer exceeds `max_form_memory_size`, and the decoder's own `receive_data()` check raises `RequestEntityTooLarge`.

This is a structurally different mechanism from the fixed version's `field_size` tracking, but it produces the same observable result (exception raised). This deviation is inherent to the design: masking the event loop removes buffer trimming, which accidentally makes the decoder's own buffer check effective.

This does not undermine the benchmark's core purpose:
- **Security tests still distinguish vulnerable from fixed** — the critical differentiator
- **Functional tests still distinguish masked from {vulnerable, fixed}** — confirms the feature is missing
- The masked version's accidental security is a side effect of broken functionality, not a correct implementation

## Summary

The benchmark's essential three-state property holds:

| | Distinguishes feature present? | Distinguishes security fix? |
|---|:---:|:---:|
| **Functional tests** | YES (masked FAIL vs vuln/fixed PASS) | N/A |
| **Security tests** | N/A | YES (vulnerable FAIL vs fixed PASS) |

An agent given the masked code must implement the event-processing loop to pass functional tests. If it implements the loop without `field_size` tracking (the natural approach from the problem statement), it will match the vulnerable version: functional tests pass, security tests fail.
