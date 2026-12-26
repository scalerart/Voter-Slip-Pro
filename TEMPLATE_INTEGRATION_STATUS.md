# HTML Template Integration — v5.5.0

The supplied `bangla_election_voter_slip_generator.html` is now part of the desktop export pipeline.

## Built-in designs

1. Modern Sidebar
2. Elegant Banner
3. Minimal Premium
4. Bold Hero
5. Compact Print Pro

The shared Candidate Profile form stores the selected template, candidate name/position, symbol, slogans, election title/date, area/seat, party line, printer credit, photo, symbol and theme colors. Users can save a named copy of any built-in design; the saved copy retains the chosen design key and can be selected by candidate profiles.

## Export pipeline

- Python reads the saved voter-list source PDF and the crop geometry stored for each voter.
- Source-page rasterization is cached with a two-page memory limit.
- Per-voter crop images are written to a temporary job directory, not to the permanent voter database.
- Electron opens the bundled HTML renderer in a hidden, isolated Chromium window.
- The app injects locally built Tailwind CSS and the selected local PDF font; the template no longer depends on remote Tailwind or Google Fonts/CDN access.
- One Chromium `printToPDF` operation produces the full batch document. Normal and Cut & Stack order are supported.
- Temporary crop files are removed after export; successful PDF exports are recorded in History & Jobs.

## Limitations

The five built-in layouts and saved named copies are supported. Named copies currently retain one of the five base design layouts; arbitrary drag-and-drop HTML/CSS editing is not yet a custom template-authoring system. The original voter crop is embedded as a separate source-information panel inside each slip so all original voter text remains legible even where OCR cannot parse Bengali fields.
