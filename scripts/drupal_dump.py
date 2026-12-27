"""Minimal parser for a mysqldump file: returns {table: [row_dict, ...]}."""
import re

ESC = {'0': '\0', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a', 'b': '\b'}


def _parse_values(s, i):
    """Parse '(...),(...);' starting at index i. Yields tuples."""
    n = len(s)
    while i < n:
        while s[i] in ' ,\n':
            i += 1
        if s[i] == ';':
            return
        assert s[i] == '(', s[i:i + 50]
        i += 1
        row = []
        while True:
            c = s[i]
            if c == "'":
                i += 1
                buf = []
                while True:
                    c = s[i]
                    if c == '\\':
                        nxt = s[i + 1]
                        buf.append(ESC.get(nxt, nxt))
                        i += 2
                    elif c == "'":
                        if s[i + 1] == "'":
                            buf.append("'")
                            i += 2
                        else:
                            i += 1
                            break
                    else:
                        j = i
                        while s[j] not in "\\'":
                            j += 1
                        buf.append(s[i:j])
                        i = j
                row.append(''.join(buf))
            else:
                j = i
                while s[j] not in ',)':
                    j += 1
                tok = s[i:j].strip()
                if tok == 'NULL':
                    row.append(None)
                else:
                    row.append(tok)  # keep as str, like quoted values
                i = j
            if s[i] == ',':
                i += 1
                continue
            if s[i] == ')':
                i += 1
                break
        yield row


def load(path, tables=None):
    text = open(path, encoding='utf-8').read()
    cols = {}
    for m in re.finditer(r'CREATE TABLE `(\w+)` \((.*?)\n\)', text, re.S):
        cols[m.group(1)] = re.findall(r'^\s+`(\w+)`', m.group(2), re.M)
    data = {}
    for m in re.finditer(r'^INSERT INTO `(\w+)` VALUES ', text, re.M):
        t = m.group(1)
        if tables and t not in tables:
            continue
        rows = data.setdefault(t, [])
        for r in _parse_values(text, m.end()):
            rows.append(dict(zip(cols[t], r)))
    return data, cols
