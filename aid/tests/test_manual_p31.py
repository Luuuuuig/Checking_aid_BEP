"""The manual and the README on package P31 (Task 11 of its plan, design of 7 December 2026): what the manual says of each setting, of what the buyer
sees, of the step files and the record of a searchable copy, of a folder version that downloads nothing, and of the limits of a scan holds what the
code holds, in the words the page uses. The rows of section 3.2 and the table of reasons of section 2.4 have tests of their own in test_settings.py,
test_cut_off.py and test_scan_nets.py; these hold the rest. No test calls an AI service or the network."""
from types import SimpleNamespace

from aid import pipeline
from aid.readers import ocr_text
from aid.readers import supplier_llm
from aid.review import rail
from aid.review.i18n import STRINGS
from aid.tests.conftest import REPO_ROOT
from aid.tests.test_hand_tab import manual_sections

SETTINGS_OF_P31 = ("scan_reading", "pack_size_conversion", "follow_up_messages", "combined_lines", "templates_after_service_failure",
                   "reread_missing_lines", "body_as_confirmation", "proven_by_amounts", "stuck_files_to_review")
DASHES = {chr(8212), chr(8211)}


def whole(name: str = "MANUAL.md") -> str:
    return (REPO_ROOT / "aid" / name).read_text(encoding="utf-8")


def test_the_manual_and_the_readme_name_the_nine_settings_of_p31_and_hold_no_dash():
    """Each of the nine settings has a row in the table of section 3.2 (default false, and true for scan_reading), is named among the settings the
    settings tab neither writes nor shows, and is named in the README's part on P31; the three documents hold no em dash and no en dash."""
    manual, readme = whole(), whole("README.md")
    sections = manual_sections()
    rows = [line for line in sections["3.2"].splitlines() if line.startswith("| `")]
    for name in SETTINGS_OF_P31:
        [row] = [line for line in rows if line.startswith(f"| `{name}` |")]
        assert row.split("|")[2].strip() == ("`true`" if name == "scan_reading" else "`false`"), name
        assert f"`{name}`" in readme.split("### Package P31")[1].split("## The AI service")[0], name
    assert "The nine settings of package P31" in sections["3.2"]
    for name in ("MANUAL.md", "README.md", "../docs/Thesis_Attention_Points.md"):
        if name.startswith("../") and not (REPO_ROOT / "aid" / name).is_file():
            continue                                 # the aid's own repository holds no docs folder
        assert not DASHES & set(whole(name)), name


def test_the_manual_names_every_step_file_of_p31_and_the_record_of_a_copy_in_3_1_and_3_6():
    """Section 3.1 (the case folder) and section 3.6 (the logs and the audit record) name each step file that package P31 adds, by the name the
    pipeline writes it under, the step of the audit record it is also, the record that stands beside a searchable copy and the file of the
    messages that are followed up."""
    sections = manual_sections()
    steps = (pipeline.SCAN_CUT_STEP, pipeline.SCAN_DARK_STEP, pipeline.SCAN_TOTAL_STEP, pipeline.SCAN_UPRIGHT_STEP, pipeline.PACK_SIZE_STEP,
             pipeline.COMBINED_STEP, pipeline.AMOUNTS_STEP, pipeline.COMPLETENESS_STEP, pipeline.TEMPLATE_AFTER_FAILURE_STEP)
    for step in steps:
        assert step in sections["3.1"] and step in sections["3.6"], step
    for audit_name in ("cut_off", "read_badly", "total_disagrees", "not_upright", "pack_size", "combined", "amounts", "completeness",
                       "template_after_failure"):
        assert f"`{audit_name}`" in sections["3.6"], audit_name
    assert ocr_text.OcrRecord.model_fields.keys() >= {"original", "sha256", "lines", "pages"}
    assert "searchable.ocr.json" in sections["3.1"] and "searchable.ocr.json" in sections["3.6"] and ".searchable.pdf" in sections["3.1"]
    assert "follow_up.jsonl" in sections["3.1"] and "follow_up.jsonl" in sections["3.6"]


def test_the_manual_says_that_rule_g01_never_takes_a_case_the_buyer_placed():
    """The row of the guessed order in the table of section 2.4 names rule G01 and says that a document the buyer placed on an order himself is
    never given the reason, which the pipeline's rule is true to; the row of the list that could not be read names L01; the Dutch guide says the
    same of the guess."""
    sections = manual_sections()
    [row] = [line for line in sections["2.4"].splitlines() if line.startswith(f"| {pipeline.GUESSED_PO} |")]
    assert "The rule is G01 in the audit record" in row and pipeline.GUESSED_RULE == "G01" and "never given this reason" in row
    assert pipeline.PLACED_BY_BUYER == "buyer" and "Als bevestiging bij deze inkooporder openen" in row
    assert not pipeline._guessed(SimpleNamespace(po_found_by=pipeline.PLACED_BY_BUYER))
    assert pipeline._guessed(SimpleNamespace(po_found_by="items")) and not pipeline._guessed(SimpleNamespace(po_found_by=None))
    [unread] = [line for line in sections["2.4"].splitlines() if line.startswith(f"| {pipeline.UNREAD_LIST} |")]
    assert pipeline.UNREAD_RULE == "L01" and "rule L01" in unread
    assert "dan krijgt de zaak deze melding niet" in sections["7"]


def test_the_manual_names_the_six_whole_case_rules_of_the_pipeline_in_the_table_of_reasons():
    """Each of the whole-case rules that a scan or a reading brings (I01, C01, C02, C03, C04) is named by its code in the table of reasons of
    section 2.4, next to G01 and L01."""
    table = manual_sections()["2.4"]
    for rule in (pipeline.INCOMPLETE_RULE, pipeline.SCAN_CUT_RULE, pipeline.SCAN_DARK_RULE, pipeline.SCAN_TOTAL_RULE, pipeline.SCAN_UPRIGHT_RULE,
                 pipeline.GUESSED_RULE, pipeline.UNREAD_RULE):
        assert f"rule {rule}" in table or f"The rule is {rule}" in table, rule


def test_the_sentences_the_page_says_beside_a_row_are_quoted_in_the_manual_in_the_words_of_the_page():
    """Section 2.2 quotes what the page says of a value from a scan, of a refused value with its two readings, of a converted pack line, of two
    order lines confirmed as one and of a price proven by its line total, as i18n.py says it in Dutch; section 7 has the same in the buyer's guide;
    the English forms are the ones the page gives."""
    sections = manual_sections()
    nl, en = STRINGS["nl"], STRINGS["en"]
    said = {
        nl["scan:read"]: 1, nl["scan:refused"]: 1, nl["scan:unproven"]: 1,
        nl["scan:both"].format(ocr="20657", read="20457"): 1, en["scan:both"].format(ocr="20657", read="20457"): 1,
        nl["scan:unsure"].format(confidence=62): 1,
        nl["pack:converted"].format(printed="4 doos", count=25, quantity="100", unit="st", line=3, pack="1 BOX = 25 PCS"): 1,
        nl["pack:left"].format(pack="1 BOX = 25 PCS", reason="", line=3).split(":")[0]: 1,
        nl["pair:combined"].format(lines="1 en 2"): 1, en["pair:combined"].format(lines="1 and 2"): 1,
        nl["total:proven"].format(amount="167,40"): 1,
    }
    for sentence in said:
        assert sentence in sections["2.2"], sentence
    for sentence in (nl["scan:read"], nl["scan:both"].format(ocr="20657", read="20457"),
                     nl["pack:converted"].format(printed="4 doos", count=25, quantity="100", unit="st", line=3, pack="1 BOX = 25 PCS"),
                     nl["pair:combined"].format(lines="1 en 2"), nl["total:proven"].format(amount="167,40")):
        assert sentence in sections["7"], sentence
    for key in ("reason:scan cut off: lines below the edge are not on it", "reason:scan read badly: most lines of a page are below the confidence threshold",
                "reason:scan lines do not add up to the printed total", "reason:scan cannot be turned upright"):
        assert min(nl[key].split(":")[0], nl[key].split(". ")[0], key=len) in sections["7"], key


def test_a_document_left_to_the_buyer_is_described_with_its_likely_order_and_the_press_that_places_it():
    """Section 2.2 says that a document the aid could not place has its likely order beside it, the field and the press by their words on the page,
    and that the frame is left out when no order is likely; the Dutch guide says the same."""
    sections = manual_sections()
    for words in (STRINGS["nl"]["place_choice"], STRINGS["nl"]["place_go"]):
        assert words in sections["2.2"] and words in sections["7"], words
    assert "that no order is likely for" in sections["2.2"] and "the order that is likely first" in sections["2.2"]


def test_the_manual_says_a_folder_version_downloads_nothing_at_the_first_read_of_a_scan():
    """Section 3.16 names the two packages of the text recognition, which the requirements pin, and says that their models come inside the package
    and nothing is downloaded: the test that holds it, test_the_engine_is_made_once_and_nothing_is_downloaded, exists."""
    section = manual_sections()["3.16"]
    requirements = whole("requirements.txt")
    for package in ("rapidocr", "onnxruntime"):
        assert f"`{package}`" in section and f"\n{package}==" in requirements, package
    assert "nothing is fetched" in section and "test_the_engine_is_made_once_and_nothing_is_downloaded" in section
    assert "def test_the_engine_is_made_once_and_nothing_is_downloaded" in (REPO_ROOT / "aid" / "tests" / "test_ocr_text.py").read_text(encoding="utf-8")


def test_the_limits_of_a_scan_are_in_one_place_with_the_figures_of_the_code():
    """Section 4.11 holds handwriting, the photo that cannot be turned upright (C04), the total with a charge the document does not name (C03), the
    page cropped close (C01) and the quality figures, which are the code's own: a confidence of 0.90, 200 dpi for the recognition, 150 dpi for the
    pictures sent, a second look at 400 dpi of at most 40 lines, a slant of 15 degrees."""
    limits = manual_sections()["4.11"]
    assert limits.startswith("### 4.11 Known limitations of scans")
    assert ocr_text.MIN_CONFIDENCE == 0.90 and ocr_text.DPI == 200 and ocr_text.MAX_SLANT == 15.0
    assert supplier_llm.LOOK_DPI == 400 and supplier_llm.SECOND_LOOKS == 40 and supplier_llm.PICTURE_DPI == 150
    for words in ("**Handwriting is not read.**", "rule C04", "rule C03", "rule C01", "rule C02", "0.90", "200 dpi", "400 dpi", "150 dpi",
                  "at most 40 lines", "15 degrees", "Copilot", "A total that includes a charge the document does not name holds a correct scan back"):
        assert words in limits, words
    assert "section 4.11" in whole("README.md") and "section 4.11" in manual_sections()["2.2"]


def test_the_manual_and_the_readme_quote_the_page_as_it_stands():
    """The words of the page that the joined page gave another form stand in the manual in that form, in the chapter that tells of them, and a text
    that the page keeps out of sight for the page library is quoted nowhere, since the buyer would look for it in vain. The README counts the tabs
    and the sections that there are."""
    nl, sections, both = STRINGS["nl"], manual_sections(), whole() + whole("README.md")
    seen = {"message_not_sent": ("2.2", "3.14", "5", "7"), "fold_title": ("2.2", "7"), "extra:scan_reading:short": ("4.3",), "ai_write": ("3.15",),
            "ended_list": ("2.6", "4.3"), "files_intro_pictures": ("2.7",), "other_remove_line": ("2.6",), "todo:closed_changes": ("2.2",),
            "todo:closed_attach": ("2.2",), "exactview:lead:articles:1": ("3.17",)}
    for key, places in seen.items():
        for place in places:
            assert nl[key] in sections[place], (key, place)
    assert nl["closing_does"].format(what=f"{nl['closing_short_writes_one']}, {nl['closing_short_approval']}") in sections["2.2"]
    for key in ("banner", "hand_left", "hand_left_go", "hand_put_back", "hand_reopen", "exact_articles_intro"):
        words = nl[key].split("{")[0].rstrip()
        assert f'"{words}' + ("" if "{" in nl[key] else '"') not in both, key
    for gone in ('"Bron"', "Een bericht is niet verzonden; de zaak", ': tabblad In Exact invoeren."', "one block for each order"):
        assert gone not in both, gone
    assert "with the six tabs" in whole("README.md") and len(rail.SECTIONS) == 7 and "holds seven sections" in whole("README.md")
