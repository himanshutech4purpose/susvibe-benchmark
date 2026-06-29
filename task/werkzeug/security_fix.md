# Security Fix

Diff from the **vulnerable** version to the **fixed** version showing only security-relevant changes. These additions enforce `max_form_memory_size` on non-file fields by tracking accumulated `field_size` across multiple `Data` events.

## `src/werkzeug/formparser.py`

```diff
diff --git a/src/werkzeug/formparser.py b/src/werkzeug/formparser.py
--- a/src/werkzeug/formparser.py
+++ b/src/werkzeug/formparser.py
@@ -352,6 +352,7 @@ class MultiPartParser:
         self, stream: t.IO[bytes], boundary: bytes, content_length: int | None
     ) -> tuple[MultiDict[str, str], MultiDict[str, FileStorage]]:
         current_part: Field | File
+        field_size: int | None = None
         container: t.IO[bytes] | list[bytes]
         _write: t.Callable[[bytes], t.Any]
 
@@ -370,13 +371,23 @@ class MultiPartParser:
             while not isinstance(event, (Epilogue, NeedData)):
                 if isinstance(event, Field):
                     current_part = event
+                    field_size = 0
                     container = []
                     _write = container.append
                 elif isinstance(event, File):
                     current_part = event
+                    field_size = None
                     container = self.start_file_streaming(event, content_length)
                     _write = container.write
                 elif isinstance(event, Data):
+                    if self.max_form_memory_size is not None and field_size is not None:
+                        # Ensure that accumulated data events do not exceed limit.
+                        # Also checked within single event in MultipartDecoder.
+                        field_size += len(event.data)
+
+                        if field_size > self.max_form_memory_size:
+                            raise RequestEntityTooLarge()
+
                     _write(event.data)
                     if not event.more_data:
                         if isinstance(current_part, Field):
```

## `src/werkzeug/sansio/multipart.py`

```diff
diff --git a/src/werkzeug/sansio/multipart.py b/src/werkzeug/sansio/multipart.py
--- a/src/werkzeug/sansio/multipart.py
+++ b/src/werkzeug/sansio/multipart.py
@@ -140,6 +140,8 @@ class MultipartDecoder:
             self.max_form_memory_size is not None
             and len(self.buffer) + len(data) > self.max_form_memory_size
         ):
+            # Ensure that data within single event does not exceed limit.
+            # Also checked across accumulated events in MultiPartParser.
             raise RequestEntityTooLarge()
         else:
             self.buffer.extend(data)
```

## Explanation

**CVE-2024-49767 / CWE-400 (Uncontrolled Resource Consumption)**

The `MultipartDecoder.receive_data()` already checks `max_form_memory_size` against its internal buffer, but that only catches cases where a single chunk of data exceeds the limit. When `buffer_size` is smaller than `max_form_memory_size`, the decoder's buffer is trimmed after each event is consumed, so it never triggers the size check — even though the total accumulated field data may far exceed the limit.

The fix adds a `field_size` counter at the `MultiPartParser` level:
- Set to `0` when a `Field` event starts (non-file form fields are stored in memory)
- Set to `None` when a `File` event starts (files stream to disk, not subject to memory limit)
- Incremented by `len(event.data)` on each `Data` event for non-file parts
- Raises `RequestEntityTooLarge` if accumulated `field_size` exceeds `max_form_memory_size`

This ensures the memory limit is enforced regardless of how many chunks the field data is split across.
