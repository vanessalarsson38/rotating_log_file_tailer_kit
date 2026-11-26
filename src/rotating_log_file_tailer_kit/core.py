import os
import time


class RotatingLogTailer:
    """Tail the last N lines of a file that may be concurrently written to or rotated.

    The tailer opens the file by path and reads backwards from the end. On each
    subsequent call to ``read()`` it checks whether the file was truncated or
    renamed. If so, it reopens the path and starts over from the end of the new
    file. This is a common pattern for log files managed by tools like logrotate.

    The implementation deliberately does not attempt to track inode numbers or
    follow renamed files. Instead it reopens by path whenever the file size
    shrinks below the current read position (truncation) or the path no longer
    refers to the same file (rename). This keeps the code simple and works with
    the most common rotation strategies, at the cost of missing lines written
    to the old file after a rename.
    """

    def __init__(self, path, n=10, encoding="utf-8", errors="replace"):
        """Create a tailer for *path* that returns up to *n* lines.

        ``encoding`` and ``errors`` are passed to ``open()``. The default
        ``errors="replace"`` avoids raising on invalid bytes in a log file.
        """
        self.path = path
        self.n = n
        self.encoding = encoding
        self.errors = errors
        self._file = None
        self._size = 0
        self._inode = None

    def close(self):
        """Close the underlying file object, if open."""
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def _open(self):
        """Open the file and record its size and inode for change detection."""
        self._file = open(self.path, "rb")
        self._file.seek(0, os.SEEK_END)
        self._size = self._file.tell()
        try:
            st = os.stat(self.path)
            self._inode = (st.st_dev, st.st_ino)
        except OSError:
            self._inode = None

    def _needs_reopen(self):
        """Return True if the file was truncated or replaced."""
        if self._file is None:
            return True
        try:
            st = os.stat(self.path)
        except OSError:
            return True
        if self._inode is not None and (st.st_dev, st.st_ino) != self._inode:
            return True
        if st.st_size < self._size:
            return True
        return False

    def read(self):
        """Return the last ``n`` lines of the file as a list of strings.

        Lines are returned in file order (oldest first). If the file does not
        exist, an empty list is returned. The tailer reopens the path when it
        detects truncation or a different inode, so the returned data always
        comes from the current file at that path.
        """
        if self._needs_reopen():
            self.close()
            try:
                self._open()
            except FileNotFoundError:
                return []

        if self.n <= 0:
            return []

        # Read backwards to find the last n lines without reading the whole
        # file. This is important for large logs. We read in chunks and count
        # newlines until we have enough or reach the beginning.
        self._file.seek(0, os.SEEK_END)
        end = self._file.tell()
        if end == 0:
            return []

        block_size = 4096
        data = b""
        pos = end
        newline_count = 0
        while pos > 0 and newline_count <= self.n:
            read_size = min(block_size, pos)
            pos -= read_size
            self._file.seek(pos)
            chunk = self._file.read(read_size)
            data = chunk + data
            newline_count = data.count(b"\n")

        # If the file does not end with a newline, the final line is still a
        # line. We split on newlines and drop a trailing empty piece caused by
        # a terminating newline.
        lines = data.split(b"\n")
        if lines and lines[-1] == b"":
            lines = lines[:-1]
        # We may have read more than n lines; take the last n.
        if len(lines) > self.n:
            lines = lines[-self.n:]
        return [line.decode(self.encoding, self.errors) for line in lines]
