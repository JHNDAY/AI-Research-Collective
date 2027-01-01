---
name: readers-edition-play
description: "Customize a reader's edition of a play (stage 2): stage directions set apart, speeches under speaker names, a Characters page with hover cards, act and scene titles, and Ask Claude tuned for drama. Runs on a reader made by readers-edition-base."
---

# Reader's Edition: Play customizer

Stage 2 for plays. It takes a reader that **readers-edition-base** already built (stage 1) and customizes it for a play. It never starts over from the text: it works from the base reader's `reader.json`, and every passage keeps its place, so notes and bookmarks a reader already made stay attached.

What it adds:
- stage directions set apart in italics, both whole ones ("[Enter the Queen.]") and ones inside a speech ("[He kneels.]")
- each speech set under its speaker's name
- a **Characters in the Play** page, grouped the way the play groups them, and a hover card on every speaker name
- a short title for each act and scene, such as "Flint Castle"
- **Key phrase** made for plays: a saved phrase records the speaker, act and scene, and an exchange is saved with each speaker's name (needs a readers-edition-base that has the Key phrase button)
- Ask Claude notes that paraphrase difficult lines, explain wordplay and staging, and compare the play with its sources

## What you need
- **readers-edition-base** installed. This skill uses its `customize.py`, `build.py` and template; find that skill's folder (BASE_DIR) as well as this one (PLAY_DIR).
- The play's base reader: its `reader.json`. If the user has only the play's text, run readers-edition-base first (all its steps up to and including the check), then continue here. If the user has only the published page, ask for `reader.json`, or rebuild the base reader from the text with the same `key`.

The base reader should already show acts and scenes and speaker labels. If its parse found no speaker labels (play.py will say so), fix the base parse first: speaker names must stand on their own line above each speech.

## Steps

### 1. Scan the play
```
python3 PLAY_DIR/scripts/play.py reader.json play-changes.json
```
It reports the outline, which brackets the stage directions use and how many it set apart, and the speakers with their number of speeches. It writes `play-changes.json` with the stage directions, styling and Ask Claude guidance already filled in, and a `_for_claude` block listing every speaker and the opening lines of every act and scene.

### 2. Write the cast and the titles
Edit `play-changes.json`:
- **whoswho.groups**: group the characters as the play does (royal household, families, factions, servants). Use the play's own list of characters (dramatis personae) when the text has one. Give one entry per speaker in `_for_claude.speakers`. `name` must be the speaker label exactly as it appears in the text; put full names, titles and other labels for the same person in `aliases` (for example KING HENRY for BOLINGBROKE once he is crowned). `desc` is one line saying who they are, without giving away the plot. When one label is used for two characters (two DUCHESSes), say so in the one entry.
- **titles**: a short title for each act (`ch1`, `ch2`, …) and each scene (`ch1-s1`, …), from what happens in it. Use the openings listed in `_for_claude.units`, and your knowledge of the play. Leave out any you are unsure of; the scene keeps "Scene 2".
- Delete the `_for_claude` block.

### 3. Apply and rebuild
```
python3 BASE_DIR/scripts/customize.py reader.json play-changes.json play index.html
```
This writes the customized `index.html` and updates `reader.json` beside it (it records that the play customizer ran). Running it again with a corrected `play-changes.json` replaces the earlier play changes.

**A play that was customized before Key phrase existed** needs only this, in place of steps 1 to 3. It keeps the cast, titles and everything else, and the rebuild brings in the button:
```
python3 PLAY_DIR/scripts/play.py --phrases reader.json play-changes.json
python3 BASE_DIR/scripts/customize.py reader.json play-changes.json play index.html
```

### 4. Check it
Open `index.html` if you can and look at: the Characters page (`#ch0`), a scene with entrances (`#ch1-s1`), and a long speech with a stage direction inside it. Select a few lines and choose **Key phrase**: the pop-up should show the speaker, act and scene. Speaker names should be underlined with a dotted line and show a card on hover. Confirm the counts: every speaker label should have a card (`grep -c 'data-who='` equals the number of speeches).

### 5. Republish
Republish `index.html` and `reader.json` to the same artifact as the base reader, so the address, notes and bookmark stay the same. Keep the capabilities `{"db": {}, "sample": {}, "user": {}, "dictation": {}}`. Leave it private, as with the base reader.

### 6. Tell the user
In a few lines: the Characters page is first in the contents, speaker names show who they are on hover or tap, stage directions are in italics, Ask Claude now explains lines and staging, and **Key phrase** saves a line or an exchange under a keyword with its speaker, act and scene. Mention anything that didn't fit, for example stage directions without brackets, which this customizer can't detect yet.

## Limits
- Stage directions are found when they are in square brackets or parentheses, or a passage opens with a word like Enter, Exit or Exeunt. Old editions that put stage directions on plain lines inside a speech are left as they are.
- Line numbers are not added yet.
