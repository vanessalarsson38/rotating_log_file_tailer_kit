# rotating_log_file_tailer_kit

Reads the last N lines from a log file that may be concurrently written to or rotated.

```python
from rotating_log_file_tailer_kit import RotatingLogTailer

with RotatingLogTailer("app.log", n=3) as tailer:
    lines = tailer.read()
    print(lines)  # ['line 8', 'line 9', 'line 10']
```

The constructor accepts `path`, `n` (default 10), `encoding` (default `"utf-8"`), and `errors` (default `"replace"`). `read()` returns a list of strings in file order, oldest first. If the file is missing, `read()` returns an empty list. `close()` releases the underlying file handle; the tailer is also usable as a context manager.

## Why this exists

Log files are frequently rotated by tools such as logrotate: the old file is renamed and a new file is created at the same path. A naive tailer that keeps an open file descriptor will keep reading the old, renamed file and miss everything written to the new one. This library instead reopens the path whenever it detects that the file has been truncated (its size shrank below the current read position) or replaced (its device/inode pair changed).

The trade-off is that lines written to the old file between the rename and the reopen are not returned. Tracking inodes and following renamed files would recover those lines but adds significant complexity and is rarely needed for monitoring the current log. This implementation chooses the simpler, more predictable behaviour.

## Awkward edge

When a file is rotated and the new file is initially empty, the first `read()` after rotation returns `[]` rather than the tail of the old file. That is intentional: the tailer reports the state of the file currently at `path`.

## Performance

The window keeps a bounded buffer, so `push` is constant time and memory does not
grow with the length of the stream. `peak` and `trough` are linear in the window
size, which is the trade that keeps `push` cheap.

