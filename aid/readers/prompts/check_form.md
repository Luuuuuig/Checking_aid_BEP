<!-- check_form v3 -->
Below is a check of a supplier's order confirmation against a purchase order, in the checker's own words. A program now applies the buyer's tolerances to it and needs the result as data. Put the result of the check into the form of the schema. Keep every result of the check as it is: do not check again and do not change a value. The confirmation is attached, so that you can copy the printed texts from it.

- One entry in `lines` for each line of the order, with `po_line` copied exactly as shown in the order's `Line` column and `status` "confirmed" or "missing".
- `quantity`: what the supplier confirms, in the unit of the order line.
- `unit_price`: the net price the supplier confirms, for the number of units that the order's price is for (`Price per`). Convert from the printed price to the order line's `Price per` before rounding, keeping full precision until after converting.
- `delivery_date`: the delivery date the supplier confirms for the line. When the confirmation states a week or a date range, keep `delivery_date.value` as an ISO week ("2027-W05") or date range ("2027-02-03/2027-02-05") rather than picking a single day inside it.
- `line_total`: the net amount of the line, when the confirmation prints one.
- `confirmation_text`: the line of the confirmation you read this from, copied as printed, and its `page`. `item_code` and `description`: as that line prints them; of two codes, the buyer's own.
- One more entry for each line of the confirmation that answers no line of the order, with `po_line` null and `status` "extra".

Each value has two parts. `value`: a number ("1042.50"), a date ("2027-02-03"), a week ("2027-W05") or a range of dates ("2027-02-03/2027-02-05"). `printed`: the text on the confirmation that you read it from, copied exactly; for a value you worked out, the printed number you started from. Give null for both when the confirmation does not state the value.

So that the program can redo your sum for the price: `discount_pct`, the discount in percent that the line prints; `printed_price_per`, the number of units the confirmation's printed price is for, read from the confirmation line, its price column header or a note (never copy the purchase order's `Price per`), null when the confirmation prints the price for one unit; `pieces_per_unit`, how many of the order's units one unit of the supplier holds, when it counts in boxes or packs; `price_from_total`, true when the confirmation prints no unit price and you worked the price out of the line total, which is then the printed text of `unit_price`. Give null where one does not apply.

When the supplier combines several order lines into one line, give each order line its own quantity. When it splits one order line, give one entry for each part. Say in `note`, in one sentence, what you paired by meaning, converted or worked out.

Give what the supplier confirms, as the check found it, also where it differs from the order. Set `unsure` to true only when the check cannot tell which line of the confirmation answers the order line, or says nothing about the line: the buyer then looks at the whole line. Another doubt of the check is no reason for `unsure`, for example about a wording, a remark of the supplier, or a week in place of a day: give the values as the confirmation states them, and say the doubt in `note`.
