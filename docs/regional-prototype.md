# Regional character attention · milestones A–C

Local prototype. The txt2img reference library supports regional assignments in presets and PNG recovery.

## Assign portraits in Forge

1. In JSON Builder, draw or load the layout and choose **Send to Prompt**. No guide image is required. For a pasted compiled prompt, confirm the canvas dimensions because the compiled text omits the original size.
2. Enable SnapRef, load character references and turn on **Regional references**. Use **Multiple Characters** for different people. Style remains global.
3. Choose **Assign in character order** to follow the character entries in the prompt, regardless of left-to-right position. The shortcut skips objects and text. Select a portrait and click numbered boxes or their captions to add or remove regions. For example, give a separate hand object to the portrait that owns it. A portrait can also apply globally or be switched off.
4. Check the portrait markers on the preview. Under **Influence & edges**, start with influence 1, outside 0 and a 32 px inward feather. Change geometry in Builder and resend. Use **Refresh from prompt** after manual edits.
5. Review any highlighted portraits before generating. The panel tracks unambiguous library swaps and geometry edits. Replacing a portrait requires a new assignment. If the canvas size changes, restore it or resend the matching layout.

txt2img and whole-image img2img maintain separate mappings. Inpaint hides the panel. The browser submits argument 45 with a `layout_sha256` digest covering the compiled JSON prefix so Forge can strip trailing extra-network tags. The API example below uses the original full-prompt digest.

## Save and restore assignments

- In txt2img, finish all portrait assignments, open **Reference library** and save the current mode. The preview lists the canvas and each portrait’s boxes in character card order. Hover over the text to inspect the saved edge settings. Preset files and full-library backups contain the reference pictures. Keep copies of important presets outside browser storage.
- Load the preset with the same compiled layout and dimensions. The library leaves your prompt and main Enable switch alone. If the layout differs, send the original layout to resume or discard the saved assignments and remap. A digest covers the compiled JSON, including formatting and captions. Trailing extra-network tags are excluded.
- For a generated PNG, use **PNG Info → Send to txt2img**, then restore from **Reference library**. The library looks up the original pictures and masks by fingerprint. Import the matching presets first if any are missing. No pictures or file paths are stored in the regional metadata.
- Loading a preset or restoring a recipe without regional fields clears regional mode. Earlier experimental diagnostic fields alone cannot reconstruct assignments. The img2img panel remains independent.

Presets carry an optional `regional` object using the argument 45 schema. The PNG parameter `SnapRef regions` stores URL-safe base64 JSON for the same fields. Version 1 uses `space` equal to `abs_centralized/yxyx`, an explicit `strict` flag, source dimensions, layout digest, slot fingerprints, item indices or Global/Off and the three edge settings. Only the active character reads participate. The sampler verifies the actual prompt, canvas, portraits and selected items again before use.

## Local verification

Dark and light theme checks covered native Builder transfer, pasted text, manual object assignment, reversed assignments, redraws, portrait swaps, caption changes, separate tab state and Inpaint switching. A second pass with an optional project loader checked a guide-free layout, dimension changes and portrait replacement. An eight-step txt2img run placed the two characters on the expected sides, with some color bleed around the hands.

The persistence tests in both themes covered save/load, individual and library transfers, changed captions, strict Global/Off assignments, a mismatched portrait fingerprint, legacy presets and PNG recovery with and without matching references.

## Request

The always-on script remains `SnapRef Character`. Keep arguments 1–44 as documented in [the API guide](api.md). Append a JSON string as **argument 45**. Omitting it, using an empty string or sending `{"version":1,"enabled":false}` keeps the original path. Keep the normal Enable switch and at least one character role active.

For two portraits in Multiple Characters, use a compiled JSON prompt with two character items. Example in Python with the extension on the import path and two base64 portrait strings, `first` and `second`.

```python
import hashlib, json
from snapref_moss.foreground import fingerprint

cfg = dict(version=1, enabled=True, size=[width, height],
           prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
           influence=1, feather=32, outside=0,
           bindings={"image": {"id": fingerprint(first), "items": [0]},
                     "person2": {"id": fingerprint(second), "items": [1]}})
args = [True, first, .75, 1., None, None, None, "Multiple Characters",
        None, .85, None, None, second, None, None, None, .85]
args += [1.]*11 + ["Character", "Style", "Character", "Character", False, 1.,
                   "FP8", "Keep"] + [None]*8 + [json.dumps(cfg)]
assert len(args) == 45
```

- Supply the original prompt and size on the generation request. The first object must be compiled centered yxyx JSON. This prototype expects the same final prompt across a batch. Recompute the digest if Forge transforms the prompt. The digest binds the full UTF-8 string including trailing text.
- Bind each active character slot exactly once. Use the existing fingerprint with matching background and mask settings. Indices are zero-based in the complete items array. Select one or more character or object boxes, or use the string `global` or `off`. Off suppresses the direct read at full influence. To remove a portrait from encoding and branch selection, set its picture weight to zero.
- Use influence 1 and outside 0 for strict gating. Influence 0 reproduces the original read. Intermediate values mix in global attention. Outside sets the minimum gate before overlap normalization. Feather is an inward linear taper in output pixels, default 32. No taper at the canvas boundary.
- Output metadata records the prototype version, target rectangles in slot order and influence/feather/outside. These are diagnostic fields, not a portable preset.

## Implementation

The reference cache keeps post-mask key counts in encoded order. Views with identical target sets share a weighted attention read. Distinct groups are normalized independently and scaled by their highest relative picture weight. A union uses the strongest box at each latent token center. Divide competing spatial gates by their sum when it exceeds one. No full query-by-key spatial tensor is allocated.

The gate acts on the character residual before the shared output projection and the adapter output delta. Style reads the entire image. Each reference is encoded in the usual way. Regional tensors live only for the current sampling request. A shared full-frame assignment uses the original joint attention path.

Strict gating only isolates the direct reference contribution. Later layers can move visual information across boundaries. Strong captions can override a reversed assignment. Small boxes that miss every token center will fail. The API is provisional and expects explicit source dimensions matching the sampling canvas. Dynamic cropping, per-image batch mappings and saving assignments inside project files are outside this milestone.
