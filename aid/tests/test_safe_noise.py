"""The noise test of the safe mode: right answers whose printed texts the model copied a little differently (EUR before a price, a decimal point for
the comma, a unit after the quantity, an ISO date) flag nothing, since the aid compares what it reads from both texts and not the texts."""
import copy
import re

import pytest

from aid.readers.order_check import Check, check_document
from aid.readers.pdf_text import extract_lines
from aid.tests import safe_set
from aid.tests.conftest import deps


def _set(entry, field, change):
    entry = copy.deepcopy(entry)
    if entry[field]["printed"]:
        entry[field]["printed"] = change(entry[field]["printed"])
    return entry


NOISE = {"none": lambda e: e,
         "currency before the price": lambda e: _set(e, "unit_price", lambda p: "EUR " + p),
         "point for comma": lambda e: _set(e, "unit_price", lambda p: p.replace(",", ".") if p.count(",") == 1 and "." not in p else p),
         "unit after the quantity": lambda e: _set(e, "quantity", lambda p: p + " st"),
         "iso date": lambda e: _set(e, "delivery_date", lambda p: re.sub(r"(\d{2})[-.](\d{2})[-.](\d{4})", r"\3-\2-\1", p))}
NOT_CLEAN = {"P-MU05", "P-MU16", "P-MU19"}       # the scans have no text layer; MU19 has one price for two order lines (no clean answer)


@pytest.mark.parametrize("noise", list(NOISE))
def test_a_right_answer_with_its_printed_texts_copied_a_little_differently_flags_nothing(tmp_path, madeup_out, noise):
    right, _ = safe_set.build(tmp_path)
    store = deps(tmp_path / "d", madeup_out).store
    flagged = []
    for name, path, number, form, extra in right:
        if name in NOT_CLEAN or extra is not None:
            continue
        form = copy.deepcopy(form)
        form["lines"] = [NOISE[noise](e) if e["status"] == "confirmed" else e for e in form["lines"]]
        unproven = []
        order = store.candidates(number, "confirmation")[-1].document
        check_document(Check.model_validate(form), order, extract_lines(path), safe=True, unproven=unproven, source_file=path.name, pages=1, reader="x")
        if unproven:
            flagged.append((name, [(one.line_id, one.field, one.why) for one in unproven]))
    assert flagged == []
