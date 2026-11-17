"""merge-toml.py <tracked.toml> <live.toml>

Deep-merge the tracked file's keys into the live config (tracked wins), keeping
everything else. Prints the merged TOML to stdout; exits 10 if the live file
already matches, so nothing needs writing. Comments in the live file are lost
when it is rewritten (codex rewrites it itself anyway). Needs Python 3.11+.
"""
import json
import re
import sys
import tomllib

src, dst = sys.argv[1:3]
with open(src, "rb") as f:
    tracked = tomllib.load(f)
try:
    with open(dst, "rb") as f:
        live = tomllib.load(f)
except FileNotFoundError:
    live = {}


def merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


merged = merge(live, tracked)
if merged == live:
    sys.exit(10)

BARE = re.compile(r"^[A-Za-z0-9_-]+$")


def key(k):
    return k if BARE.match(k) else json.dumps(k, ensure_ascii=False)


def value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)  # JSON escapes are valid TOML basic strings
    if isinstance(v, list):
        return "[" + ", ".join(value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ", ".join(f"{key(k)} = {value(x)}" for k, x in v.items()) + "}"
    raise TypeError(f"can't write {type(v).__name__} values")


def is_table_array(v):
    return isinstance(v, list) and v and all(isinstance(x, dict) for x in v)


def emit(table, path, lines, header="[{}]"):
    plain = {k: v for k, v in table.items() if not isinstance(v, dict) and not is_table_array(v)}
    # a table holding only subtables needs no header of its own
    if path and (plain or not table or header == "[[{}]]"):
        lines.append("\n" + header.format(".".join(map(key, path))))
    for k, v in plain.items():
        lines.append(f"{key(k)} = {value(v)}")
    for k, v in table.items():
        if isinstance(v, dict):
            emit(v, path + [k], lines)
        elif is_table_array(v):
            for item in v:
                emit(item, path + [k], lines, "[[{}]]")


lines = []
emit(merged, [], lines)
out = "\n".join(lines).lstrip("\n") + "\n"
if tomllib.loads(out) != merged:  # never write something that reads back differently
    sys.exit("merge-toml: round-trip check failed, not writing")
sys.stdout.write(out)
