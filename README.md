# SnapRef MOSS for Forge Neo

Guide identity, rendering style or both with one to four reference images in MOSS Image Base txt2img. Restyle a whole image in img2img with a separate style example. Tested on Forge Neo 2900d594. The panel starts disabled. Hover, tap or focus the ⓘ beside a slider for mode-specific guidance. In Character + Style, expand **Balancing character and style** to tune one strength at a time.

## Install

1. Clone this repository into the Forge extensions directory as sd-forge-snapref-moss.
2. Download [the v4 FP8 adapter](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b). Place snapref_moss_v4_fp8.safetensors under **models/snapref_moss** in the configured Forge model root. Verify the [SHA-256](docs/validation.md).
3. Restart Forge. Select MOSS Image Base, the Qwen3.5 9B encoder and Flux2 VAE. Use a single pass with Hires. fix off. No ComfyUI process is required.

## Use

Clear **Enable** before switching away from MOSS Image Base. You can leave portraits loaded. For four references, start with batch size one. See [LoRA, checkpoint and VRAM tests](docs/validation.md#compatibility-and-stability) and the [100-generation stability test](docs/validation.md#100-consecutive-generations) for measured peaks and limits.

Open **txt2img → SnapRef MOSS**, check **Enable**, then choose one mode. Drop or paste your primary reference. The status line shows the mode, count and fitted dimensions.

- **Character** guides identity and costume. Start with a clear portrait, then add complementary views of the same person.
- **Style** guides linework, shading and color. Describe the target subject and composition explicitly. Details from the source may carry over. Use examples with a consistent rendering style.

- **Character + Style** uses separate inputs. Put the character on the left and a rendering example on the right. The default blend uses Character 0.5 and Style 0.85. Choose **Identity focused** for Character 1.0 and Style 0.35 if hair or costume details drift. **Reset to blend** restores the default. Both presets set Fidelity to 1. Each mode remembers its slider values while the panel stays open. Fidelity affects both. Set either strength to zero to ignore that side completely.

**Enable** controls all modes. Turning it off bypasses SnapRef and keeps your images loaded. The primary image carries over between modes. In combined mode it serves as the character even if it was previously used for Style. Replace it if needed. Hidden slots from other modes are ignored. The background stays visible and transparency becomes white.

Open **Additional references** to add up to three more images in a single mode, or one extra per role in combined mode. Each active role needs its primary image. Each view is encoded independently at its own fitted size, with equal weight per key. Each extra full-size view adds about 1 GiB of KV data plus working memory. Clearing extras preserves the primary images. Collapsing the section leaves its images active.

- In Character or Style alone, start with both sliders at 1. Describe the visible outfit, hair, expression and camera angle.
- In either standalone mode, **More freedom** sets strength to 0.5 and fidelity to 1. Try this if the portrait dominates the pose. It can also weaken costume and hair details.
- **Fidelity** controls how selectively the reference guides the positive branch under CFG. Lower it for a looser match. **Reset sliders** restores the standalone defaults.
- Uncheck the box or set all active strengths to zero for plain generation. Output metadata records the active settings, view count, grids and short RGB digests in slot order. Supply the same images again to reproduce a run.

## Multiple Characters

Select **txt2img → SnapRef MOSS → Multiple Characters**. Upload a different person in each of the first two slots. Use **More characters** for up to two more. For several views of one person use Character mode instead. The first portrait is shared with the other modes. Extra portraits and the shared style belong only to this mode.

- Start at Character 1 and Fidelity 1. Describe each person’s position, hair and costume in the prompt. Upload order does not assign screen positions.
- **Character bleed** can occur even when the lineup is correct. Inspect faces, ears, hair, accessories and clothing at full size. Describe each person’s position and distinctive traits together. If a trait transfers, try a different seed or lineup. The ⓘ Character bleed tooltip summarizes these checks.
- **Conversation** sets Character 0.75, Fidelity 1 and shared style strength 0.85. For eye contact try “two opposing profiles, pilot on the left facing right, knight on the right facing left, their eyes meet.” Keep distinct visual cues for each person.
- An optional **Shared style** image guides the entire scene. Leave it empty or set its strength to zero to skip style. The four-image budget allows three people plus one style or four people alone. Extra portraits stay active when collapsed.
- **Reset sliders** restores 1 / 1 / 0.85 and keeps images loaded. Character strength zero bypasses this mode entirely.
- For ComfyUI Advanced use **Separate characters** with Character mode or Mix, one char role per portrait followed by style if present, style_share -1, global strength 1 and independent strengths. Keep the background and input order unchanged. Review facial features, eyelines and wardrobe individually.

## Whole-image style transfer

1. Select MOSS Image Base. Set **[Moss-Image] Reference Method** to **Disable**. The native edit modes use a separate reference path.
2. Put the original in Forge’s standard **img2img** tab. Match its aspect ratio and describe the original subject, pose and setting in the prompt.
3. Open **SnapRef MOSS · Style transfer**, check **Enable** and drop a rendering example into **Style reference**. Start with Style strength 1 and Fidelity 1.
4. Use Forge’s **Denoising strength** to control how much of the source is redrawn. Start at 0.45 for small changes. Try 0.65–0.75 for a stronger effect. At 1 the original composition can disappear.
5. Hold seed and denoise fixed while tuning Style strength. Reduce it if features from the style example leak in. Disable SnapRef or set strength to zero to compare plain img2img. Reset style sliders leaves denoise unchanged.

For a ComfyUI comparison, enable Forge’s **During img2img, do exactly the number of Steps the slider specifies**. Use the same seed, steps, sampler, schedule and denoise. Connect the VAE-encoded original to KSampler and the style example to SnapRef Advanced in Style mode. Use the same VAE in both paths.

## API

For `/sdapi/v1/img2img`, supply the original in `init_images` and the style example in argument 2. The four script arguments are enable, style image, strength and fidelity. The API key is shared with txt2img. The img2img panel only applies Style.

    {
      "init_images": ["<base64 original>"],
      "denoising_strength": 0.65,
      "override_settings": {"moss_do_reference": "Disable", "img2img_fix_steps": true},
      "alwayson_scripts": {
        "SnapRef Character": {"args": [true, "<base64 style>", 1.0, 1.0]}
      }
    }


Add the following to an ordinary Forge txt2img request. Replace the placeholder with base64 image data. Arguments are enable, image, strength (0–2) and fidelity (0–1).

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0]}
    }

The API key remains **SnapRef Character** for compatibility. The optional eighth argument selects **Character** (default), **Style** or **Character + Style**. With a single Style reference, send

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0, null, null, null, "Style"]}
    }

For independent sources and strengths use the following argument order. Replace the image placeholders with base64.

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<character>", 0.5, 1.0, null, null, null, "Character + Style", "<style>", 0.85, null, null]}
    }

Pass both strengths explicitly in arguments 3 and 10. For **Identity focused**, change them to 1.0 and 0.35 respectively. Argument 4 is fidelity. Slots 5–7 are ignored in combined mode. Optional arguments 11 and 12 add a character and style example respectively. The API also accepts Mix as an alias. For ComfyUI Advanced choose Mix with roles char,style,char,style, style_share -1, global strength 1, the same independent strengths and fidelity, background kept and separate characters off. Assign the primary images to slots 1 and 2. ComfyUI Character & Style reads each source for both roles.

In single modes append up to three more base64 images after fidelity. For example, [true, "portrait", 1, 1, "three-quarter", "back", null] uses three images once the placeholders are replaced. The primary image is required when active. Empty extra slots are skipped. For ComfyUI comparisons, use the matching mode in Advanced with separate characters off, background kept and equal weights. Use one output per job for comparisons. Avoid other block replacements and native reference conditioning. Per-view weights, masking and inpainting are outside this version. See [validation](docs/validation.md) and the [adapter-off baseline](docs/baseline.md).

For Multiple Characters, keep the same txt2img script key. Argument 2 is the first portrait, 3 is character strength, 4 is fidelity and 8 is the mode. Arguments 13–15 are portraits 2–4, 16 is the optional shared style image and 17 is its strength. Supply base64 images. For example, two people with the Conversation preset and optional style use

    {
      "SnapRef Character": {"args": [true, "<person 1>", 0.75, 1.0, null, null, null, "Multiple Characters", null, 0.85, null, null, "<person 2>", null, null, "<style>", 0.85]}
    }

## Attribution

This independent port uses [SnapRef-Moss-v4](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b) by 0ppxnhximxr, ComfyUI node 4.1.0. The vendor directory contains adapter.py, attn.py, imaging.py and lora.py from the upstream core, plus a reduced runtime.py adapted for Forge block calls and request lifetime. See the [Apache 2.0 license](snapref_moss/vendor/LICENSE). Model weights are separate.
