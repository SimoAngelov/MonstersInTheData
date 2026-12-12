'''
compares the printed text of the notebooks with a commit, before the new outputs go into Git

Only the text that the code cells print (stdout and stderr) is compared - not the figures,
the tables or the Folium maps. After Restart and Run All on Windows a block of printed text
sometimes comes out twice (the same text, the same numbers) - in a different cell each run.
The code prints it once, so a doubled block shouldn't be committed. This script shows the
cells whose printed text differs from the commit, so they can be run again before the commit.

A cell that differs isn't always an error: after a change in the code its output should
change too. The script only lists the cells - each one is checked by eye.

Run from the root of the repository:
    python -m src.check_outputs notebooks/*.ipynb                # compare with HEAD
    python -m src.check_outputs --ref main~1 notebooks/*.ipynb   # compare with another commit
A notebook that isn't in the commit yet is skipped. It isn't part of the DVC pipeline.
'''
import argparse
import glob
import json
import subprocess
import sys
from pathlib import Path


def printed_text(notebook: dict) -> list:
    '''
    the printed text of every code cell

    Parameters
    ----------
    notebook : dict
        the notebook, as read from the .ipynb file

    Returns
    -------
    list
        one (first line of the code, printed text) pair per code cell, in order
    '''
    cells = []
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        text = "".join(
            "".join(output.get("text", ""))
            for output in cell.get("outputs", [])
            if output.get("output_type") == "stream"
        )
        first_line = ("".join(cell["source"]).splitlines() or [""])[0]
        cells.append((first_line, text))
    return cells


def notebook_at(ref: str, path: Path) -> dict | None:
    '''
    the notebook as it is in a commit

    Parameters
    ----------
    ref : str
        the commit, e.g. "HEAD"
    path : Path
        the notebook file, relative to the root of the repository

    Returns
    -------
    dict or None
        the notebook, or None if it isn't in that commit
    '''
    result = subprocess.run(["git", "show", f"{ref}:{path.as_posix()}"], capture_output=True)
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return json.loads(result.stdout.decode("utf-8"))


def compare(paths: list, ref: str = "HEAD") -> int:
    '''
    prints the code cells whose printed text differs from the commit

    Parameters
    ----------
    paths : list
        the notebook files
    ref : str
        the commit to compare with (default "HEAD")

    Returns
    -------
    integer
        the number of cells that differ
    '''
    # cmd on Windows doesn't expand notebooks/*.ipynb, so the pattern is expanded here
    files = []
    for pattern in paths:
        files += sorted(glob.glob(pattern)) if glob.has_magic(pattern) else [pattern]

    total = 0
    for path in map(Path, files):
        old = notebook_at(ref, path)
        if old is None:
            print(f"{path}: not in {ref}, skipped")
            continue
        new = json.loads(path.read_text(encoding="utf-8"))
        old_cells, new_cells = printed_text(old), printed_text(new)
        if len(old_cells) != len(new_cells):
            print(f"{path}: {len(old_cells)} code cells in {ref}, {len(new_cells)} now - compare by hand")
            total += 1
            continue

        differ = 0
        for number, ((first_line, old_text), (_, new_text)) in enumerate(zip(old_cells, new_cells), start=1):
            if old_text != new_text:
                differ += 1
                print(f"\tcode cell {number}: {first_line[:70]}")
                print(f"\t\t{len(old_text)} characters in {ref}, {len(new_text)} now")
        print(f"{path}: {differ} code cell(s) with different printed text")
        total += differ
    return total


def main(argv: list | None = None) -> int:
    '''
    command line: python -m src.check_outputs [--ref HEAD] notebooks/*.ipynb

    Parameters
    ----------
    argv : list or None
        the arguments (default None - the ones from the command line)

    Returns
    -------
    integer
        0 if the printed text is the same everywhere, 1 otherwise (so it can stop a script before a commit)
    '''
    parser = argparse.ArgumentParser(description="Compares the printed text of the notebooks with a commit.")
    parser.add_argument("notebooks", nargs="+", help="notebook files, e.g. notebooks/*.ipynb")
    parser.add_argument("--ref", default="HEAD", help="the commit to compare with (default HEAD)")
    args = parser.parse_args(argv)

    return 1 if compare(args.notebooks, args.ref) else 0


if __name__ == "__main__":
    sys.exit(main())