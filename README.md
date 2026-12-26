# Kiku Group Tools

An Anki add-on for managing [Kiku field groups](https://kiku.youyoumu.my.id/field-grouping.html) from the card browser. Use it to:

- merge duplicate notes for the same word into one card, with each sentence, picture and audio as its own Kiku page;
- change the page order of a note that already has groups.

## Requirements

- Anki desktop. The add-on was developed and tested on Anki 26.9.
- Notes using the Kiku note type, or another note type whose fields you configure (see [Configuration](#configuration)).

## Installation

### From AnkiWeb (recommended)

1. In Anki, open **Tools > Add-ons > Get Add-ons…**
2. Paste the code **`652439886`** and click OK.
3. Restart Anki.

The add-on's page is [ankiweb.net/shared/info/652439886](https://ankiweb.net/shared/info/652439886). Installing from AnkiWeb also gets you updates through **Tools > Add-ons > Check for Updates**.

### From a release file

1. Download `kiku_group_tools.ankiaddon` from the repository's releases, or build it yourself (see [Development](#development)).
2. In Anki, open **Tools > Add-ons > Install from file…** and choose the file.
3. Restart Anki.

### From source

Clone the repository, then symlink the clone into Anki's add-ons folder:

```bash
git clone https://github.com/gpressutto5/kiku-group-tools.git
ln -s "$PWD/kiku-group-tools" ~/Library/Application\ Support/Anki2/addons21/kiku_group_tools
```

The add-ons folder depends on your system:
- macOS: `~/Library/Application Support/Anki2/addons21`, as in the command above;
- Windows: `%APPDATA%\Anki2\addons21`;
- Linux: `~/.local/share/Anki2/addons21`.

**Tools > Add-ons > View Files** opens it. Restart Anki afterwards.

## Usage

Open **Browse**, select notes, right-click, and choose **Kiku groups**.

### Merge duplicate notes

1. Select two or more notes for the same word. Searching for the word, such as `Expression:期待`, is the easiest way to find them.
2. Right-click and choose **Kiku groups > Merge N selected notes…**
3. Review the options:

   | Option | Default | What it does |
   | --- | --- | --- |
   | **Keep card** | The card with the most reviews. Ties go to the oldest note. | This note survives, with its schedule, review history and FSRS state untouched. The other notes' contexts are merged into it. |
   | **Put it in deck** | The deck of the oldest note, usually the original deck, such as a premade one. | Moves the kept card there. |
   | **Page order** | Newest context first | Drag rows or use **Move up/Move down**. Thumbnails show each page's picture. |
   | **Fill the kept note's empty fields from the other notes** | On | Copies non-context fields, such as a missing `SelectionText`, from the other notes, oldest first. |
   | **Delete the other notes after merging** | On | Removes the duplicates once their content is merged. |

4. Click **Merge**.

A red warning appears if the selected notes have different words, so you don't merge unrelated cards by accident. All selected notes must use the same note type.

What a merge does:

- Each note's context becomes one Kiku page. Context fields are `Picture`, `Sentence`, `SentenceFurigana`, `SentenceAudio`, `SentenceTranslation` and `MiscInfo` by default.
- Notes that are already grouped keep their existing pages.
- Tags are combined, except `leech`, `marked` and `potential_leech`.
- Some contexts may have furigana while others don't. Each context without it gets its plain sentence in `SentenceFurigana`, so every page still shows a sentence and no existing furigana is discarded. This is needed because Kiku shows `SentenceFurigana` instead of `Sentence` whenever it isn't empty.

### Reorder pages

1. Select one note that has Kiku groups.
2. Right-click and choose **Kiku groups > Reorder groups…**
3. Arrange the pages and click **Save order**.

Kiku shows pages in descending group ID order, so reordering reassigns the note's existing IDs to match the new order.

Kiku also labels each page with the date its group ID encodes. Order and date come from the same number, so the dates stay in position instead of following the content. Put a 2024 page before a 2026 one and the first page shows 2026, the second 2024. The dialog warns you when your order will do this. The same applies to the page order in the merge dialog.

### Undo

Each merge or reorder is a single undo step. **Edit > Undo** in the main window reverts it completely and also restores deleted notes.

## Configuration

Open **Tools > Add-ons**, select Kiku Group Tools and click **Config**:

| Key | Default | Meaning |
| --- | --- | --- |
| `context_fields` | `Picture`, `Sentence`, `SentenceFurigana`, `SentenceAudio`, `SentenceTranslation`, `MiscInfo` | Fields that belong to one context and are grouped together. |
| `image_fields` | `Picture` | Fields whose `<img>` tags get the group ID directly instead of a wrapping span. |
| `sentence_field` | `Sentence` | Used to fill in missing furigana. |
| `furigana_field` | `SentenceFurigana` | The field Kiku shows instead of the sentence when it isn't empty. |
| `word_field` | `Expression` | Identifies the word. It's never grouped, and different words trigger the warning. |
| `special_tags` | `leech`, `marked`, `potential_leech` | Tags not copied from merged notes. |

## Development

Tests run with Anki's bundled Python. These paths are for macOS:

```bash
cd tests
PY=/Applications/Anki.app/Contents/Frameworks/Python.framework/Versions/3.13/bin/python3.13
PYTHONPATH=/Applications/Anki.app/Contents/Resources/app_packages $PY -m unittest test_core
```

The integration tests in `test_ops.py` run only when `KIKU_TEST_COLLECTION` points at a snapshot of a collection that has the Kiku note type. Each test works on a temporary copy. To get a snapshot, either:
- copy `collection.anki2` while Anki is closed, or
- extract one from a backup in your profile's `backups/` folder: unzip the `.colpkg`, then run `zstd -d collection.anki21b`.

**Never open the live collection with sqlite3 or any other program while Anki is running.** Anki keeps it in exclusive WAL mode, and a second process can corrupt it.

To build an `.ankiaddon` file:

```bash
zip kiku_group_tools.ankiaddon __init__.py core.py ops.py dialog.py config.json config.md manifest.json
```

## License

[AGPL-3.0](LICENSE), the same license as Anki.
