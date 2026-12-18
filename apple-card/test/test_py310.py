"""Your Mac runs Python 3.10; CI and the cloud run 3.12+. Python 3.12 accepts f-strings that 3.10 rejects
(the same quote inside the braces, a backslash inside the braces), so this test finds them before they reach the Mac."""
import glob, io, os, sys, tokenize, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def problems(path):
    out = []
    if sys.version_info < (3, 12): return out        # on 3.10/3.11 the interpreter itself already rejects these
    stack = []                                        # one entry per open f-string: [quote, brace_depth]
    for tok in tokenize.generate_tokens(io.StringIO(open(path).read()).readline):
        t, s, (row, _), _, _ = tok
        if t == tokenize.FSTRING_START:
            q = s[-3:] if s.endswith(('"""', "'''")) else s[-1]
            if stack and stack[-1][1] > 0 and q == stack[-1][0] and len(q) == 1:
                out.append(f"{os.path.relpath(path, ROOT)}:{row}: same quote reused inside an f-string expression")
            stack.append([q, 0])
        elif t == tokenize.FSTRING_END:
            stack.pop()
        elif stack and t == tokenize.OP and s == "{" and not stack[-1][1] == -1:
            stack[-1][1] += 1
        elif stack and t == tokenize.OP and s == "}":
            stack[-1][1] = max(0, stack[-1][1] - 1)
        elif stack and stack[-1][1] > 0 and t == tokenize.STRING and len(stack[-1][0]) == 1 and s[0] == stack[-1][0] and "\\" not in s[:0]:
            out.append(f"{os.path.relpath(path, ROOT)}:{row}: same quote reused inside an f-string expression")
        if stack and stack[-1][1] > 0 and "\\" in s and t == tokenize.STRING:
            out.append(f"{os.path.relpath(path, ROOT)}:{row}: backslash inside an f-string expression")
    return out


class Py310(unittest.TestCase):
    def test_scripts_use_only_py310_fstrings(self):
        found = []
        for f in glob.glob(os.path.join(ROOT, "scripts", "*.py")) + glob.glob(os.path.join(ROOT, "test", "*.py")) + glob.glob(os.path.join(ROOT, "mcp_server", "*.py")):
            found += problems(f)
        self.assertEqual(found, [], "\n".join(found))

    def test_detector_catches_the_bad_pattern(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as t: t.write('P={"a":1}\nx = f"{P["a"]}"\n')
        try:
            if sys.version_info >= (3, 12): self.assertTrue(problems(t.name))
        finally: os.unlink(t.name)


if __name__ == "__main__": unittest.main()
