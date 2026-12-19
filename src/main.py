"""ticit: null guard.

Reads a CSV file (first record is the header) and checks each data row.
``warn``: wrong field count, or an empty / null-like cell (NULL, N/A, NaN,
None). ``fix``: only padding whitespace around cells, which --fix trims.
A UTF-8 BOM is dropped and a semicolon delimiter is detected from the header.

>>> check_row(["a", "b"], 2)
('ok', ['a', 'b'])
>>> check_row([" a", "b "], 2)
('fix', ['a', 'b'])
>>> check_row(["a", ""], 2)[0]
'warn'
>>> check_row(["a", "N/A"], 2)[0]
'warn'
>>> check_row(["a"], 2)[0]
'warn'
>>> import tempfile, os
>>> p = os.path.join(tempfile.mkdtemp(), "d.csv")
>>> _ = open(p, "w", newline="").write("id,name\\r\\n1,ann\\r\\n2, bob\\r\\n3,\\r\\n4,NULL\\r\\n")
>>> run([p])
ticit: row 1: ok - 1,ann
ticit: row 2: fix - 2, bob
ticit: row 3: warn - 3,
ticit: row 4: warn - 4,NULL
1
>>> run(["--strict", p])
ticit: row 2: fix - 2, bob
1
>>> run(["--report", "json", "--max", "2", p])
{"row": 1, "status": "ok", "text": "1,ann"}
{"row": 2, "status": "fix", "text": "2, bob"}
1
>>> run(["--fix", "--quiet", p])
1
>>> open(p + ".fixed", newline="").read()
'id,name\\r\\n1,ann\\r\\n2,bob\\r\\n3,\\r\\n4,NULL\\r\\n'
>>> run([])
2
"""
import csv
import io
import json
import sys

VERSION = "0.3.6"
USAGE = "usage: ticit [--strict] [--max N] [--quiet] [--fix] [--report json] FILE"
NULLS = {"", "null", "n/a", "nan", "none"}


def check_row(fields, width):
    """Return (status, cleaned_fields) for one data row."""
    cleaned = [f.strip() for f in fields]
    if len(fields) != width or any(f.lower() in NULLS for f in cleaned):
        return "warn", fields
    return ("ok" if cleaned == fields else "fix"), cleaned


def run(argv):
    """Check the inputs named in argv and return an exit code."""
    strict = quiet = fix = as_json = False
    limit = None
    paths = []
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--strict":
            strict = True
        elif a == "--quiet":
            quiet = True
        elif a == "--fix":
            fix = True
        elif a == "--report":
            if not args or args.pop(0) != "json":
                print("ticit: --report only supports json", file=sys.stderr)
                return 2
            as_json = True
        elif a == "--max":
            try:
                limit = int(args.pop(0))
                assert limit > 0
            except (IndexError, ValueError, AssertionError):
                print("ticit: --max needs a positive integer", file=sys.stderr)
                return 2
        elif a.startswith("-") and a != "-":
            print("ticit: unknown flag " + a, file=sys.stderr)
            return 2
        else:
            paths.append(a)
    if len(paths) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        if paths[0] == "-":
            text = sys.stdin.read()
        else:
            with open(paths[0], encoding="utf-8-sig", newline="") as fh:
                text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print("ticit: cannot read input: %s" % exc, file=sys.stderr)
        return 2
    first = text.split("\n", 1)[0]
    delim = ";" if first.count(";") > first.count(",") else ","
    records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delim))
    if not records:
        return 0
    header, rows = records[0], records[1:]
    out_rows, bad = [header], 0
    for n, fields in enumerate(rows, 1):
        if limit is not None and n > limit:
            break
        status, cleaned = check_row(fields, len(header))
        out_rows.append(cleaned)
        if strict and status == "ok":
            continue
        bad += status != "ok"
        shown = delim.join(fields)[:70]
        if not quiet:
            if as_json:
                print(json.dumps({"row": n, "status": status, "text": shown}))
            else:
                print("ticit: row %d: %s - %s" % (n, status, shown))
        if strict:
            break
    if fix and paths[0] != "-":
        with open(paths[0] + ".fixed", "w", encoding="utf-8", newline="") as out:
            csv.writer(out, delimiter=delim).writerows(out_rows)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
