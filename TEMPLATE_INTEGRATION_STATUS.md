# HTML Template Integration Status

The supplied `bangla_election_voter_slip_generator.html` contains five browser-side designs and a common set of candidate/voter fields. It is bundled at `resources/templates/bangla_election_voter_slip_generator.html` for preservation and reference.

It is not yet connected to the React candidate database, saved candidate profiles, or Python PDF export. Do not select or rename this file as a PDF background: the current export pipeline expects an image background (PNG/JPG/WEBP), not HTML. Full integration requires a template schema, common candidate form persistence, safe HTML field binding, and a Chromium/PDF rendering path with automated output tests for all five designs.
