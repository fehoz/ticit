# ticit

This repository holds ticit, a dependency-free Python helper that makes null guard on CSV files predictable.

ticit: compact csv utility for null guard (python)


## Documentation

- [Usage guide](./USAGE.md): commands, flags and exit codes
- [Design notes](./DESIGN.md): scope and the decisions behind the output format
- [FAQ](./FAQ.md): common questions about null guard
- [Changelog](./CHANGELOG.md): what changed in each release
- [Examples](./EXAMPLES.md): sample inputs and the reports they produce
- [Releases](https://github.com/fehoz/ticit/releases) and [wiki](https://github.com/fehoz/ticit/wiki)

## Why

The tool exists because RFC 4180 is followed loosely; quoted newlines inside fields are common. A related trap is that header names often differ only in case, spaces or punctuation.

The usual reason a CSV import goes wrong is a row that is short, or a cell that is empty or says `NULL`, `N/A` or `NaN` where a value was expected. ticit reads the file with a real CSV parser, so quoted commas and quoted newlines do not confuse the row count, and reports each data row as fine, tidy-able or suspect.

## Install

```sh
pip install git+https://github.com/fehoz/ticit
```

No runtime dependencies. Tested with Python 3.10+. The tool is the single file `src/main.py`.

## Usage

The first record of the file is the header and sets the expected number of fields. Every later record is a row, numbered from 1.

```csv
id,name,city
1,Ann,Oslo
2, Bob ,Rome
3,Cy,
4,Di,N/A
5,Ed
```

```sh
python3 src/main.py people.csv
```

```text
ticit: row 1: ok - 1,Ann,Oslo
ticit: row 2: fix - 2, Bob ,Rome
ticit: row 3: warn - 3,Cy,
ticit: row 4: warn - 4,Di,N/A
ticit: row 5: warn - 5,Ed
```

The exit status is 1. The text after the dash is the row's fields joined with the delimiter, cut to 70 characters.

What the statuses mean:

- `ok`: the right number of fields and no null-like cell.
- `fix`: only padding. Spaces or tabs around cells, which `--fix` trims.
- `warn`: the row has more or fewer fields than the header, or a cell is empty or reads `NULL`, `N/A`, `NaN` or `None` in any capitalisation. ticit cannot know what the value should have been, so it never rewrites these.

Or from code:

```python
from main import run

status = run(["--fix", "data.csv"])
print(status)
```

Exit status is 0 when every row passes, 1 when something needs attention, 2 on bad input.

## Options

| Flag | What it does |
|---|---|
| `--strict` | fail on the first problem instead of collecting all of them |
| `--max N` | stop after N rows |
| `--quiet` | print nothing, only set the exit code |
| `--fix` | write a corrected copy next to the input |
| `--report json` | print findings as one JSON object per line |

`--max` needs a positive integer and counts data rows, not the header. `--report` accepts only `json`. A file name of `-` reads standard input. Other flags exit with status 2.

### JSON report

```sh
python3 src/main.py --report json --max 3 people.csv
```

```text
{"row": 1, "status": "ok", "text": "1,Ann,Oslo"}
{"row": 2, "status": "fix", "text": "2, Bob ,Rome"}
{"row": 3, "status": "warn", "text": "3,Cy,"}
```

### Stopping at the first problem

With `--strict`, rows that are `ok` are skipped and the run stops at the first row that is not:

```sh
python3 src/main.py --strict people.csv
```

```text
ticit: row 2: fix - 2, Bob ,Rome
```

### Writing a corrected copy

```sh
python3 src/main.py --fix --quiet people.csv
cat people.csv.fixed
```

```csv
id,name,city
1,Ann,Oslo
2,Bob,Rome
3,Cy,
4,Di,N/A
5,Ed
```

The `.fixed` file is written with the standard CSV writer: fields are quoted only when they need it and rows end in `\r\n`. Padding is trimmed, and rows that got a `warn` are copied through unchanged. The original file is not modified. With `--max N`, the copy holds only the header and the first N rows.

## Edge cases it handles

- Empty trailing columns change the field count per row, so `5,Ed` above is a `warn` for being one field short.
- Excel adds a BOM, which is dropped when reading, and may use semicolons in some locales. If the header line has more `;` than `,`, the file is read as semicolon-separated:

```text
ticit: row 1: ok - 1;Ann
ticit: row 2: warn - 2;
```

- Quoted newlines inside a field stay inside one row; the report shows the field with its line break:

```text
ticit: row 1: ok - 1,two
lines
ticit: row 2: warn - 2,
```

- A file with only a header has no rows, prints nothing and exits 0.
- A completely empty file also exits 0.
- Locale-specific formats such as decimal commas are detected but not converted.

## Reading from standard input

```sh
cat pipe.csv | python3 src/main.py -
```

```text
ticit: row 1: ok - 7,Zed
ticit: row 2: warn - 8,
```

`--fix` does nothing for standard input because there is no file name to write next to.

## In CI

```sh
python3 src/main.py --quiet export.csv || { echo "export.csv has bad rows" >&2; exit 1; }
```

On a clean file ticit reports every row:

```text
ticit: row 1: ok - 1,Ann
ticit: row 2: ok - 2,Bob
```

## Troubleshooting

A missing file, a file that is not UTF-8, an unknown flag, or no file name at all exits with 2. The first two print a message on standard error:

```text
ticit: cannot read input: [Errno 2] No such file or directory: 'gone.csv'
```

If everything is reported as `warn` with a field-count problem, the delimiter is probably something other than `,` or `;`. Tabs are not detected.

## Using it from code

`check_row(fields, width)` checks one parsed row against the header width and returns `(status, cleaned_fields)`. `run(argv)` returns the exit code and does not exit.

```python
from main import check_row

print(check_row([" a", "b "], 2))
```

```text
('fix', ['a', 'b'])
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | every row checked is `ok`, or the file had no rows |
| 1 | at least one row is `fix` or `warn` |
| 2 | bad input: unreadable file, invalid UTF-8, unknown flag, bad `--max` or `--report` value, or a missing or extra file name |

`--quiet` and `--fix` leave the code alone. A run that writes a corrected copy still exits 1, so a CI job notices that the committed file had problems. With `--strict`, rows that are `ok` are not counted and the first problem ends the run.

## Counting problems in a shell script

The JSON report has one object per line, which makes counting easy without a JSON parser:

```sh
python3 src/main.py --report json people.csv | grep -c '"status": "warn"'
```

```text
3
```

Each object has the row number, the status and the shortened row text. Use `--quiet` instead when only the exit code matters.

## A typical clean-up workflow

1. Run `python3 src/main.py data.csv` and read the report.
2. Run again with `--fix --quiet` to get `data.csv.fixed`, which has the padding trimmed.
3. Open the original at each `warn` row and decide what the missing value should be. The row number counts data rows, so row 1 is the line after the header (unless a quoted field spans several lines).
4. Re-run on the corrected file until the exit status is 0.

Header names are never checked or changed, so two columns that differ only in case or spacing are left for you to spot.

## Limitations

Locale-specific formats are detected but not converted. The whole file is read into memory. Only `,` and `;` are recognised as delimiters, and the header is assumed to be the first record.

## FAQ

**What about very large inputs?**
The file is read in full before checking, so memory use grows with file size.

**Is the output stable?**
Yes. Rows are reported in file order, so two runs over the same input produce identical output.

**Does it change my CSV files?**
Only with `--fix`, and then it writes a new file; the input is never modified in place.

**Why is an empty cell a warning?**
Because an empty cell and a missing value look the same, and the point of the tool is to guard against nulls reaching code that does not expect them.

## Testing

Doctests in the file cover the row check and the command line:

```sh
python3 -m doctest src/main.py
```

## Contributing

Small pull requests with a test case are welcome.

## Design choices

The parser never guesses silently; it reports ambiguity. Errors go to stderr and findings to stdout. There is no configuration file, only flags.
