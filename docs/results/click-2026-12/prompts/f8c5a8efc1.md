`CliRunner(echo_stdin=True)` echoes the end-of-input control bytes `\x04` (Ctrl+D) and `\x1a` (Ctrl+Z) raw and passes them on to the command. A terminal does neither.

They should be echoed as `^D` and `^Z`, each followed by a newline, and removed from what the command reads. With input `"bar\n\x04"` the output shows `bar\n^D\n` and the command reads `b"bar\n"`. In the middle of data, `"bar\x04baz\n"` is echoed as `bar^D\nbaz\n` and read as `b"barbaz\n"`.

When iterating over stdin or calling `readlines()`, a final line made only of such a byte must not be returned as an empty line.
