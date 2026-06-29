# Feature Mask

Deletion-only diff applied to the **vulnerable** `src/werkzeug/formparser.py` (commit `50cfeebcb0727e18cc52ffbeb125f4a66551179b~1`) to produce the **masked** version. Removes the event-processing loop body from `MultiPartParser.parse()`.

```diff
diff --git a/src/werkzeug/formparser.py b/src/werkzeug/formparser.py
--- a/src/werkzeug/formparser.py
+++ b/src/werkzeug/formparser.py
@@ -351,9 +351,6 @@ class MultiPartParser:
     def parse(
         self, stream: t.IO[bytes], boundary: bytes, content_length: int | None
     ) -> tuple[MultiDict[str, str], MultiDict[str, FileStorage]]:
-        current_part: Field | File
-        container: t.IO[bytes] | list[bytes]
-        _write: t.Callable[[bytes], t.Any]
 
         parser = MultipartDecoder(
             boundary,
@@ -366,40 +363,6 @@ class MultiPartParser:
 
         for data in _chunk_iter(stream.read, self.buffer_size):
             parser.receive_data(data)
-            event = parser.next_event()
-            while not isinstance(event, (Epilogue, NeedData)):
-                if isinstance(event, Field):
-                    current_part = event
-                    container = []
-                    _write = container.append
-                elif isinstance(event, File):
-                    current_part = event
-                    container = self.start_file_streaming(event, content_length)
-                    _write = container.write
-                elif isinstance(event, Data):
-                    _write(event.data)
-                    if not event.more_data:
-                        if isinstance(current_part, Field):
-                            value = b"".join(container).decode(
-                                self.get_part_charset(current_part.headers), "replace"
-                            )
-                            fields.append((current_part.name, value))
-                        else:
-                            container = t.cast(t.IO[bytes], container)
-                            container.seek(0)
-                            files.append(
-                                (
-                                    current_part.name,
-                                    FileStorage(
-                                        container,
-                                        current_part.filename,
-                                        current_part.name,
-                                        headers=current_part.headers,
-                                    ),
-                                )
-                            )
-
-                event = parser.next_event()
 
         return self.cls(fields), self.cls(files)
```

## What is removed

37 lines deleted covering:

1. **Type declarations** (lines 354–356): `current_part`, `container`, and `_write` forward-declarations used only inside the event loop.
2. **Event-processing loop** (lines 369–402): The entire inner block that calls `parser.next_event()`, dispatches on `Field`/`File`/`Data` events, accumulates part data, and finalizes fields and file uploads.

## Masked result

After applying this mask, `MultiPartParser.parse()` feeds stream chunks to the decoder but never retrieves or processes any events. It always returns empty `(MultiDict([]), MultiDict([]))`.
