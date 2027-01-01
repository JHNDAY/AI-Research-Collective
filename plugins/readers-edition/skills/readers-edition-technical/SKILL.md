---
name: readers-edition-technical
description: Customize a reader's edition of a technical or scientific text (stage 2), such as a paper, a textbook or popular science. Adds a Key Terms glossary with hover cards on terms in the text, an In brief summary for each part, working cross-references, redrawn or described figures and tables, garbled figure text folded away, and Ask Claude that explains simply. Runs on a reader made by readers-edition-base.
---

# Reader's Edition: Technical customizer

Stage 2 for technical and scientific texts: papers, textbooks, manuals, popular science. It takes a reader that **readers-edition-base** already built (stage 1) and customizes it. It works from the base reader's `reader.json` and never changes the author's words or moves a passage, so notes and bookmarks stay attached. Everything it adds (summaries, glossary, figures) is set apart and labelled as the edition's, not the author's.

What it adds:
- a **Key Terms** page (`#ch0`), grouped by topic, and a hover card on the first use of each term in every section. A group of the people the text cites can sit beside the terms.
- an **In brief** box at the top of each unit (and long section): one to three plain sentences on what it argues or shows
- **cross-references** that work: "§ 3", "Section 5", "Chapter IV", "Fig. 2" become links
- **figures and tables**: from a PDF with a text layer, the base reader has already found them, set tables as real tables and placed each figure after its first mention. This skill checks them and fills the gaps: a table a scan flattened, re-set as a table; a figure cropped from a scanned page; a simple diagram redrawn as an inline drawing; or, when a figure is lost, a caption saying what it showed
- **figure scraps** (formula pieces and labels that came through a scan as stray lines) folded into one closed box so they don't interrupt the reading
- Ask Claude notes that first say plainly what a passage claims, then explain its terms, symbols and experiments, and note where the field has moved on

## What you need
- **readers-edition-base** installed. This skill uses its `customize.py`, `build.py` and template; find that skill's folder (BASE_DIR) as well as this one (TECH_DIR).
- The text's base reader: its `reader.json`. If the user has only the text, run readers-edition-base first (all its steps up to and including the check), then continue here. If the user has only the published page, ask for `reader.json`, or rebuild the base reader from the text with the same `key`.

## Steps

### 1. Scan the text
```
python3 TECH_DIR/scripts/tech.py reader.json tech-changes.json
```
It reports the cross-references it linked (and any it couldn't match), the figures and tables the text mentions (case does not matter: "table 3" counts), how many passages look like figure scraps, and the candidate terms. It writes `tech-changes.json` with the links, the scraps marked `{"k": "fig"}`, styling and Ask Claude guidance filled in, an empty glossary, summaries and figures, and a `_for_claude` block listing the units with their openings, the figure mentions with passage ids, page references, defining sentences, acronyms and repeated phrases.

### 2. Fill in the glossary, summaries and figures
Edit `tech-changes.json` (a short Python script that loads, fills and saves it is easiest):
- **whoswho.groups**: the terms a non-specialist needs (usually 15 to 60), grouped by topic. `name` as the text writes it (case matters for matching); `aliases` for the plural and other forms the text uses; `desc` one or two plain sentences, in the sense the text uses the term, noting where today's meaning differs. Check that each name actually occurs in the text. A group of people cited, with `"kicker": "PERSON"`, helps when the text argues with named thinkers.
- **summaries**: `{"ch3": "..."}` for each unit, and `{"ch3-s1": "..."}` for the titled sections of a long unit. Say what the part argues or shows, plainly, without judging it. Don't give away a result the author builds up to if the text is written that way.
- **figures**: `tech-changes.json` already holds the figures and tables the base reader found in a PDF (with `src` pictures and `table`s), keyed by passage. Check them against the PDF: keep them, fix a caption, or delete one that is wrong. Add figures only for what is missing, keyed by the passage the figure follows (usually where the text first mentions it). Each is `{"label": "Fig. 2 (redrawn).", "caption": "..."}` plus one of:
  - `"table": {"head": [...], "rows": [[...]], "row_heads": true}` for a table the extraction flattened into a run of words. Read the flattened text carefully and re-set only what it clearly says.
  - `"svg": "<svg ...>"` for a simple diagram you can draw faithfully from the text: axes, curves, boxes, arrows, a few labels. Use `currentColor` for lines and text so it works in dark mode; keep it under about 420 px wide.
  - `"src"`: a picture of the original figure, best of all when the source is a PDF or scan. Get the page images (`pdfimages -j FILE.pdf pages/p` for a scan, or `pdftoppm -r 150 -jpeg FILE.pdf pages/p` for a text PDF), look at them to find each figure (a contact sheet of thumbnails is quickest), crop it with Python's PIL, and save it as `figs/NAME.jpg` beside `reader.json`. Give `"src": "figs/NAME.jpg"` and an `"alt"` saying what it shows. The build embeds it, so the page stays one file; readers can click it to see it full size. Formulas and diagrams that came through as garbled text are worth cropping too.
  - nothing, for a figure that is lost and too complex to redraw: the caption says what it showed.
  - a picture from Wikimedia Commons, for a book that names an instrument, a molecule, an organism or a scientist but has no picture of it: fetch it with `BASE_DIR/scripts/wikimedia.py` (see the historical customizer's step 2b) and end the caption with its credit. Glossary entries take `"img"` and `"credit"` too.
  Always say in the caption where a picture comes from (edition and page), or that it is redrawn, re-set or described for this edition. Prefer the original figure to a redrawing. Never invent data, values or labels the text doesn't give. Several figures after one passage go in a list; the second is `fig-<passage id>-2`.
- **links**: check the cross-references found; remove any pointing to the wrong place. Link figure mentions to the figures you added: `"Fig. 2": "fig-ch5-s0-p4"`. Vague references ("the previous chapter") stay as they are. Page references ("p. 448") can't be linked.
- **items**: the figure scraps are marked `{"k": "fig"}`. Look at the list and delete any entry that is real text. `figtext_label` renames the box (for example "Formulas from the scan (garbled)").
- Optional **titles**, for example to repair an OCR'd title ("The Kingdom andthe Darkness").
- Delete the `_for_claude` block.

### 3. Apply and rebuild
```
python3 BASE_DIR/scripts/customize.py reader.json tech-changes.json technical index.html
```
It prints what it applied and how many term mentions it found. Re-running with a corrected file replaces the earlier technical changes.

### 4. Check it
Open `index.html` if you can: the Key Terms page (`#ch0`), a unit with its In brief box, a hover card on a term, each figure (drawings legible, nothing clipped, captions say what they are), each table (rows line up, merged cells span, nothing runs off the side), a folded scrap box, and a cross-reference link (it should open the target; a figure link scrolls to the figure and flashes it). There should be no script errors.

### 5. Republish
Republish `index.html` and `reader.json` to the same artifact as the base reader, so the address, notes and bookmark stay the same. Keep the capabilities `{"db": {}, "sample": {}, "user": {}, "dictation": {}}`. Leave it private; copyrighted books in particular must stay private.

### 6. Tell the user
In a few lines: Key Terms is first in the contents and terms in the text show their meaning on hover or tap, each part opens with an In brief summary, cross-references and figure mentions are links, which figures were re-set, redrawn or only described, and that Ask Claude now explains passages plainly. Mention anything the scan lost that you could not recover (for example, a missing heading or formula).

## Limits
- Equations are not typeset; formulas stay as the extraction gave them, and Ask Claude can explain them.
- Footnotes are set apart by the base reader when it can tell them from the text; they are not numbered or linked to their markers.
- Figures and tables are found automatically only in a PDF with a text layer (and `pdfplumber` installed). In a scanned PDF they are cropped by hand, as in step 2. Ask the user for the PDF or EPUB when only an OCR'd text was given.
- Tables are read from the lines the PDF draws; a table with merged cells other than in its first column may need checking. A table set sideways stays a picture.
- Front matter (author affiliations) and reference lists are left out of the term scan and the figure-scrap check. A numbered reference list becomes one entry per reference.
