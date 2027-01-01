---
name: readers-edition-historical
description: Customize a reader's edition of a historical text (stage 2), such as a speech, letters, a history or a biography. Adds a People page with hover cards on names in the text, a timeline that jumps to passages, a built-in map of the places, and Ask Claude tuned for history. Runs on a reader made by readers-edition-base.
---

# Reader's Edition: Historical customizer

Stage 2 for historical texts. It takes a reader that **readers-edition-base** already built (stage 1) and customizes it for history: speeches, letters, documents, histories, biographies. It works from the base reader's `reader.json` and never changes the words or moves a passage, so notes and bookmarks a reader already made stay attached.

What it adds:
- a **People in the Text** page (`#ch0`), grouped sensibly, and a hover card on the first mention of each person in every section. Groups can also hold terms, laws or events, with their own label on the card (TERM, LAW...).
- a **Timeline** window: the dated events the text relies on, in order; clicking one jumps to its passage, and the events of the chapter being read are highlighted. The Timeline and the Map each open in their own window, which the reader can move (drag the title bar) and resize (drag the corner) so it doesn't cover the text; both can be open at once, and they reopen where the reader left them.
- a **Map** window: the places that matter, drawn into the page from bundled country and US state outlines (no map service, works offline), with zoom and pan. Clicking a place shows what it is and links to every chapter that mentions it; place names in the text are linked too.
- **pictures** from Wikimedia Commons: portraits beside the main people on the People page and in their hover cards, and pictures of places, documents or events shown in the text, each with its credit and licence
- Ask Claude notes that explain people, events and terms, give the context of the time, and say how historians have read the passage since

## What you need
- **readers-edition-base** installed. This skill uses its `customize.py`, `build.py`, template and map data; find that skill's folder (BASE_DIR) as well as this one (HIST_DIR).
- The text's base reader: its `reader.json`. If the user has only the text, run readers-edition-base first (all its steps up to and including the check), then continue here. If the user has only the published page, ask for `reader.json`, or rebuild the base reader from the text with the same `key`.

## Steps

### 1. Scan the text
```
python3 HIST_DIR/scripts/history.py reader.json history-changes.json
```
It reports the most mentioned names and places and how many dated passages it found. It writes `history-changes.json` with styling and Ask Claude guidance filled in, an empty who's who, timeline and map, and a `_for_claude` block listing the candidate people, places and dated sentences, each with its passage id.

The candidate lists are rough (capitalised words); use them as reminders, together with your own reading and knowledge of the text. Read the text itself where the lists leave you unsure.

### 2. Fill in people, timeline and places
Edit `history-changes.json` (writing a short Python script that loads, fills and saves it is easiest for long lists):
- **whoswho.groups**: the people who matter (usually 10 to 60), grouped as suits the text (family, allies, opponents, officials, the framers...). `name` as the text most often writes it; `aliases` for the other forms the text uses, including the possessive (Douglas's) and a surname alone only when it is unambiguous here. `desc` is one line: who they were, with life dates when known, and their part in this text. Add a group of terms with `"kicker": "TERM"` when the text leans on laws, cases or parties a reader may not know. Change `title` if the text is mostly about something other than people.
- **timeline.events**: the dated events the text relies on, in date order (usually 10 to 40). `date` as it should show (1784, Oct 1859, Feb 27, 1860), `label` a few words, `desc` one optional sentence, and `ref` (a passage id from the dates list) or `quote` (a few exact words from the passage, for events named without a year nearby). For a biography, include the subject's life events as well as public ones.
- **places.items**: the places that matter (usually 5 to 30), each with `lat` and `lon` in decimal degrees for the place as it was, `aliases` for other spellings in the text, and `desc` on why it matters here. Leave out places you can't locate with confidence. For a region or state, use its centre and say "centre shown" in `desc`. The map fits itself to the places, so one far-off place (Haiti, London) widens the view; that is fine when the text needs it.
- Optional **titles** for units or sections when the base reader only has numbers or split parts ("Part 2"), as `{"ch2": "The Framers on Slavery"}`.
- Delete the `_for_claude` block.

### 2b. Add pictures from Wikimedia Commons (optional, needs network access)
Portraits and period pictures make a historical reader much richer. List what you want in `wanted.json`, best first, for the main people (usually 3 to 12) and a few key places or events:
```
[{"name": "Stephen A. Douglas", "wiki": "Stephen A. Douglas"},
 {"name": "John Brown", "wiki": "John Brown (abolitionist)"},
 {"name": "Harpers Ferry raid", "search": "Harpers Ferry raid 1859 engraving"}]
```
`wiki` takes the lead picture of that English Wikipedia article (the surest way); `search` searches Commons; `file` names one exact Commons file. Then:
```
python3 BASE_DIR/scripts/wikimedia.py wanted.json pictures.json
```
It saves each picture as a small JPEG in `figs/` beside `reader.json`, keeps only pictures whose licence allows reuse (public domain, CC0, CC BY, CC BY-SA), and lists them in `pictures.json` with `src` and `credit`. **Look at every picture** before using it: a search can find the wrong person or a modern photo. Then, in `history-changes.json`:
- on a who's-who entry or a place, add `"img": "figs/wm-....jpg"` and `"credit": "..."` (copied from `pictures.json`). The picture shows on the People page, with its credit, and in the hover card.
- for a picture of an event, document or place shown in the text, add a figure after the passage it belongs to: `"figures": {"ch2-s0-p5": {"label": "", "caption": "The raid on Harpers Ferry, from Harper's Weekly, 1859. Picture: ...credit...", "src": "figs/wm-....jpg", "alt": "..."}}`. The caption must end with the credit.
The pictures are embedded in the page, so it stays one file. If the network blocks Wikipedia or Wikimedia, say so in one line and carry on without pictures; the user can allow en.wikipedia.org, commons.wikimedia.org and upload.wikimedia.org.

### 3. Apply and rebuild
```
python3 BASE_DIR/scripts/customize.py reader.json history-changes.json historical index.html
```
It prints how many name and place mentions it linked, and a CHECK line for any timeline event whose quote it could not find or any place the text never names (quotes match regardless of case, curly quotes and dash style). Fix those and run it again; re-running replaces the earlier historical changes.

### 4. Check it
Open `index.html` if you can: the People page (`#ch0`), a chapter with names underlined with a dotted line (hover shows the card), the Timeline window (click an event: the passage should flash; drag and resize the window), and the Map window (all places visible, labels readable, zoom works, a place card lists chapters). There should be no script errors. If labels crowd together, that is expected for close places; zoom separates them.

### 5. Republish
Republish `index.html` and `reader.json` to the same artifact as the base reader, so the address, notes and bookmark stay the same. Keep the capabilities `{"db": {}, "sample": {}, "user": {}, "dictation": {}}`. Leave it private, as with the base reader; copyrighted books in particular must stay private.

### 6. Tell the user
In a few lines: the People page is first in the contents, names in the text show who they are on hover or tap, the Timeline and Map buttons each open a window that can be moved and resized (× or Esc closes it), Ask Claude now gives historical context, and which pictures were added. Mention anything left out, such as places you couldn't locate.

## Limits
- The map has country outlines worldwide and US state lines; it has no rivers, cities or old borders. Points are where you place them.
- Only the first mention of a name in each section is linked, to keep the page calm.
- Pictures come only from Wikimedia Commons, and only with a reuse licence; their credit is always shown. Period maps can be added as figures but are not drawn onto the built-in map.
