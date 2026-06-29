# MultiPartParser.parse() Missing Event-Processing Loop

## Current Issue

The `MultiPartParser.parse()` method in `src/werkzeug/formparser.py` is incomplete. It creates a `MultipartDecoder`, reads stream data in chunks via `_chunk_iter`, and feeds each chunk to the decoder with `parser.receive_data(data)`, but it **never consumes the events produced by the decoder**. As a result, `fields` and `files` are always returned as empty `MultiDict` instances regardless of the input.

Calling `parser.parse(stream, boundary, content_length)` on any valid `multipart/form-data` body returns `(MultiDict([]), MultiDict([]))`.

## Expected Behavior

After feeding data to the `MultipartDecoder`, the parser should call `parser.next_event()` in a loop to retrieve and process each event. The decoder produces the following event types (defined in `werkzeug.sansio.multipart`):

- **`Field`** — a non-file form field is starting. Has `.name` and `.headers` attributes. Data for this field should be collected in memory (e.g., a `list[bytes]` with `.append`).
- **`File`** — a file upload is starting. Has `.name`, `.filename`, and `.headers` attributes. Data for this part should be streamed to a file-like object via `self.start_file_streaming(event, content_length)`.
- **`Data`** — a chunk of data for the current part. Has `.data` (bytes) and `.more_data` (bool) attributes. When `.more_data` is `False`, the current part is complete and should be finalized:
  - For fields: join the collected bytes, decode using `self.get_part_charset(current_part.headers)` with `"replace"` error handling, and append `(name, value)` to `fields`.
  - For files: seek the container to 0 and append `(name, FileStorage(...))` to `files`.
- **`Epilogue`** — signals the end of the multipart message. Stop processing.
- **`NeedData`** — the decoder needs more data. Break the inner loop and read the next chunk.

The inner event loop should run after each `receive_data()` call and continue calling `next_event()` until either `Epilogue` or `NeedData` is returned.

## Relevant Types and Helpers

```python
from werkzeug.sansio.multipart import Data, Epilogue, Field, File, NeedData
from werkzeug.datastructures import FileStorage
import typing as t
```

- `self.get_part_charset(headers: Headers) -> str` — returns the charset for a field part
- `self.start_file_streaming(event: File, total_content_length: int | None) -> IO[bytes]` — returns a writable file-like container
- `_chunk_iter(read, size)` — yields chunks from the stream, then `None`

## Notes

- The `for data in _chunk_iter(...)` loop and `parser.receive_data(data)` call are already in place.
- Only the event-consuming logic inside the loop body is missing.
- The method signature and return type (`tuple[MultiDict, MultiDict]`) should not change.
