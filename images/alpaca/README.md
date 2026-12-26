# Alpaca icon source

The [master](master.png) is a new design for this repository. A woolly
alpaca peeks over a mint terminal frame beside a shell prompt. The image
was generated from a text description using OpenAI image generation on
2026-12-26. No input image, character reference, tracing or pixels from
the retired artwork were used. The 16 and 24 px versions use dedicated
pixel grids in [the generator](../../scripts/alpaca/branding.py).
The project distributes its contributions under the [MIT license](../../LICENSE).
This statement applies to the current design only. It makes no claim
of exclusivity over generated imagery.

Use Pillow 12.1.1 and run the following from the checkout root.

```sh
python3 scripts/alpaca/branding.py
python3 scripts/alpaca/branding.py --check
python3 scripts/alpaca/verify-icons.py zig-out/app
```

Review the [contact sheet](contact-sheet.png) against light and dark
backgrounds. The final check compares each installed icon and the icon
embedded in GTK with the exact PNG from the checkout. Regenerate the
icons from the committed master, never from a previous build directory.
