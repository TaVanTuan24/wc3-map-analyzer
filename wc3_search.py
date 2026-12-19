# -*- coding: utf-8 -*-
"""wc3_search.py - tim kiem van ban trong script (dung duoc doc lap voi GUI)."""
import re
from collections import namedtuple

Match = namedtuple("Match", "line col length text index")  # line, col: 1-based/0-based; index = offset trong text


def find_all(text, query, case_sensitive=False, regex=False, whole_word=False, limit=100000):
    """Tra ve list Match. Regex hong -> []"""
    if not query:
        return []
    try:
        pat = query if regex else re.escape(query)
        if whole_word:
            pat = r"\b(?:%s)\b" % pat
        rx = re.compile(pat, 0 if case_sensitive else re.IGNORECASE)
    except re.error:
        return []
    res = []
    # tinh dong bang cach dem '\n' tang dan
    line_starts = [0]
    for m in re.finditer("\n", text):
        line_starts.append(m.end())
    import bisect
    for m in rx.finditer(text):
        if m.end() == m.start():
            continue
        ln = bisect.bisect_right(line_starts, m.start())
        col = m.start() - line_starts[ln - 1]
        end = text.find("\n", m.start())
        res.append(Match(ln, col + 1, m.end() - m.start(),
                         text[line_starts[ln - 1]:end if end >= 0 else len(text)], m.start()))
        if len(res) >= limit:
            break
    return res
