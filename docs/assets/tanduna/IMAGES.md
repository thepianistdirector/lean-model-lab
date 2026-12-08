# Project images

These four illustrations are used on the README and the Tanduna project page. They were generated on 2026-12-08 with the Codex CLI's built-in image generation (`image_gen` tool, run by GPT-6.2 Astra at high effort through the maintainer's account pool). They contain no text, real people, logos or brands, and share one visual language. Each was checked by eye for stray text before it was committed. They are licensed with the rest of the repository's documentation (AGPL-3.0-only).

## Shared style

Every prompt began with this paragraph:

> Clean isometric technical illustration, fine charcoal ink and transparent watercolour on softly textured off-white paper (#F4EFE6). Deep teal (#1F5C5C), warm amber (#E3A33B), muted red only for rejections. Calm, precise, hopeful, generous negative space. No text, letters, numbers, labels, logos or watermarks anywhere. Unmarked hardware and blank keycaps. Use only simple geometric marks. Any human figure is fictional, stylised and faceless.

## Images

All four were generated as PNG and saved as JPEG at quality 82 with `sips -s format jpeg`, so each stays under 3 MiB and the set under 8 MiB, the Tanduna project-image limits.

### `cover.jpg`: cover, 1664 × 936 (16:9)

- **Shows:** a small desk with an open laptop and one modest graphics card. A miniature lab rises out of the screen: model building blocks, twin experiment chambers, and a balance weighing two variants. A sealed parcel travels to a second desk, standing for a result someone else re-checks.
- **Alt text:** An open laptop and one modest graphics card on a desk, with a small lab of model blocks and test chambers rising from the screen.
- **Tool:** Codex CLI `image_gen`. After generation, the image was centre-cropped by 8 px horizontally and 5 px vertically to reach exactly 16:9.
- **Prompt:** Shared style, then: "Wide 16:9 website cover. Keep the left third entirely empty paper for an overlay. On the right, a small wooden desk holds an open laptop and one modest desktop graphics card. A luminous miniature lab branches up out of the screen: model building blocks, twin glass experiment chambers, a balance scale weighing two glowing variants. A sealed parcel travels on a thin amber thread to a distant second desk. Keep everything within the central vertical two thirds."

### `research-loop.jpg`: how an idea is tested, 1774 × 887

- **Shows:** the research loop from left to right. An idea is sieved against known conflicts, then tested in two identical chambers under one clock. An inspection gate stops a rigged result, and another person opens the sealed package to reproduce it.
- **Alt text:** A conveyor of five stations: an idea card is filtered, tested in two identical chambers, inspected at a gate that rejects a rigged card, and reproduced by another researcher.
- **Tool:** Codex CLI `image_gen`.
- **Prompt:** Shared style, then: "Wide landscape process diagram. Five distinct stations run from left to right along one teal conveyor. A glowing idea card enters a sieve, which drops cracked muted-red cards. Next, two identical glass chambers hold model blocks under one shared unnumbered clock. Then an inspection gate with a magnifying lens stops a rigged red card. Finally a faceless researcher at another desk opens a ribbon-sealed box to reproduce the experiment. A thin return arrow beneath the stations points back to the first card."

### `workbench.jpg`: the offline report, 1536 × 1024

- **Shows:** an illustrative mock of the offline workbench report: paired bars for baseline and candidate, a latency curve with its slow tail shaded, and one rejected run marked in red.
- **Alt text:** A laptop screen showing an offline dashboard with paired teal and amber bars, a latency curve with a shaded tail, and one run marked as rejected.
- **Tool:** Codex CLI `image_gen`.
- **Prompt:** Shared style, then: "Landscape close-up of an open laptop seen slightly from above. The display dominates the composition. Its offline dashboard contains two groups of paired teal and amber bars, a smooth latency curve with a shaded right tail, and a small aligned table made of short geometric line segments. One run row bears a muted red rejection marker. No tick labels, legends, text-like scribbles or keyboard legends."

### `scale-ladder.jpg`: from laptop to one graphics card, 1672 × 941

- **Shows:** the same model design at three sizes. It starts on a laptop processor, moves to one graphics card, and ends as a future, larger workstation, so an idea proven small carries upward.
- **Alt text:** Three ascending steps with the same stacked model shape at three sizes: on a laptop, on one graphics card, and as a ghosted future workstation.
- **Tool:** Codex CLI `image_gen`.
- **Prompt:** Shared style, then: "Landscape. Three staircase steps ascend from lower left to upper right. Repeat exactly the same model design, a three-layer stacked square prism, at three sizes: a tiny prism on the CPU of an open laptop, a medium prism on one modest desktop graphics card, then a large translucent ghost of the same prism on a ghosted future workstation. A single thin amber line joins all three prisms. Keep the hardware silhouette legible at each step."
