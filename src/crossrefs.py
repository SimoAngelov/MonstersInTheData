'''
interactive cross-references between the notebooks: anchors in the headings and links

Two steps, both only in the Markdown cells (the code and the outputs aren't touched):

1. every numbered heading gets an anchor with the section number as its id,
   e.g. "### 3.2.7. Connection ..." -> '### <a id="sec-3-2-7"></a>3.2.7. Connection ...'
   (the id doesn't depend on the text of the heading, so renaming a heading doesn't break a link);
2. the references to sections in the text become links:
   "3.2.7 in `01`" -> "[3.2.7 in `01`](01_data_collection.ipynb#sec-3-2-7)",
   "`01` (3.2.7)" -> "`01` ([3.2.7](01_data_collection.ipynb#sec-3-2-7))",
   "(2.1)" -> "([2.1](#sec-2-1))", and ranges / lists like "4.5.1–4.5.2" or "4.3.1, 4.6.2".

Not touched: LaTeX, code spans, HTML tags (the citations <sup>[n]</sup>), existing links and URLs,
the headings themselves, the bibliography, numbers that aren't a section of the notebook
(0.5, 2.43, 13.09.2022) and numbers followed by a unit (4.5 min, 57.5° N). References to the
proposal ("6.3 in the proposal") stay text: the headings in docs/project_proposal.ipynb have
no numbers, so there is nothing to link to.

The tool is idempotent: text that is already a link isn't touched again and anchors that are
already there aren't added twice, so it can run after every review of new text.

Run from the root of the repository:
    python -m src.crossrefs notebooks/*.ipynb            # add anchors and links
    python -m src.crossrefs --check notebooks/*.ipynb    # only check, write nothing
It isn't part of the DVC pipeline (it doesn't touch the data).
'''
import argparse
import json
import re
import sys
from pathlib import Path

# a section number: 3, 3.2 or 3.2.7
SECTION_NUMBER = r"\d+(?:\.\d+)*"

# a heading with an optional anchor and an optional number: "### <a id="sec-3-2"></a>3.2. Title"
HEADING = re.compile(
    rf'^(?P<hashes>#{{1,6}})[ \t]+(?P<anchor><a id="[^"]*"></a>)?(?P<number>{SECTION_NUMBER})(?P<dot>\.?)(?=[ \t])'
)

# a notebook named in the text: `01` ... `09`
NOTEBOOK_TAG = r"`(?P<tag>0\d)`"

# a group of references: one number, or a range / list of numbers ("4.5.1–4.5.2", "4.3.1, 4.6.2")
GROUP = re.compile(
    rf"(?<![\w.$−\-–/=<>≈±^*\[])(?P<group>{SECTION_NUMBER}(?:(?:–|-|, | and | or ){SECTION_NUMBER})*)"
)

# the parts of a group: the numbers and the separators between them
GROUP_PART = re.compile(rf"{SECTION_NUMBER}")

# the items of a list inside a group: "4.3.1", "4.5.1–4.5.2" in "4.3.1, 4.5.1–4.5.2 and 4.6"
LIST_ITEM = re.compile(rf"{SECTION_NUMBER}(?:[–-]{SECTION_NUMBER})*")

# a number big enough to be a value, not a section ("29598 in `03`")
LARGE_NUMBER = re.compile(r"\d{3,}")

# what can stand right before a reference to a section of the same notebook
LOCAL_MARKER = re.compile(
    r"(?:\(|see |See |also |in |In |from |to |for |and |, |; |\| |– | - |sections? |Sections? |"
    r"output of |introduction of )$"
)

# a reference to another notebook after the numbers: "3.2.7 in `01`", "5.5 of `01`"
SUFFIX_NOTEBOOK = re.compile(rf"^ (?:in|of) {NOTEBOOK_TAG}")

# a reference to another notebook before the numbers: "`01` (3.2.7)", "(`01`, 4.7)", "`01`, 3.2.5–3.2.6"
PREFIX_NOTEBOOK = re.compile(rf"{NOTEBOOK_TAG}(?: \((?:see |sections? )?|, (?:sections? )?)$")

# a reference to the proposal - left as text (its headings have no numbers)
SUFFIX_PROPOSAL = re.compile(r"^ in the proposal")
# ("the proposal, 6.3" is the proposal, "in the proposal, 7.4" is a section of the notebook)
PREFIX_PROPOSAL = re.compile(r"proposal \((?:see )?$|(?<!in the )proposal, $")

# what makes a number a value, not a section: a unit, a percent, a degree, another digit
VALUE_AFTER = re.compile(
    r"^(?:\d|\s?(?:%|°|×|m\b|km\b|cm\b|mm\b|min\b|h\b|s\b|ft\b|hours?\b|days?\b|years?\b|times\b|"
    r"reports?\b|records?\b|encounters?\b|counties\b|million\b))"
)

# whole sections (a number without a dot) are references only in these forms: "Holm (9)", "is in 4)",
# "section 7"; not after code or a quote ("`precip_type` (2)", "\"Aerial\" (4)") - those are counts
WHOLE_SECTION_BEFORE = re.compile(r"(?:(?:^|[\s(][^\s\0`\"'(]*[^\s\0`\"'] )\(|(?:^|\s)(?:in|see) )$")
WHOLE_SECTION_WORD = re.compile(r"(?:^|[\s(])[Ss]ections? $")

# numbers that look like references but aren't, by the words before them: counts ("Alaska (30) and
# Hawaii (5)", "\"Aerial\" (4)"), the upper end of a confidence interval ("[2.0; 3.2]") and sections
# of the proposal without the word "proposal" right before them
NOT_REFERENCES = re.compile(
    r"(?:\[[^\]\n]*; "
    r"|tidy schema \(section "
    r"|proposal says \"[^\"\n]*\" \("
    r"|if there's time left \()$"
)
# a whole section in a sentence that names the proposal is a section of the proposal
PROPOSAL_WORD = re.compile(r"\bproposal\b", flags=re.IGNORECASE)
SENTENCE_START = re.compile(r"(?<=[.?!])\s+|\n")

COUNT_BEFORE = re.compile(r"(?:Aerial|Webcam|Hawaii)\"? \($")

# spans where nothing is linked: code blocks, LaTeX, code spans (except `01`), HTML tags,
# existing links, URLs and the headings
PROTECTED = re.compile(
    r"```.*?```"
    r"|\$\$.*?\$\$"
    r"|\$[^$\n]+\$"
    r"|`[^`\n]+`"
    r"|<sup>.*?</sup>"
    r"|<[^>\n]+>"
    r"|\[[^\]\n]*\]\([^)\n]*\)"
    r"|https?://\S+"
    r"|^#{1,6}[ \t][^\n]*$",
    flags=re.DOTALL | re.MULTILINE,
)

# a code span that is a notebook name - not blanked
NOTEBOOK_SPAN = re.compile(r"`0\d`")

# a link written by this tool or by hand: [text](file.ipynb#id) or [text](#id)
LINK = re.compile(r"\[(?P<text>[^\]\n]*)\]\((?P<file>[^)#\s]*\.ipynb)?#(?P<id>[^)\s]+)\)")

# headings that start the bibliography - nothing after them is linked
BIBLIOGRAPHY = re.compile(r"^#{1,6}[ \t]+(?:Bibliography|References)\b", flags=re.MULTILINE)


# ---------- anchors ----------

def section_id(number: str) -> str:
    '''
    the anchor id of a section

    Parameters
    ----------
    number : string
        section number, e.g. "3.2.7"

    Returns
    -------
    string
        e.g. "sec-3-2-7"
    '''
    return "sec-" + number.replace(".", "-")


def anchor_heading(line: str) -> str:
    '''
    put the anchor in a numbered heading, or fix it if the number has changed

    Parameters
    ----------
    line : string
        one line of a Markdown cell

    Returns
    -------
    string
        the line with the anchor; other lines (and unnumbered headings) come back unchanged
    '''
    match = HEADING.match(line)
    if not match:
        return line

    anchor = f'<a id="{section_id(match["number"])}"></a>'
    return f'{match["hashes"]} {anchor}{line[match.start("number"):]}'


def add_anchors(cells: list) -> int:
    '''
    put anchors in all numbered headings of the Markdown cells (in place)

    Parameters
    ----------
    cells : list
        the cells of a notebook

    Returns
    -------
    integer
        number of headings that changed
    '''
    changed = 0
    for cell in markdown_cells(cells):
        lines = cell_text(cell).split("\n")
        new_lines = [anchor_heading(line) for line in lines]
        changed += sum(old != new for old, new in zip(lines, new_lines))
        set_cell_text(cell, "\n".join(new_lines))

    return changed


def section_ids(cells: list) -> set:
    '''
    the anchor ids that the numbered headings of a notebook have (or will have)

    Parameters
    ----------
    cells : list
        the cells of a notebook

    Returns
    -------
    set
        e.g. {"sec-1", "sec-3-2-7", ...}
    '''
    ids = set()
    for cell in markdown_cells(cells):
        for line in cell_text(cell).split("\n"):
            match = HEADING.match(line)
            if match:
                ids.add(section_id(match["number"]))

    return ids


# ---------- links ----------

def protected_mask(text: str) -> str:
    '''
    the text with every protected span (LaTeX, code, tags, links, headings, bibliography) blanked

    The blanked text has the same length, so positions in it are positions in the original.

    Parameters
    ----------
    text : string
        the text of a Markdown cell

    Returns
    -------
    string
        the text with the protected spans replaced by NUL characters
    '''
    def blank(match: re.Match) -> str:
        # the notebook names (`01`) stay visible - they say where a reference points
        return match.group() if NOTEBOOK_SPAN.fullmatch(match.group()) else "\0" * len(match.group())

    masked = PROTECTED.sub(blank, text)

    bibliography = BIBLIOGRAPHY.search(text)
    if bibliography:
        masked = masked[:bibliography.start()] + "\0" * (len(text) - bibliography.start())

    return masked


def group_target(masked: str, start: int, end: int) -> tuple:
    '''
    which notebook a group of references points to, from the words around it

    Parameters
    ----------
    masked : string
        the text with the protected spans blanked
    start, end : integer
        where the group is

    Returns
    -------
    tuple
        (kind, tag, suffix_end): kind is "notebook", "notebook_last" (only the last number of the group
        is in the notebook, the others are in the proposal), "proposal" or "local"; tag is "01" ... or None;
        suffix_end is where " in `01`" ends, if the link text should include it, else end
    '''
    before, after = masked[:start], masked[end:]

    suffix = SUFFIX_NOTEBOOK.match(after)
    if suffix:
        # "the proposal (6.3 and 7.6 in `03`)": only the last number is in the notebook
        if PREFIX_PROPOSAL.search(before):
            return "notebook_last", suffix["tag"], end + suffix.end()
        return "notebook", suffix["tag"], end + suffix.end()

    prefix = PREFIX_NOTEBOOK.search(before)
    if prefix:
        return "notebook", prefix["tag"], end

    if SUFFIX_PROPOSAL.match(after) or PREFIX_PROPOSAL.search(before):
        return "proposal", None, end

    return "local", None, end


def reference_groups(masked: str) -> list:
    '''
    the groups of numbers in a text, each with the notebook it points to

    A group that points to another notebook ("5.3 and 5.7 in `01`") stays whole. A group in the same
    notebook is split into its list items ("0.87, 6.2" -> "0.87" and "6.2"), so that every item is
    judged by the words right before it; a range ("4.5.1–4.5.2") stays one item.

    Parameters
    ----------
    masked : string
        the text with the protected spans blanked

    Returns
    -------
    list
        (start, end, kind, tag, suffix_end) for every group - see group_target
    '''
    groups = []
    for match in GROUP.finditer(masked):
        start, end = match.span("group")
        kind, tag, suffix_end = group_target(masked, start, end)

        if kind == "proposal":
            continue
        if kind == "notebook_last":
            last = list(LIST_ITEM.finditer(match["group"]))[-1]
            groups.append((start + last.start(), end, "notebook", tag, suffix_end))
        elif kind == "notebook":
            groups.append((start, end, kind, tag, suffix_end))
        else:
            for item in LIST_ITEM.finditer(match["group"]):
                groups.append((start + item.start(), start + item.end(), "local", None, start + item.end()))

    return groups


def is_reference(masked: str, start: int, end: int, numbers: list, kind: str) -> bool:
    '''
    whether a group of numbers is a reference and not a value (2.43, 4.5 min, 57.5° N, a count)

    Parameters
    ----------
    masked : string
        the text with the protected spans blanked
    start, end : integer
        where the group is
    numbers : list
        the numbers in the group
    kind : string
        "notebook" or "local" (see group_target)

    Returns
    -------
    bool
        True if the group should become links
    '''
    before, after = masked[:start], masked[end:]

    if VALUE_AFTER.match(after) or NOT_REFERENCES.search(before):
        return False

    # a reference to the same notebook needs a word before it: "(", "see", "in", "from", ", " ...
    if kind == "local" and not LOCAL_MARKER.search(before):
        return False

    # whole sections (no dot) - only "section 7" / "sections 3, 5", or one number in the forms
    # "Holm (9)", "is in 4)"; with a notebook ("7 in `02`") always
    if kind == "local" and not any("." in number for number in numbers):
        if WHOLE_SECTION_WORD.search(before):
            return True
        if len(numbers) > 1 or not after.startswith(")"):
            return False
        if not WHOLE_SECTION_BEFORE.search(before) or COUNT_BEFORE.search(before):
            return False
        # "fixed in the proposal before we saw the data (5)" - section 5 of the proposal, not of the notebook
        if PROPOSAL_WORD.search(SENTENCE_START.split(before)[-1]):
            return False

    return True


def link_references(text: str, own_file: str, targets: dict) -> tuple:
    '''
    turn the references to sections in the text of one Markdown cell into links

    Parameters
    ----------
    text : string
        the text of the cell
    own_file : string
        file name of the notebook the cell is in, e.g. "04_data_analysis.ipynb"
    targets : dict
        {file name: set of anchor ids} for every notebook that can be linked to

    Returns
    -------
    tuple
        (new text, number of links added, list of references to a missing section)
    '''
    masked = protected_mask(text)
    files_by_tag = {name[:2]: name for name in targets}

    replacements = []   # (start, end, new text)
    missing = []

    for start, end, kind, tag, suffix_end in reference_groups(masked):
        group = masked[start:end]
        parts = list(GROUP_PART.finditer(group))
        numbers = [part.group() for part in parts]

        if not is_reference(masked, start, end, numbers, kind):
            continue

        target_file = files_by_tag.get(tag) if kind == "notebook" else own_file
        if target_file is None:
            missing.append(f"`{tag}` (no such notebook): {group}")
            continue

        ids = targets[target_file]
        found = [section_id(number) in ids for number in numbers]
        if not any(found):
            # a reference to another notebook must exist; in the same notebook it's probably a value
            if kind == "notebook" and not any(LARGE_NUMBER.fullmatch(n) for n in numbers):
                missing.append(f"{group} in `{tag}`")
            continue
        if not all(found):
            # a range or list in the same notebook with a missing end is ambiguous ("sections 4.2–4.7"
            # in `02` means `01`) - nothing is linked, it's reported
            if kind == "local":
                missing.append(f"{group} ({own_file}): ambiguous, "
                               f"{', '.join(n for n, ok in zip(numbers, found) if not ok)} not found")
                continue
            missing.append(f"{group} (`{tag}`): "
                           f"{', '.join(n for n, ok in zip(numbers, found) if not ok)} not found")

        href_file = "" if target_file == own_file else target_file
        for index, part in enumerate(parts):
            if not found[index]:
                continue
            part_start, part_end = start + part.start(), start + part.end()
            # the last number of a group with " in `01`" after it takes the suffix into the link text
            if index == len(parts) - 1 and suffix_end > end:
                part_end = suffix_end
            label = text[part_start:part_end]
            href = f"{href_file}#{section_id(part.group())}"
            replacements.append((part_start, part_end, f"[{label}]({href})"))

    new_text = text
    for start, end, new in sorted(replacements, reverse=True):
        new_text = new_text[:start] + new + new_text[end:]

    return new_text, len(replacements), missing


def check_links(text: str, own_file: str, targets: dict) -> list:
    '''
    check that every link in the text of a Markdown cell points to an existing anchor

    Parameters
    ----------
    text : string
        the text of the cell
    own_file : string
        file name of the notebook the cell is in
    targets : dict
        {file name: set of anchor ids}

    Returns
    -------
    list
        one message per broken link (empty if all are fine)
    '''
    problems = []
    for match in LINK.finditer(text):
        target_file = match["file"] or own_file
        if target_file not in targets:
            problems.append(f"{match.group()}: no notebook {target_file}")
        elif match["id"] not in targets[target_file]:
            problems.append(f"{match.group()}: no anchor {match['id']} in {target_file}")

    return problems


# ---------- notebooks ----------

def markdown_cells(cells: list) -> list:
    '''
    the Markdown cells of a notebook

    Parameters
    ----------
    cells : list
        the cells of a notebook

    Returns
    -------
    list
        only the Markdown cells (the same objects, so changing them changes the notebook)
    '''
    return [cell for cell in cells if cell["cell_type"] == "markdown"]


def cell_text(cell: dict) -> str:
    '''
    the source of a cell as one string

    Parameters
    ----------
    cell : dict
        one cell of a notebook; its source is a list of lines or a string

    Returns
    -------
    string
        the whole source
    '''
    source = cell["source"]
    return "".join(source) if isinstance(source, list) else source


def set_cell_text(cell: dict, text: str) -> None:
    '''
    write the source of a cell back as a list of lines, as Jupyter does (in place)

    Parameters
    ----------
    cell : dict
        one cell of a notebook
    text : string
        the new source
    '''
    cell["source"] = text.splitlines(keepends=True)


def read_notebook(path: Path) -> dict:
    '''
    read a notebook as JSON

    Parameters
    ----------
    path : Path
        the .ipynb file

    Returns
    -------
    dict
        the notebook: cells, metadata, nbformat
    '''
    return json.loads(path.read_text(encoding="utf-8"))


def write_notebook(path: Path, notebook: dict) -> None:
    '''
    write a notebook in the same format as Jupyter (indent 1, UTF-8, newline at the end)

    An unchanged notebook is written back byte for byte the same, so git sees only real changes.

    Parameters
    ----------
    path : Path
        the .ipynb file
    notebook : dict
        the notebook, as read_notebook returns it
    '''
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def process(paths: list, check_only: bool = False) -> int:
    '''
    add anchors and links to the notebooks, or only check the links

    Parameters
    ----------
    paths : list
        notebook files; all must be in the same folder (links are by file name)
    check_only : bool
        only check, write nothing (default False)

    Returns
    -------
    integer
        number of problems found (broken links and references to missing sections)
    '''
    paths = [Path(path) for path in paths]
    folders = {path.resolve().parent for path in paths}
    assert len(folders) == 1, f"All notebooks must be in one folder, got {sorted(map(str, folders))}"

    notebooks = {path.name: read_notebook(path) for path in paths}
    targets = {name: section_ids(notebook["cells"]) for name, notebook in notebooks.items()}

    problems = 0
    for path in paths:
        name = path.name
        cells = notebooks[name]["cells"]
        anchors = links = 0
        messages = []

        if not check_only:
            anchors = add_anchors(cells)
            for cell in markdown_cells(cells):
                new_text, added, missing = link_references(cell_text(cell), name, targets)
                links += added
                messages += [f"missing section: {message}" for message in missing]
                if added:
                    set_cell_text(cell, new_text)
            if anchors or links:
                write_notebook(path, notebooks[name])

        total_links = 0
        for cell in markdown_cells(cells):
            text = cell_text(cell)
            total_links += len(LINK.findall(text))
            messages += [f"broken link: {message}" for message in check_links(text, name, targets)]

        if check_only:
            print(f"{name}: {len(targets[name])} sections, {total_links} links")
        else:
            print(f"{name}: {anchors} anchors and {links} links added "
                  f"({len(targets[name])} sections, {total_links} links in total)")
        for message in messages:
            print(f"\t{message}")
        problems += len(messages)

    return problems


def main(argv: list | None = None) -> int:
    '''
    command line: python -m src.crossrefs [--check] notebooks/*.ipynb

    Parameters
    ----------
    argv : list or None
        the arguments (default None - the ones from the command line)

    Returns
    -------
    integer
        0 if there are no problems, 1 otherwise (so it can stop a script before a commit)
    '''
    parser = argparse.ArgumentParser(description="Anchors in the headings and links between the notebooks.")
    parser.add_argument("notebooks", nargs="+", help="notebook files, e.g. notebooks/*.ipynb")
    parser.add_argument("--check", action="store_true", help="only check the links, write nothing")
    args = parser.parse_args(argv)

    problems = process(args.notebooks, check_only=args.check)
    if problems:
        print(f"{problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
