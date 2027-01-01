"""The layout of the page "Teksten van de vragen" of the settings tab (aid/review/texts_section.py), on the parts of aid/review/layout.py. CSS
holds its style rules, on the style variables --ia-* only, and JS its script, which runs inside the one function of PAGE_JS; aid/review/look.py
joins both into the page. The page stands in the section "Uw regels" in the place of the rules while it is open (data-view of the panel that
holds both): the press of its row opens it, and the way back or a press on "Uw regels" in the list closes it."""
from aid.message_texts import KEYS, LANGUAGES
from aid.review.view_rules import CHOICE, LABEL

# The words of the page library's own parts, which the script of aid/review/view_settings.py writes at a press on the language.
WORDS = {f"#texts-{key}{LABEL}": f"texts_field:{key}" for key in KEYS} | {f"#texts-{key}-standard": "ai_standard" for key in KEYS}
WORDS |= {"#texts-language" + CHOICE.format(code): f"texts_language:{code}" for code in LANGUAGES} | {"#texts-language" + LABEL: "texts_language"}

_PANE = "#settings-sections :is(.tabitem, .column):has(> #texts-page)"

CSS = f"""
/* the page of the set texts: in the place of the rules while it is open */
#texts-page {{ display: none; gap: 0; max-width: 1180px; }}
#rules-compact .ia-texts-row .ia-go {{ white-space: nowrap; }}
{_PANE}[data-view="texts"] > :not(#texts-page) {{ display: none; }}
{_PANE}[data-view="texts"] > #texts-page {{ display: flex; }}
#texts-page .ia-back {{ margin-bottom: 6px; }}
#texts-page #texts-top {{ align-items: center; flex-wrap: wrap; gap: 8px 16px; margin: 4px 0 8px; }}
#texts-page #texts-language {{ flex: 0 0 auto; width: auto; }}
#texts-page #texts-note {{ flex: 1 1 260px; min-width: 0; margin: 0; }}
#texts-page #texts-note .prose p {{ font-size: 14px; line-height: 20px; }}
#texts-page #texts-body {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 440px); align-items: start; gap: 0 32px; }}
#texts-page #texts-fields {{ gap: 12px; }}
#texts-page .ia-texts-group h3 {{ margin: 14px 0 2px; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--ia-ink); }}
#texts-page #texts-fields > :first-child .ia-texts-group h3 {{ margin-top: 0; }}
#texts-page .ia-texts-group .ia-text {{ margin: 0; font-size: 13px; line-height: 18px; color: var(--ia-muted); }}
#texts-page .ia-texts-field {{ position: relative; gap: 0; }}
#texts-page .ia-texts-standard {{ position: absolute; z-index: 41; top: 0; right: 0; flex: none; justify-content: flex-end; width: auto; min-width: 0; min-height: 24px; margin: -3px 0 0; padding: 0; font-size: 13px; line-height: 24px; font-weight: 600; color: var(--ia-ring); background: none; border: 0; box-shadow: none; }}
#texts-page .ia-texts-standard:hover {{ background: none; text-decoration: underline; }}
#texts-page .ia-texts-standard:focus-visible {{ outline: 2px solid var(--ia-ring); outline-offset: 1px; }}
#texts-page #texts-example {{ position: sticky; top: 0; gap: 0; }}
#texts-page .ia-outgoing {{ padding: 12px 16px; font-size: 13px; line-height: 18px; background: var(--ia-soft); border: 1px solid var(--ia-hair); border-radius: var(--ia-radius-m); }}
#texts-page .ia-outgoing + .ia-outgoing {{ margin-top: 12px; }}
#texts-page .ia-outgoing-to {{ margin: 0; color: var(--ia-muted); }}
#texts-page .ia-outgoing-subject {{ margin: 2px 0 10px; font-size: 14px; line-height: 20px; font-weight: 600; overflow-wrap: break-word; color: var(--ia-ink); }}
#texts-page .ia-reply-text {{ font-size: 13px; line-height: 18px; white-space: pre-wrap; overflow-wrap: break-word; }}
@media (max-width: 1100px) {{
  #texts-page #texts-body {{ grid-template-columns: minmax(0, 1fr); gap: 20px 0; }}
  #texts-page #texts-example {{ position: static; }}
}}
"""

JS = """
  // "Teksten van de vragen" is a page of its own inside "Uw regels", with a way back.
  const textsView = (open) => {
    const page = document.getElementById('texts-page'), pane = page && page.parentElement;
    if (!pane || (pane.dataset.view === 'texts') === open) return;
    if (open) pane.dataset.view = 'texts'; else delete pane.dataset.view;
    for (let scroll = page.closest('.tabitem'); scroll; scroll = scroll.parentElement.closest('.tabitem')) scroll.scrollTop = 0;
    const next = open ? page.querySelector('.ia-back') : document.querySelector('[data-act="texts-open"]');
    if (next) next.focus({ preventScroll: true });
  };
  document.addEventListener('click', (event) => {
    const press = event.target instanceof Element ? event.target.closest('[data-act^="texts-"], [data-ia-go="regels"], #settings-sections > .tab-wrapper [data-tab-id="regels"]') : null;
    if (press) textsView(press.dataset.act === 'texts-open');
  }, true);
"""
