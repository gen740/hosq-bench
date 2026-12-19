"""Static allocation tables for the overview and individual workloads."""

import csv
import shutil
from collections import defaultdict
from statistics import median

from heap.collect import MODELS, OPERATIONS, check_rows


def load(report, site, formats, cases, seeds):
    source = report / "heap.csv"
    if not source.is_file():
        return []
    with source.open() as stream:
        rows = list(csv.DictReader(stream))
    check_rows(rows, report / "raw", formats, cases, seeds)
    shutil.copyfile(source, site / "data/heap.csv")
    output = report / "write-reuse.csv"
    if output.is_file():
        with output.open() as stream:
            extra = list(csv.DictReader(stream))
        check_rows(extra, report / "raw", formats, cases, seeds, ("write-reuse",))
        shutil.copyfile(output, site / "data/write-reuse.csv")
        rows.extend(extra)
    return rows


def summarize(rows):
    # As in the timing report, give each distinct wire equal weight.
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        key = r["format"], r["library"], r["operation"], r["case"]
        groups[key][r["wire_fingerprint"]].append((int(r["calls"]), int(r["requested_bytes"])))
    totals = defaultdict(lambda: [0, 0])
    for (fmt, model, op, _), wires in groups.items():
        for i in range(2):
            totals[fmt, model, op][i] += median(
                median(pair[i] for pair in samples) for samples in wires.values())
    return totals


def table(rows, formats, case=None, op=None):
    if not rows:
        return ""
    if case:
        rows = [r for r in rows if r["case"] == case and r["operation"].startswith(op)]
    totals = summarize(rows)
    operations = {k: v for k, v in OPERATIONS.items() if not op or k.startswith(op)}
    repeated = [r for r in rows if r["operation"] == "write-reuse"]
    if repeated:
        operations["write-reuse"] = "Write after clear"
    groups = "".join(f'<th scope="colgroup" colspan="2">{v}</th>' for v in operations.values())
    labels = "".join(f'<th scope="col">{v}</th>' for v in MODELS.values()) * len(operations)
    body = []
    for fmt, name in formats.items():
        cells = []
        for operation in operations:
            for model in MODELS:
                calls, size = totals[fmt, model, operation]
                amount = f"{size:,} B" if case or size < 10000 else f"{size / 1e6:.2f} MB"
                count = f"{calls:,} call" + ("" if calls == 1 else "s")
                cells.append(f"<td>{amount}<small>{count}</small></td>")
        body.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}</tr>')
    if case:
        description = ('Each cell shows the median requested bytes and allocation calls per document. '
                       'The counter runs separately from the timer with default HOSQ settings. '
                       '<a href="index.html#heap">All formats and measurement method</a>')
        if op == "read":
            description += ' Reuse repeats the same input after <code>reset()</code>.'
        elif repeated:
            description += (' The first-write probe uses a newly parsed document. The repeat probe '
                            'keeps the document and calls <code>clear()</code> on the output '
                            'string between writes.')
        else:
            description += ' The model is ready before counting starts. Each write uses a new output string.'
    else:
        reuse = [r for r in rows if r["operation"] == "read-reuse"]
        counts = []
        for model, name in MODELS.items():
            samples = [r for r in reuse if r["library"] == model]
            zero = sum(int(r["calls"]) == 0 for r in samples)
            counts.append(f'<strong>{zero:,} of {len(samples):,} {name} reads</strong>')
        description = ("After <code>reset()</code>, " + " and ".join(counts) +
                       " needed no new heap allocations. Each row sums one operation per standard "
                       "workload. Cells show requested bytes and allocation calls with default HOSQ settings.")
        extra = {r["case"] for r in reuse if int(r["calls"])}
        if extra == {"translation-map"} and all(
                int(r["calls"]) == (r["library"] == "hosq" and r["case"] == "translation-map")
                for r in reuse):
            description += (' The typed <a href="translation-map-read.html#heap">translation-map</a> '
                            'read makes one allocation per document for the vector owned by '
                            '<code>MappingValue</code>.')
    details = "" if case else """
<p class="matrix-note">We count C++ <code>new</code> and <code>new[]</code> requests, including aligned allocations, in a separate run. Each read copies the input. Reuse starts with a document that has already parsed the same bytes, then counts <code>reset()</code>, <code>assign()</code> and parsing together. Its existing capacity remains allocated. Larger or different inputs may need more space.</p>
<p class="matrix-note">The first write uses a newly parsed document and an empty output string. Verification uses a separate document. We take the median per distinct input, then the median across inputs for each workload. Totals exclude the source buffer, allocator overhead and stack space. Requested bytes include temporary buffers and differ from peak memory. 1 MB = 1,000,000 bytes.</p>"""
    downloads = '<a href="data/heap.csv" download>Fresh reads, reads after reset and fresh writes (CSV)</a>'
    if repeated:
        downloads += ' · <a href="data/write-reuse.csv" download>Writes after clear (CSV)</a>'
        if not case:
            groups_by_model = [[r for r in repeated if r["library"] == m] for m in MODELS]
            counts = [f'{sum(int(r["calls"]) == 0 for r in group):,} of {len(group):,} {label}'
                      for group, label in zip(groups_by_model, MODELS.values())]
            extra = {r["format"] for r in repeated if int(r["calls"])}
            note = ""
            if extra == {"flexbuffers"}:
                note = (" Only FlexBuffers allocated after clearing the output. Its writer can grow "
                        "a stack of pending values and use temporary storage to sort map keys.")
            details += (f'<p class="matrix-note">After <code>clear()</code>, {" and ".join(counts)} '
                        'writes made no allocation requests. Each call builds a new writer around '
                        'the same document and output string. We count any new temporary buffers. '
                        f'We check that both encodings produce identical bytes.{note}</p>')
    return f"""<h2 id="heap">HOSQ heap allocations</h2>
<p>{description}</p>
<div class="table-scroll" role="region" tabindex="0" aria-label="Heap allocation requests by format">
<table class="summary-matrix"><thead><tr><th scope="col" rowspan="2">Format</th>{groups}</tr>
<tr>{labels}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{details}
<p>{downloads}</p>"""
