# Alpaca Terminal icon

[Owner reference](reference.png) is the original Mayrell artwork supplied
for this update. [Master](master.png) places its silhouette on a square
transparent canvas. The generator uses the mint rim crossings on each
scanline as the mask, preserving the source pixels inside the frame.

PNG sizes cover Linux hicolor and GTK resources at normal and HiDPI scales.
Resizing uses nearest-neighbor sampling. At 16–32 px a coverage check
retains source mint and prompt colors where thin marks fall between sample centers.
Fine character details have progressively less resolution at those sizes.

[Contact sheet](contact-sheet.png) shows the reference, transparent master,
magnified small icons, and all sizes on light and dark backgrounds. Large
sizes appear as scaled previews.

With Pillow 12.1.1 installed, run from the repository root:

```sh
python3 scripts/alpaca/branding.py
python3 scripts/alpaca/branding.py --check
```
