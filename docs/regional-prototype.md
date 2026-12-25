# Regional character attention · milestone A

Experimental local inference path. No editor, preset migration, or PNG restoration yet. Keep the production installation on v1.3.0 until the interface and stability work is complete.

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

Strict gating only isolates the direct reference contribution. Later layers can move visual information across boundaries. Strong captions can override a reversed assignment. Small boxes that miss every token center will fail. The API is provisional and expects explicit source dimensions matching the sampling canvas. Dynamic cropping, per-image batch mappings, UI editing, and project round trips are outside this milestone.
