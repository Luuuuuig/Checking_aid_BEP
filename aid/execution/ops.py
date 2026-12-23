"""The write operations of the checking aid: one WriteOp is one change to the ERP, or one change prepared for the buyer.

old_value and new_value hold the values in the normal forms of the aid.schema module docstring: plain decimal strings
("12.50") for a price or a quantity, ISO dates ("2026-11-16") or weeks ("2026-W47") for a delivery date, and the status
text for a status. The routing decides which operations a finding gets, a writer applies them and the undo applies their
inverses (aid/execution/writer.py).

po_line_add (rule X01 of aid/pipeline.py, aid/charges.py) adds a new line to the order: its description, the quantity "1" and the amount as its
new value (no old value: the line is not there yet). It has no line id and no article. It is never written into a system: a writer that
cannot make it prepares it, for the list "In Exact invoeren". Its undo is the same operation with the amount as the old value and none as the
new one: the line is to be removed again. The description and the quantity are left out of a dump while None, so that the record of every
other operation stays as it was.
"""
from typing import Literal

from pydantic import BaseModel, Field

# detach_document is the inverse of attach_document, used by the undo only.
OpKind = Literal["po_line_price", "po_line_date", "po_line_quantity", "article_price", "attach_document", "detach_document",
                 "set_status", "po_line_add"]


class WriteOp(BaseModel):
    kind: OpKind
    po_number: str
    version: int | None
    line_id: str | None = None           # the PO line the operation concerns, where it concerns one
    article_code: str | None = None      # the article, where the operation concerns one
    old_value: str | None = None         # the value before the change
    new_value: str | None = None         # the value after it
    document: str | None = None          # the file of an attach_document or detach_document operation
    description: str | None = Field(default=None, exclude_if=lambda value: value is None)    # the description of the line a po_line_add adds
    quantity: str | None = Field(default=None, exclude_if=lambda value: value is None)       # and its quantity ("1"), in normal form
