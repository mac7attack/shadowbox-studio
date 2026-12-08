---
name: new-design
description: Create a new layered shadow box SVG design for Cricut from a text description.
argument-hint: "[size, layers, scene, \"exact text\"]"
---

Request: $ARGUMENTS

1. If `.setup-complete` is missing, run first-run setup from CLAUDE.md. If the request is empty, ask for a description.
2. Fill gaps from the defaults. Ask only about what changes the design. If a photo window is requested, follow "Photo window" in CLAUDE.md.
3. Propose layers from back to front with cardstock colors and where any text goes. Wait for approval.
4. Build the SVGs using the scripts, following "Design quality" in CLAUDE.md: real fonts, real or traced vector art, and at least two render-look-refine rounds before showing anything.
5. Run `validate.py`. Fix every failure.
6. Show `preview.png` and `check.png`. Ask the user to confirm spelling and look.
7. After changes, validate again.
8. On approval, finalize the output folder and give the Design Space import steps from `notes.md`.
