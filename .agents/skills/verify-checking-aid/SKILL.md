---
name: verify-checking-aid
description: Verify the Checking aid for BEP through its buyer page and runner. Use after changes to Bestanden, Beoordelen, confirmation reading, price comparison, or document highlights.
---

# Verify the checking aid

From the repository root, run `python -B -m aid.tests.verify_buyer_page`. See [the verification instructions](../../../README.md#verify-the-buyer-workflow) for dependencies, Chromium, and live readers.

The command starts a temporary demo and exercises these user paths.

- **Bestanden.** Submit `MU07_conf.pdf` and check that it moves from queued to a case for PO 250107.
- **Beoordelen.** Check the single price difference on line 1, the highlights on both documents, and the keyboard controls. The runner must record a call to the reader and compare the purchased and confirmed prices without leaving other fields unchecked.

Use the recorded fixture for routine verification. When the user requests a live check, use a configured service on the same made-up file. Report the browser, reader mode, and observed result. A recorded run verifies the upload and comparison path with a fixed answer.
