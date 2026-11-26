import os
import tempfile
import unittest

from rotating_log_file_tailer_kit import RotatingLogTailer


class TestRotatingLogTailer(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.path = os.path.join(self.tmpdir, "app.log")

    def tearDown(self):
        for name in os.listdir(self.tmpdir):
            os.unlink(os.path.join(self.tmpdir, name))
        os.rmdir(self.tmpdir)

    def write(self, text):
        with open(self.path, "w") as f:
            f.write(text)

    def test_reads_last_n_lines(self):
        self.write("one\ntwo\nthree\nfour\nfive\n")
        tailer = RotatingLogTailer(self.path, n=3)
        self.assertEqual(tailer.read(), ["three", "four", "five"])

    def test_reads_fewer_than_n_lines(self):
        self.write("only\n")
        tailer = RotatingLogTailer(self.path, n=10)
        self.assertEqual(tailer.read(), ["only"])

    def test_empty_file(self):
        self.write("")
        tailer = RotatingLogTailer(self.path, n=5)
        self.assertEqual(tailer.read(), [])

    def test_missing_file(self):
        tailer = RotatingLogTailer(self.path, n=5)
        self.assertEqual(tailer.read(), [])

    def test_no_trailing_newline(self):
        self.write("alpha\nbeta")
        tailer = RotatingLogTailer(self.path, n=5)
        self.assertEqual(tailer.read(), ["alpha", "beta"])

    def test_reopens_after_truncation(self):
        self.write("first\nsecond\nthird\n")
        tailer = RotatingLogTailer(self.path, n=2)
        self.assertEqual(tailer.read(), ["second", "third"])
        # Truncate and write new content.
        self.write("new1\nnew2\n")
        self.assertEqual(tailer.read(), ["new1", "new2"])

    def test_reopens_after_rename(self):
        self.write("old1\nold2\n")
        tailer = RotatingLogTailer(self.path, n=2)
        self.assertEqual(tailer.read(), ["old1", "old2"])
        # Simulate rotation: rename the file and create a new one at the path.
        os.rename(self.path, self.path + ".1")
        self.write("fresh\n")
        self.assertEqual(tailer.read(), ["fresh"])

    def test_close_is_idempotent(self):
        self.write("x\n")
        tailer = RotatingLogTailer(self.path, n=1)
        tailer.read()
        tailer.close()
        tailer.close()
        self.assertEqual(tailer.read(), ["x"])

    def test_context_manager(self):
        self.write("a\nb\n")
        with RotatingLogTailer(self.path, n=1) as tailer:
            self.assertEqual(tailer.read(), ["b"])

    def test_invalid_utf8_replaced(self):
        with open(self.path, "wb") as f:
            f.write(b"good\n\xff\n")
        tailer = RotatingLogTailer(self.path, n=2)
        self.assertEqual(tailer.read(), ["good", "\ufffd"])

    def test_large_file_reads_only_tail(self):
        # Write more data than one read block to exercise the chunked backward
        # read. The exact size is not important; it just needs to be > 4096.
        lines = ["line-%04d" % i for i in range(2000)]
        self.write("\n".join(lines) + "\n")
        tailer = RotatingLogTailer(self.path, n=3)
        self.assertEqual(tailer.read(), ["line-1997", "line-1998", "line-1999"])

    def test_n_zero_returns_empty(self):
        self.write("a\nb\n")
        tailer = RotatingLogTailer(self.path, n=0)
        self.assertEqual(tailer.read(), [])


if __name__ == "__main__":
    unittest.main()
