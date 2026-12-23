# SnapRef MOSS for Forge Neo

Guide identity or rendering style with one to four reference images in MOSS Image Base txt2img. Tested on Forge Neo 2900d594. The panel starts disabled.

## Install

1. Clone this repository into the Forge extensions directory as sd-forge-snapref-moss.
2. Download [the v4 FP8 adapter](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b). Place snapref_moss_v4_fp8.safetensors under **models/snapref_moss** in the configured Forge model root. Verify the [SHA-256](docs/validation.md).
3. Restart Forge. Select MOSS Image Base, the Qwen3.5 9B encoder and Flux2 VAE. Use a single pass with Hires. fix off. No ComfyUI process is required.

## Use

Open **txt2img → SnapRef MOSS**, check **Enable**, then choose one mode. Drop or paste your primary reference. The status line shows the mode, count and fitted dimensions.

- **Character** guides identity and costume. Start with a clear portrait, then add complementary views of the same person.
- **Style** guides linework, shading and color. Describe the target subject and composition explicitly. Details from the source may carry over. Use examples with a consistent rendering style.

**Enable** controls both modes. Turning it off bypasses SnapRef and keeps your images loaded. Switching modes applies the selected mode to every image. The background stays visible and transparency becomes white.

Open **Additional references** to add up to three more images. Each view is encoded independently at its own fitted size, with equal weight per key. Each extra full-size view adds about 1 GiB of KV data plus working memory. **Clear extra references** preserves the first portrait. Collapsing the section leaves its images active.

- Start with both sliders at 1. Describe the visible outfit, hair, expression and camera angle.
- **More freedom** sets strength to 0.5 and fidelity to 1. Try this if the portrait dominates the pose. It can also weaken costume and hair details.
- **Fidelity** controls how selectively the reference guides the positive branch under CFG. Lower it for a looser match. **Reset sliders** restores both defaults.
- Uncheck the box or set strength to zero for plain generation. Output metadata records the active settings, view count, grids and short RGB digests in slot order. Supply the same images again to reproduce a run.

## API

Add the following to an ordinary Forge txt2img request. Replace the placeholder with base64 image data. Arguments are enable, image, strength (0–2) and fidelity (0–1).

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0]}
    }

The API key remains **SnapRef Character** for compatibility. The optional eighth argument selects **Character** (default) or **Style**. With a single Style reference, send

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0, null, null, null, "Style"]}
    }

Append up to three more base64 images after fidelity. For example, [true, "portrait", 1, 1, "three-quarter", "back", null] uses three images once the placeholders are replaced. The primary image is required when active. Empty extra slots are skipped. For ComfyUI comparisons, use the matching mode in Advanced with separate characters off, background kept and equal weights. Use one output per job for comparisons. Avoid other block replacements and native reference conditioning. Combined Character + Style, separate characters, per-view weights, masking and img2img are outside this version. See [validation](docs/validation.md) and the [adapter-off baseline](docs/baseline.md).

## Attribution

This independent port uses [SnapRef-Moss-v4](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b) by 0ppxnhximxr, ComfyUI node 4.1.0. The vendor directory contains adapter.py, attn.py, imaging.py and lora.py from the upstream core, plus a reduced runtime.py adapted for Forge block calls and request lifetime. See the [Apache 2.0 license](snapref_moss/vendor/LICENSE). Model weights are separate.
