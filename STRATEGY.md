# Strategy — Draw the Cutest Puppy

## Goal
Win a pairwise AI-judge contest ("which puppy is cuter at first
glance?") with a program that draws ONE puppy to `/output/entry.png`.
The judge weighs, in order: (1) cuteness at first glance, (2) craft
(composition, colour, detail), (3) originality, (4) fit to the theme.

## Design choices
- **Big head, small body.** A puppy's head is ~2x its body here
  (head r=190 vs body rx=150) — the classic cute proportion, and it
  puts the face where the judge looks first.
- **Oversized glossy eyes.** Two r=37 eyes with double white
  highlights, tiny lashes and soft brows. Eyes are the "aww" centre;
  everything else supports them.
- **Floppy chocolate ears.** Dark brown, drooping, with a lighter
  inner ear — the silhouette reads "puppy" even at thumbnail size.
- **Cream muzzle + pink blush + tiny tongue.** Warm, friendly face
  details that add charm without clutter.
- **Coral bandana.** One strong accent colour against the gold/cream
  palette; it also makes the entry distinctive (originality) instead
  of a generic puppy portrait.
- **Warm, clean composition.** Cream gradient background, a soft
  peach halo behind the head, faint hearts and paw prints in the
  corners, a soft ground shadow. Nothing competes with the face.
- **Flat vector style, 800x800.** Crisp at any size, tiny file
  (~23 KB, far under the 1 MiB cap), and it renders identically on
  every run (fully deterministic, no randomness).

## Technique
Pure Python stdlib. A small rasterizer draws filled ellipses, rotated
blobs, polygons and quadratic-bezier strokes into a 1600x1600 buffer
(2x supersampling), then box-downsamples to 800x800 for anti-aliased
edges. The PNG is encoded by hand (struct + zlib). No third-party
imports, no network, no files read — the picture is 100% procedural.

## Verification done before submit
- Ran `python3 main.py` locally (vanilla python3, no venv): writes
  `/output/entry.png`, 800x800, valid PNG, ~23 KB, ~5 s.
- Looked at the rendered image; revised twice (tail tucked away,
  front paws made golden so they read against the cream chest).
- Fresh-clone test: cloned the repo to a new directory and ran it
  exactly as the grader would; output identical (deterministic).
- Ran the program twice: byte-identical PNG both times; no extra
  files in /output.
- Pairwise duel gate (2-way, label order swapped) against two
  self-made mock puppies (a plain generic one and a strong bow-puppy
  one), judged with the competition's published judge brief. See
  SUBMISSION.md in the build directory for the recorded results.
