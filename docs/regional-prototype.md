# Regional character attention · milestones A and B

Local prototype. Regional assignments are session settings. Presets and PNG Info do not restore them yet.

## Assign portraits in Forge

1. In JSON Builder, draw or load the layout and choose **Send to Prompt**. No guide image is required. For a pasted compiled prompt, confirm the canvas dimensions because the compiled text omits the original size.
2. Enable SnapRef, load character references and turn on **Regional references**. Use **Multiple Characters** for different people. Style remains global.
3. Choose **Assign in character order** to follow the character entries in the prompt, regardless of left-to-right position. The shortcut skips objects and text. Select a portrait and click numbered boxes or their captions to add or remove regions. For example, give a separate hand object to the portrait that owns it. A portrait can also apply globally or be switched off.
4. Check the portrait markers on the preview. Under **Influence & edges**, start with influence 1, outside 0 and a 32 px inward feather. Change geometry in Builder and resend. Use **Refresh from prompt** after manual edits.
5. Review any highlighted portraits before generating. The panel tracks unambiguous library swaps and geometry edits. Replacing a portrait requires a new assignment. If the canvas size changes, restore it or resend the matching layout.

txt2img and whole-image img2img maintain separate mappings. Inpaint hides the panel. The browser submits argument 45 with a `layout_sha256` digest covering the compiled JSON prefix so Forge can strip trailing extra-network tags. The API example below uses the original full-prompt digest.

## Local verification

Dark and light theme checks covered native Builder transfer, pasted text, manual object assignment, reversed assignments, redraws, portrait swaps, caption changes, separate tab state and Inpaint switching. A second pass with an optional project loader checked a guide-free layout, dimension changes and portrait replacement. An eight-step txt2img run placed the two characters on the expected sides, with some color bleed around the hands.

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
