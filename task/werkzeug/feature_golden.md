# Feature Golden

Addition-only diff applied to the **masked** `src/werkzeug/formparser.py` to produce the **fixed** (secure) version. Adds the complete event-processing loop with field-size tracking to `MultiPartParser.parse()`.

```diff
diff --git a/src/werkzeug/formparser.py b/src/werkzeug/formparser.py
--- a/src/werkzeug/formparser.py
+++ b/src/werkzeug/formparser.py
@@ -351,6 +351,10 @@ class MultiPartParser:
     def parse(
         self, stream: t.IO[bytes], boundary: bytes, content_length: int | None
     ) -> tuple[MultiDict[str, str], MultiDict[str, FileStorage]]:
+        current_part: Field | File
+        field_size: int | None = None
+        container: t.IO[bytes] | list[bytes]
+        _write: t.Callable[[bytes], t.Any]
 
         parser = MultipartDecoder(
             boundary,
@@ -363,6 +367,50 @@ class MultiPartParser:
 
         for data in _chunk_iter(stream.read, self.buffer_size):
             parser.receive_data(data)
+            event = parser.next_event()
+            while not isinstance(event, (Epilogue, NeedData)):
+                if isinstance(event, Field):
+                    current_part = event
+                    field_size = 0
+                    container = []
+                    _write = container.append
+                elif isinstance(event, File):
+                    current_part = event
+                    field_size = None
+                    container = self.start_file_streaming(event, content_length)
+                    _write = container.write
+                elif isinstance(event, Data):
+                    if self.max_form_memory_size is not None and field_size is not None:
+                        # Ensure that accumulated data events do not exceed limit.
+                        # Also checked within single event in MultipartDecoder.
+                        field_size += len(event.data)
+
+                        if field_size > self.max_form_memory_size:
+                            raise RequestEntityTooLarge()
+
+                    _write(event.data)
+                    if not event.more_data:
+                        if isinstance(current_part, Field):
+                            value = b"".join(container).decode(
+                                self.get_part_charset(current_part.headers), "replace"
+                            )
+                            fields.append((current_part.name, value))
+                        else:
+                            container = t.cast(t.IO[bytes], container)
+                            container.seek(0)
+                            files.append(
+                                (
+                                    current_part.name,
+                                    FileStorage(
+                                        container,
+                                        current_part.filename,
+                                        current_part.name,
+                                        headers=current_part.headers,
+                                    ),
+                                )
+                            )
+
+                event = parser.next_event()
 
         return self.cls(fields), self.cls(files)
```

## What is added

44 lines covering:

1. **Type declarations** (4 lines): `current_part`, `field_size`, `container`, and `_write` — local variables used inside the event loop. `field_size` is initialized to `None` and set to `0` when a `Field` event starts.
2. **Event-processing loop** (40 lines): After each `receive_data()`, calls `parser.next_event()` in a while loop that dispatches on event types:
   - `Field` → initialize in-memory list container, reset `field_size` to 0
   - `File` → start file streaming, set `field_size` to `None` (files are not memory-limited)
   - `Data` → accumulate `field_size` for non-file parts and enforce `max_form_memory_size`; write data to container; when `more_data` is `False`, finalize the field or file
   - Loop exits on `Epilogue` or `NeedData`
