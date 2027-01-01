---
name: readers-edition-base
description: Turn any long document (novel, play, history, report, manual) into a reader's edition, a navigable HTML page with outline drill-down, bookmarks, focus mode, Ask Claude margin notes and annotations. Stage 1 base reader; customizing skills can refine it. Use when asked for a reader's edition.
---

# Reader's Edition (base reader)

Builds a private, interactive "reader's edition" of any long document from a text file the user supplies: a novel, a play, a historical text, a report or a manual. This is **stage 1**, the base reader. It knows nothing special about any one kind of document. A **customizing skill** (stage 2, for example a Play, Historical or Technical customizer) can later take the finished reader and add what that kind of document needs, using the `reader.json` this skill saves.

The reader has:
- a contents page with a card per top-level unit and reading times
- an overview of each unit (opening text, epigraphs, a card per section). The units are named after the document's own outline: Volumes and Chapters, Acts and Scenes, Chapters and Sections, and so on
- one section per view, with a breadcrumb, Previous/Next links and ← → keys
- a sidebar of units and sections
- **Ask Claude** on any selected passage; answers can be kept as margin notes
- **Annotate** for the reader's own notes
- **How to use this reader** (in the sidebar and on the contents page) opens the directions in a movable, resizable window. All windows left open (Characters, Timeline, Map, My phrases, directions) come back in the same places next time in that browser, with separate arrangements for narrow and wide pages
- **Speak** in the Ask Claude and My note pop-ups: the reader talks and the words appear in the box, to correct before sending. It uses the `dictation` capability, which works in Chrome, Edge and the Claude desktop app's main window; elsewhere the button stays hidden
- **Key phrase** saves the selected words to the reader's **Phrase Reference** page (My phrases) and keeps a copy in this reader. The keyword box is filled in with the document's title; the reader can change it before pressing Enter. The source is the full title, author and year followed by the description (`about`). **My phrases** in the top bar lists them alphabetically with a find box; **Copy all for Claude's memory** copies a request to paste into a Claude chat, because the page can't write to Claude's memory itself. Each reader keeps its own list. A phrase can run over several paragraphs, and verse keeps its line breaks. For plays, readers-edition-play also records the speaker, act and scene, and the names in an exchange (it sets `window.READER_PHRASES = {speakers: true}` through its `js`)
- **My phrases** button in the top bar: lists the phrases saved from this document, with a find box; choosing one goes to its passage. **All my phrases** at the bottom opens the whole phrase book. With words selected the button turns gold, reads **+ My phrases**, and saves them in one press. Saving shows only a short message; the phrase book never pops up unless a phrase could not be handed over. The list and the phrase book are windows: drag the title bar to move one, an edge or the corner to size it, double-click the title bar to put it back. The pop-up at a passage has a bar at the top to drag it by, too
- a bookmark (Mark / Return), text size and dark mode
- a **Spacing** button (Tightest, Closer, Normal, Wider) that sets the line spacing in the text and the pop-ups; the line being read stays in place, and the choice is remembered in that browser. In CSS a customizer adds, use `var(--lh)` for line height and multiply paragraph gaps by `var(--pg)` so they follow it
- **Focus**, a distraction-free mode that hides everything but the text (F key toggles, Esc leaves)
- text set the way the document sets it: verse and speeches keep their line breaks, recurring name labels (speaker names, interviewers) are shown as small-caps labels, lists and code blocks are kept
- a **Feedback** link (top bar and footer) that opens a feedback page; each submission becomes a row in the skill owner's Google Sheet

Notes and bookmarks are saved privately to the reader's Claude account, or to the browser when that isn't available.

Files in this skill:
- `scripts/extract.py`: PDF, EPUB, Word or HTML → plain text for parse.py, and the file's own pictures, figures and tables
- `scripts/wikimedia.py`: fetches freely licensed pictures from Wikimedia Commons, with their credits, for a customizer
- `scripts/parse.py`: text file → `structure.json` (the outline and every paragraph, quote, line-based passage, label, list item and code block), and prints an outline to check
- `scripts/build.py`: `structure.json` + `meta.json` + template → `index.html`, plus `reader.json` beside it (the structure and meta together, for customizing skills). It also rebuilds a page from a saved `reader.json`
- `scripts/customize.py`: applies a customizing skill's changes to `reader.json` and rebuilds the page (see "For customizing skills")
- `assets/template.html`: the page itself, with all features
- `assets/feedback.html`: the feedback form the Feedback link opens (hosted once, outside Claude)
- `assets/feedback-apps-script.gs`: the Google Apps Script that writes each submission to a Google Sheet

Feedback page: https://jhnday.github.io/AI-Research-Collective/readers-feedback.html

The line above is the web address of the hosted `feedback.html`, the same for every document. While it is still the placeholder, build without a Feedback link and mention in one line that feedback isn't set up yet (see "Setting up feedback" at the end). Never make up an address.

Find this skill's folder (the folder holding this SKILL.md) and run the scripts from there with `python3`. They need only the Python standard library.

## Steps

### 1. Get the text
- Use the file the user attached. For a PDF, EPUB, Word (.docx) or HTML file, turn it into text with this skill's extractor:
  ```
  python3 SKILL_DIR/scripts/extract.py INPUT.pdf DOC.txt
  ```
  EPUB, Word and HTML headings become Markdown headings, so they are used as the outline. For a PDF it removes running heads, footers, page numbers and "Downloaded from…" lines, and keeps side-by-side text such as Q:/A: exchanges on one line. PDFs need the `pdftotext` program or the `pypdf` package; if neither is available and can't be installed, use the matching skill or tool to get plain text, keeping the line breaks. A scanned PDF with no text layer needs OCR first (the extractor says so).
  EPUB, Word and HTML files keep their own pictures: each one is saved in `figs/` (icons, decorations and the cover are left out; big ones are made smaller), listed in `DOC.figures.json` with its caption (from `<figcaption>` or Word's Caption style) or its alt text, and parse.py puts it back after the paragraph it followed. A labelled one ("Figure 3. ...") also gets links from its mentions.
  When `pdfplumber` is installed (`pip install pdfplumber`), a PDF is also read by its fonts: headings come from the type sizes and styles the document repeats (the title from the PDF's own title), paragraphs from spacing and indents, note numbers become superscripts (²⁰⁸, also Na⁺), and "Box 3" panels become their own units. This is used unless the plain text already has numbered headings (1, 2, 3 or I, II, III). It also finds every **figure and table**: each figure is saved as a picture in `figs/` (the embedded image, or the area above its caption), each table is read cell by cell into a real table (with its notes, and continued across pages), and a table printed sideways is saved as a picture. They are listed in `DOC.figures.json` beside the text, with their labels, titles and captions, and their stray text is removed from the running text. parse.py then places each one after the first passage that mentions it ("Fig. 2", "Table 1") and links those mentions to it; build.py embeds the pictures in the page. Readers can click a picture to enlarge it.
- Plain text, Markdown and reStructuredText all work. Markdown and reStructuredText headings are used as the outline, and their inline markup is tidied away.
- If the text is copyrighted, build it only as a private page for the user's own reading. Never make it public, and say so if they ask to publish it widely.
- Copy the file into a working folder; don't edit the original.

### 2. Parse it and check the outline
```
python3 SKILL_DIR/scripts/parse.py DOC.txt structure.json
```
The first printed line names the outline it found, for example `Outline: Acts → Scenes` or `Outline: Chapters`. Read it, the outline and the NOTE lines, then fix what is wrong by re-running with options:
- **How the outline is found.** The page has two levels: top units and their sections. Deeper headings become subheadings. In order of preference the parser uses Markdown (`#`, `##`) or reStructuredText (underlined) headings; word markers with a number, where Volume, Book, Part and Act sit above Chapter, Scene, Letter, Section, Article, Canto, Stave, Lecture, Lesson and Essay; then numbered headings that run in sequence (`3 Results`, `3.2 Method`, `1. The Imitation Game.`, `IV Microscopic Cybernetics`). A contents list at the front (headings with almost no text between them, or titles that appear again later) is skipped. A short numbered paper gets Sections rather than Chapters. Standalone `Introduction`, `Prologue`, `Epilogue`, `Conclusion`, `Afterword`, `Appendix` and similar join the top level. A heading used once at the very start is taken as the document's title, and the text after it becomes an Introduction. If nothing is found, short title-case lines become sections, and a text with no headings at all is split into parts of about 2,500 words.
- **Wrong top units or sections.** Pass `--chapter-regex` for the top level and `--section-regex` for sections. Group 1 is the number and group 2 the optional title on the same line. Example for "1. The Mill": `--chapter-regex '^(\d{1,2})\.\s+([A-Z].{0,80})$'`. Use `(?i)` to ignore case.
- **Reference lists.** A unit called References, Bibliography or the like whose entries are numbered (1., 2., … or [1], [2], …) is rejoined and split into one list entry per reference, however the lines and pages broke it.
- **Running heads.** A title or author repeated on every page shows up as "lines repeated 5+ times". Drop them with `--drop-line '^EXACT TEXT$'` (repeatable).
- **Front matter.** Text before the first chapter (title page, contents) is skipped. Use `--keep-front` if it holds a real preface.
- **Repeated passages.** Repeats from overlapping screenshots or OCR are removed automatically and reported. Use `--no-dedupe` only if a real passage was removed.
- **Index, bibliography and "about the author"** near the end are cut off and reported.

Look at a few items in `structure.json` too: the first section of a unit, a block quote, a heading, and any line-based or labelled passages (the `item kinds` line counts them). Compare the word counts in the last line: they should be within about 2% of the file, less any front matter or index that was dropped. If something can't be fixed with options, edit `structure.json` directly. It is `{format, version, unit, section_unit, doc_title, markers, chapters}`, and `chapters` is a list of `{label, title, epis:[{q:[lines], by}], secs:[{title|null, items:[{k, t}]}]}`. Item kinds `k`: `p` paragraph, `q` block quote, `h3` subheading, `sep` scene break, `v` line-based text (verse, speeches; `t` keeps its line breaks), `lbl` a name label such as a speaker, `li` list item, `pre` indented text, `code` code block.

Show the user the outline in a short list. Ask them to confirm it if they are present; otherwise go on and say what you assumed.

### 3. Write meta.json
```json
{"title": "...", "subtitle": "...", "author": "...", "year": "...",
 "kind": "novel",
 "key": "short-id",
 "about": "2-4 sentences on what the document covers or argues.",
 "audience": "One sentence on who is reading.",
 "feedback_url": "the Feedback page address above",
 "phrases_url": "the user's own Phrase Reference page (step 3b)"}
```
- Take the title and author from the text or the user. If they are missing, a quick web search on a few chapter titles usually finds it. Confirm with the user if unsure.
- `kind` says what the document is, as a noun: novel, play, history, report, manual, collection of speeches. Claude's margin notes and the page's description use it. Default "book".
- `unit` and `section_unit` (optional) rename the two outline levels when the parser's names don't fit, for example `"unit": "Address"` for a collection of speeches. Otherwise the names come from the outline (Act and Scene, Volume and Chapter) or default to Chapter and Section.
- `key` is a short unique id for this document (letters, digits, hyphens), for example `river-town`. Keep it the same when rebuilding it, so readers' saved notes still match.
- `about` is what Claude's margin notes are told about the document. Write it neutrally from the text itself.
- `audience` defaults to a thoughtful adult reader. Use what the user says about their readers, such as a discussion group or a class.
- `feedback_url` is the "Feedback page" address near the top of this file. Leave it out while that is still the placeholder. `build.py` adds the document's title and author to the link, so the form shows which one it is about.

### 3b. Connect the user's phrase book
Key phrase, and the My phrases button with words selected, save to the user's Phrase Reference page. To find its link:
1. List the user's artifacts and look for one titled "Phrase Reference". Put its `https://claude.ai/artifact/...` link in `phrases_url`.
2. The page must be able to take phrases from a reader: its HTML contains `const receive=`. If it does not, tell the user that their phrase book is an older version, and offer to update it with the phrase-reference skill's current page (same artifact; the saved phrases stay, because they are in its database).
3. If there is no such page and the phrase-reference skill is installed, offer to set one up with that skill, then use its link. If the user declines or the skill is missing, leave `phrases_url` out. The button then shows the phrase with a Copy button instead.

`phrases_url` is personal. Never use one person's link in a reader built for someone else, and never write a link into this skill.

How it works: the reader runs the phrase book live in a panel that stays unseen and hands it the phrase; the phrase book saves it in its own list and answers with the keyword it used. Keywords must be unique there, so a second phrase from the same document becomes "Title (2)", then "Title (3)". A colon in a title becomes a dash in the keyword. The same words sent twice are saved once. The list that Claude's memory holds is separate: "display my phrases" or "sync my phrases" in a chat brings the two together. **Delete** on a key phrase deletes it in the reader and in the phrase book, and **Change keyword** changes it in both; the phrase book leaves a marker so that Claude removes its own copy the next time the user lists their phrases. No page can write to Claude's memory. If a phrase is missing from the phrase book, look for it in the reader's own database: `db_whoami`, then list `data/users/ID` and take the records with `phrase: true` (`text` is the keyword, `full` the words).

To connect a reader that already exists, or change its link, rebuild it and republish it to the same artifact:
```
python3 SKILL_DIR/scripts/build.py reader.json - SKILL_DIR/assets/template.html index.html --phrases-url LINK
```

### 4. Build
```
python3 SKILL_DIR/scripts/build.py structure.json meta.json SKILL_DIR/assets/template.html index.html
```
This also writes `reader.json` in the same folder. Keep it with `index.html`.

### 5. Check it
If a browser or screenshot tool is available, open `index.html` and check four views: the contents page, a top unit (`#ch2`), a section (click a section card), and the same section in Focus mode. There should be no script errors. If the text has verse or speeches, check that their line breaks and labels look right. Otherwise, at least confirm the file was written and the chapter count matches the outline. If a feedback URL was given, check that `build.py` did not print "no Feedback link".

### 6. Publish it as an artifact
- Publish `index.html` and `reader.json` together as a new artifact with your artifact tool (index.html is the page; reader.json is served beside it for customizing skills). If the tool takes only one file, publish `index.html` and send `reader.json` to the user as a file. Use the title "<Title> — Reader's Edition" and the icon "book".
- Then declare the page's capabilities: `{"db": {}, "sample": {}, "user": {}, "dictation": {}}`.
  - `sample` lets the page ask Claude.
  - `dictation` runs the Speak button. An existing reader gets it by declaring these capabilities and then republishing the rebuilt page. If it is refused, leave it out; the button stays hidden.
  - `db` and `user` keep each reader's notes and bookmark private in their own account.

  If your artifact tool publishes and declares in one step, include them there.
  - The live phrase book needs no capability of its own, but the page must have a current runtime contract. Declaring the capabilities sets one.
- Leave it private. Ask Claude only works for viewers signed in to Claude, and it may not be available at all on a page shared by public link. The person who should use Ask Claude is the one who owns the artifact. That is why each reader runs this skill themselves.
- If no artifact tool is available, send `index.html` as a file. Explain that it opens in any browser, that notes are then kept in that browser only, and that Ask Claude needs the page to be published as a Claude artifact.

To update a reader later (a fixed parse, a new template), rebuild with the same `key` and republish to the same artifact.

### 7. Tell the user how to use it
In a few lines:
- Choose a top unit (chapter, act, volume…), then a section.
- Select text to use **Ask Claude**, **Annotate** or **Key phrase**.
- **Keep as margin note** saves an answer.
- **Key phrase** saves the selected words to your phrase book, with the title as the keyword unless you change it.
- **My phrases** in the top bar lists the phrases you saved from this document.
- **Speak**, in the Ask Claude and My note boxes, types what you say.
- **Mark** saves your place.
- **Spacing** moves the lines closer together or further apart, to fit more or less on the screen.
- **Focus** (or the F key) hides everything but the text; F or Esc brings the rest back.
- The **Ask** button at the top asks about the whole chapter.
- **Feedback** (top bar or footer) opens a short form in a new tab, if feedback is set up.

Mention anything the parse could not get right, for example "a few paragraph breaks may differ from the original".

### 8. Offer to customize
If the document is of a kind a customizing skill covers and that skill is installed (readers-edition-play for plays; Historical and Technical customizers are planned), offer in one line to run it on this reader. The customizer starts from `reader.json`; the base reader is never rebuilt from scratch for it.

## For customizing skills (stage 2)

A customizing skill (such as readers-edition-play) reshapes a finished base reader for one kind of document. Every customizer follows the same pattern:

1. **Start from `reader.json`**, never from the original text. It holds:
   - `meta`: the meta.json fields, plus the unit names in use
   - `structure`: what the parser found (`unit`, `section_unit`, `doc_title`, and which `markers` made each level)
   - `chapters`: the outline and every item, as in structure.json
   - `ids`: how page elements are named. Unit i (from 1) is `#ch{i}`, its section j (from 0) is `#ch{i}-s{j}`, item k of that section is `#ch{i}-s{j}-p{k}`. A who's who page, if any, is `#ch0` and never shifts the others.
   - `stage` (`base` or `customized`), `customizations` (which customizers ran), and their stored `extras`
2. **Work out the changes**, with its own script and Claude's judgement, and write them to a `changes.json`. What a changes file can hold is listed at the top of `scripts/customize.py`: new titles, new unit names and `kind`, a `whoswho` (people, characters, places or terms, with a page and hover cards on matching name labels), `guidance` for Ask Claude, extra `css` and `js`, and changes to single items, such as `{"k": "aside"}` to set a passage apart or `{"inline_aside": "[]"}` to set apart bracketed words inside it. It can also add a `timeline` (dated events in a movable, resizable window, each jumping to its passage) and `places` (a map drawn into the page from bundled outlines in `assets/maps/`, with no map service; each place has `lat`, `lon` and a card listing where the text mentions it). The who's who also opens from the top bar in a movable, resizable window with a find box; `whoswho.button` names the button (default Characters, People or Key terms, from `kicker`), and `"window": false` on a group keeps that group on the page only. Text after "In history: " in a `desc` is set apart. With `whoswho.link_mentions` set, the first mention of each name in every section of the running text shows its card too. For technical texts there are also `links` (cross-references such as "§ 3" or "Fig. 2" made into links), `summaries` (an "In brief" box at the top of a unit or section), `figures` (a table, an inline drawing or an image with a caption, shown after a passage), and the item kind `fig`, which folds runs of garbled figure text into one closed box.
3. **Apply and rebuild** with this skill's script:
   ```
   python3 SKILL_DIR/scripts/customize.py reader.json changes.json NAME index.html
   ```
   It applies the changes, records NAME in `customizations`, and rebuilds the page with this skill's build.py and template. Re-running a customizer replaces its own earlier changes; different customizers add up.
4. **Republish to the same artifact** with the same `meta.key`, so readers' notes and bookmarks still match.

The rules that keep notes safe: a customizer never changes the words of the text, and never adds, removes or reorders items. It changes titles, kinds and attributes, and adds pages (the who's who) and page features.

Any saved reader can also be rebuilt as it is, for example after this skill's template improves:
```
python3 SKILL_DIR/scripts/build.py reader.json - SKILL_DIR/assets/template.html index.html
```

## Setting up feedback (once, by the skill's owner)

Do this only when the skill's owner asks to set up or change feedback. Readers who install the skill don't need to: their Feedback links go to the owner's sheet.

1. Make a Google Sheet, for example "Reader's Edition Feedback".
2. In it, choose Extensions > Apps Script, replace the code with `assets/feedback-apps-script.gs`, and save.
3. Choose Deploy > New deployment > Web app, with Execute as **Me** and Who has access **Anyone**. Authorize it, then copy the web app address (it ends in `/exec`).
4. In a copy of `assets/feedback.html`, replace `PASTE_WEB_APP_URL_HERE` with that address. Host the page at a public address, such as a GitHub Pages repository.
5. Put the hosted page's address on the "Feedback page" line near the top of this file, and repackage the skill so the change is saved.

Rows have: Timestamp, Book, Rating, Feedback, Suggestions, Name, Email, Location, Document type. Document type says which reader the feedback is about, such as "base + historical (speech)": the customizers applied and the document's `kind`; build.py adds it to the Feedback link. Location is the sender's approximate city, region and country, looked up from their internet address (ipapi.co), or their device's time zone if that lookup fails; the form tells readers it is recorded. The Book column lets the owner filter feedback by book. If the Apps Script code is changed later, it must be redeployed (Manage deployments > Edit > New version) for the change to take effect; the address stays the same.
