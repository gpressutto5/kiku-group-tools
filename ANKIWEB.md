# AnkiWeb listing

Published at https://ankiweb.net/shared/info/652439886 (code `652439886`). This file holds the listing text. To publish an update, open the add-on from https://ankiweb.net/shared/addons, upload the `kiku_group_tools.ankiaddon` from the latest GitHub release, and update the tested version range if needed.

**Supported versions:** 25.02 to 26.09 (no `-` prefix, so newer versions can still install it)

**Title:** Kiku Group Tools: merge duplicates and reorder Kiku pages

**Tags:** kiku japanese duplicates merge browser

**Support page:** https://github.com/gpressutto5/kiku-group-tools/issues

**Description:**

Manage Kiku field groups from the card browser. Merge duplicate notes for the same word into one card, with each sentence, picture and audio as its own Kiku page, and change the page order of notes that are already grouped.

Usage: open Browse, select notes, right-click, and choose Kiku groups.

- Merge selected notes: merges duplicates of the same word into one card.
  - Keeps the card with the most reviews, so its schedule, review history and FSRS state stay untouched.
  - Moves the card to the original note's deck.
  - Lets you choose the page order before merging.
  - Fills the kept note's empty fields from the others, combines tags, and optionally deletes the other notes.
  - Warns you if the selected notes have different words.
- Reorder groups: changes the page order of a grouped note. Kiku shows each page's date from the same number it uses for ordering, so the dialog warns you when your order will put dates on the wrong pages.
- Each operation is a single undo step: Edit > Undo reverts it.

Requires notes using the Kiku note type, or another note type whose field names you set in the add-on's config. Developed and tested on Anki 26.9.

Source code, documentation and bug reports: https://github.com/gpressutto5/kiku-group-tools
