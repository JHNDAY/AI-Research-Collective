---
name: "readers-edition-pick"
description: "Pick and choose: add one or more single features (Map, Timeline, People or Key Terms page, In brief summaries, cross-reference links, pictures) to any existing reader's edition, whatever kind it is."
---

# Reader's Edition: Pick and Choose

Adds only the features the user picks to a reader's edition that already exists, such as a Map on a play, a Timeline on a technical text, or In brief summaries on a history. It does not run a whole customizer, and it leaves every feature the reader already has in place.

It uses **readers-edition-base**'s `customize.py`, `build.py` and template (find that skill's folder: BASE_DIR). All the features below are drawn by the base template, so any kind of reader can have any of them.

## The menu

| Feature | changes.json key | What the reader gets |
|---|---|---|
| Map | `places` | A movable, resizable Map window (offline outlines, zoom and pan); place names in the text are linked; each place lists the chapters that mention it |
| Timeline | `timeline` | A movable Timeline window of dated events; clicking one jumps to its passage |
| People / Characters / Key Terms page | `whoswho` | A page before the first unit and hover cards on names or terms |
| In brief summaries | `summaries` | A short editor's summary at the top of units or sections |
| Cross-reference links | `links` | Phrases such as "Act II", "§ 3" or "Fig. 2" become links |
| Pictures | `figures`, or `img` on who's-who entries and places | Wikimedia Commons pictures with credits |
| Ask Claude tuning | `guidance` | Extra instructions for the margin notes |

## Steps

### 1. Get the reader
- Get the reader's `reader.json`, from the artifact (it is published next to `index.html`), from the user's computer, or as an attachment. Work on a copy.
- If the reader was built with the old **readers-edition** skill and has no `reader.json`, rebuild it first with readers-edition-base using the **same key**, so notes and bookmarks still match.
- Read it and note what it already has: `kind`, `customizations`, and which of `whoswho`, `timeline`, `places`, `summaries`, `links` and `figures` are filled in.

### 2. Ask what to add
If the user didn't already name the features, ask with AskUserQuestion (multiSelect), listing the menu items that make sense for this text. Say which ones the reader already has. Adding one of those replaces it, unless the user wants it extended (step 3).

### 3. Fill in only the picked features
Write `pick-changes.json` holding **only** the picked keys. Never include empty sections.

**Merge, don't wipe.** `customize.py` replaces each section outright. If the reader already has a section the user is adding to, start from the existing contents in `reader.json` and add to them:
- `whoswho`: a reader has only one who's-who. A play already has its Characters page, and a technical reader has Key Terms. To add people, places or terms, add a **new group** (with its own `kicker`, such as PLACE or TERM) to the existing groups, and keep the existing title, page and link settings. Never replace a Characters page with a People page.
- `summaries`, `links`, `figures`: copy the existing entries and add the new ones.
- `timeline`, `places`: if they already exist, copy the existing events or items and add to them.

How to fill in each feature:
- **Map (`places`)**: `{"title": "Map", "note": "...", "items": [{"name": "Flint Castle", "aliases": ["Flint"], "lat": 53.25, "lon": -3.13, "desc": "one line on why it matters here"}]}`. Use the place names as the text spells them; for a play, look in scene settings, stage directions and speeches. Use decimal degrees for the place as it was. Leave out places you can't locate with confidence. For a region, use its centre and say "centre shown". For a quick candidate list, you can run readers-edition-historical's `history.py` on a copy to a scratch file and read only its `_for_claude.places` list (use none of its other output).
- **Timeline (`timeline`)**: `{"title": "Timeline", "intro": "...", "events": [{"date": "1399", "label": "...", "desc": "...", "ref": "ch1-s0-p5"}]}`, in date order. Use `quote` (a few exact words from the passage) instead of `ref` when needed. For a play, the dates are those of the history it stages, or of the play's own action.
- **Who's who (`whoswho`)**: groups of `{name, aliases, desc}`, as described in readers-edition-historical, play or technical.
- **Summaries**: `{"ch2": "One to three plain sentences."}`, written neutrally, without giving away the plot for fiction or drama unless the user wants that.
- **Links**: `{"Act II": "ch2", "Fig. 2": "fig-ch4-s0-p12"}`. The phrase must occur in the text.
- **Pictures**: use readers-edition-base's `scripts/wikimedia.py` as described in readers-edition-historical step 2b, look at every picture, and keep its credit.
- **Guidance**: one short paragraph, only if the new feature calls for it.

Passage ids: unit i (from 1) is `ch{i}`, its section j (from 0) is `ch{i}-s{j}`, and item k of that section is `ch{i}-s{j}-p{k}`.

### 4. Apply and rebuild
```
python3 BASE_DIR/scripts/customize.py reader.json pick-changes.json pick index.html
```
Use the run name `pick`. That keeps any guidance, styling or script from this run separate from the play, historical and technical customizers' own. Read the printed line and any CHECK lines (for example, a place the text never names, or a timeline quote not found). Fix them and run it again; re-running with the full, merged file is safe.

### 5. Check it
Open `index.html` if you can and look at the new feature only: the Map window (all places visible, zoom works, a place card lists chapters), the Timeline (clicking an event flashes its passage), or the new page and hover cards. Then confirm that what the reader already had (Characters page, speaker cards, stage directions) still works. There should be no script errors.

### 6. Republish
Republish `index.html` and `reader.json` to the **same artifact** with the same key, so the address, notes and bookmarks stay the same. Keep the capabilities `{"db": {}, "sample": {}, "user": {}, "dictation": {}}` and leave it private. If the reader lives on GitHub Pages instead, send the new `index.html` and `reader.json` and remind the user to upload both.

### 7. Tell the user
In a few lines: what was added (for example, "Map of 9 places"), where to find it (the Map button in the top bar), anything left out (places that couldn't be located), and that the text, notes and bookmarks are unchanged.

## Rules
- Never change the words of the text, and never add, remove or reorder passages.
- Never drop a feature the reader already has; merge instead.
- If the user later runs a full customizer (play, historical or technical) on the same reader, its changes file must keep the picked sections, or leave those keys out, so it doesn't overwrite them with empty ones.