"""The small pieces of HTML that the redesigned settings tab shows (plan of 3 December 2026): its inline icons (ICONS) and one row
of a state (status_row), such as "Postvak: Verbonden" with its icon. It does not import the page library, so that it is tested on
its own (aid/tests/test_rows.py).

A state is never shown by colour alone: each tone of a row has its own icon beside its word, and the class tone-<tone> gives the
colour, from the style variables --ia-* of aid/review/look.py. The icons are drawn inline, 16 px wide, in the colour of the text
around them, and hidden from a screen reader, which reads the word; they name no address, so that nothing is fetched from outside
the PC. Their paths are those of the Lucide icon set (ISC licence): circle-check, triangle-alert, circle-x, clock, info,
chevron-right, chevron-left, lock, copy, search, plus, trash-2, check, refresh-cw, arrow-right, folder, mail, upload and
circle-question-mark. One is
drawn here in the form of the others: recheck, a page with a small round arrow, for a check of one case once more, where the two
arrows of refresh read a whole list again.
"""
import html

ROW_TONES = ("done", "attention", "problem", "waiting", "info")    # the tones of a status row; the first four are those of look.TONES

_SHAPES = {
    "done": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "attention": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "problem": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    "waiting": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "chevron": '<path d="m9 18 6-6-6-6"/>',
    "back": '<path d="m15 18-6-6 6-6"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "copy": ('<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>'
             '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>'),
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "trash": ('<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>'
              '<path d="M10 11v6"/><path d="M14 11v6"/>'),
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "refresh": ('<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>'
                '<path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>'),
    "recheck": ('<path d="M20 9.5V7l-5-5H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h4"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
                '<path d="M20.6 14.6A4.5 4.5 0 1 0 21.5 18"/><path d="M21.5 12v3.2h-3.2"/>'),
    "arrow": '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    "folder": ('<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13'
               'a2 2 0 0 0 2 2Z"/>'),
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
}

ICONS: dict[str, str] = {
    name: (f'<svg class="ia-icon ia-icon-{name}" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
           f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{shape}</svg>')
    for name, shape in _SHAPES.items()
}


def status_row(label: str, tone: str, word: str, detail: str = "", action: str = "") -> str:
    """One row of a state as HTML: the label (what it is about), the icon of the tone with the word (its state), the detail in
    muted text when there is one, and at the right the action when there is one. The label, the word and the detail are escaped;
    the action is HTML that the page makes itself (a button or a link). A tone outside ROW_TONES raises ValueError."""
    if tone not in ROW_TONES:
        raise ValueError(f"unknown tone of a status row: {tone!r}")
    parts = [f'<span class="ia-status-label">{html.escape(label)}</span>',
             f'<span class="ia-status-state">{ICONS[tone]}<span class="ia-status-word">{html.escape(word)}</span></span>']
    if detail:
        parts.append(f'<span class="ia-status-detail">{html.escape(detail)}</span>')
    if action:
        parts.append(f'<span class="ia-status-action">{action}</span>')
    return f'<div class="ia-status-row tone-{tone}">{"".join(parts)}</div>'
