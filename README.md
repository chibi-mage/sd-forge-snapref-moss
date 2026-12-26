# SnapRef MOSS for Forge Neo

Use a portrait to keep a character recognizable, borrow the rendering style of a second image, or put up to four people in one scene. SnapRef works inside [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo) with **MOSS Image Base**. No running ComfyUI server is needed.

| SnapRef off | Character | Style | Character + Style |
| :---: | :---: | :---: | :---: |
| ![Plain MOSS pilot with swept bangs](docs/examples/plain.png) | ![Pilot with the reference freckles and blunt bangs](docs/examples/character.png) | ![Pilot with glossy hair and softly shaded features](docs/examples/style.png) | ![Pilot combining the freckles and bob with polished shading](docs/examples/blend.png) |

**Same prompt, same seed.** Compare the pilot’s freckles, fringe and scarf across the row. Character follows the pilot portrait. Style takes its lighting and finish from the knight. The blend uses both.

[Install](#install) · [ComfyUI vs Forge](#ref-fast-v2-comparison) · [Examples and prompts](docs/recipes.md) · [Controls](docs/controls.md) · [API](docs/api.md) · [Test results](docs/validation.md) · [Licenses](#licenses-and-credits)

## New in v1.5.0 · Ref Fast v2

For a portrait of one person, try **Reference adapter → Ref Fast v2 · Recommended** in **Character** mode. [Install the optional EP11 weights](docs/install.md#optional-files) first. Leave one active view and describe the pose and expression in the prompt. Start with strength and fidelity at 1.

SnapRef v4 FP8 remains the initial default. Choose v4 for more views, separate style guidance, mixes, multiple people or regional assignments. Your explicit adapter selection is remembered per browser and panel. Presets and txt2img PNG Info restore the adapter along with the reference settings.

## New in v1.4.0

- **Regional references** let you assign portraits to character or object boxes in a compiled JSON Builder prompt. [See the setup and limitations](docs/regional-prototype.md).
- **Character + Style** can use one picture for both roles. Choose **Use one image for both roles** and adjust the two strengths independently.
- The txt2img library saves both settings. PNG Info recovery requires matching pictures in your saved presets.

## Install

Once **MOSS Image Base** works in Forge Neo with Qwen3.5 9B and Flux2 VAE, download at least one reference adapter. Install both to switch between them.

1. In **Extensions → Install from URL**, paste the link below and click **Install**. Leave the branch and directory blank.

   ```text
   https://github.com/chibi-mage/sd-forge-snapref-moss.git
   ```

2. Create **`models/snapref_moss/`** (or **`<model-ref>/snapref_moss/`** with `--model-ref`). Save your chosen files there with their original names.

   - [SnapRef v4 FP8](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/resolve/05ca53f158e86d431da232d251ebda0e8f11b16b/snapref_moss_v4_fp8.safetensors) — default for all five modes, multiple views and regions.
   - [Ref Fast v2 EP11 · 430 MB](https://huggingface.co/dawn6666/ComfyUI-MOSS-Ref-Fast/resolve/be25ed41fd3c617076ed3c50d17200984de4889c/lora/moss_ref_fast_v2_r64_ep11_best_step044810_loss43050.safetensors) — recommended for one portrait in Character mode.

3. Click **Extensions → Installed → Apply and restart UI**. Open **txt2img → SnapRef MOSS**, check **Enable**, choose the adapter you downloaded and drop in a portrait.

[Folder layout, checksum and troubleshooting](docs/install.md)

## Ref Fast v2 comparison

Each pair uses the same portrait, prompt, seed and sampling settings in ComfyUI and Forge Neo. **The images can differ even with the same seed.** Which rendering you prefer is a matter of taste. In D1, look at the ink fill in the pilot’s hair. In D3, compare the edges of the jacket and how much detail survives in the medals.

### Manga ink

| ComfyUI | Forge Neo |
| :---: | :---: |
| **D1 · [pilot portrait](docs/examples/pilot.png)** | Seed `8708005` |
| ![Pilot with a dark ink bob and a shaded scarf](docs/examples/ref-fast/d1-comfy.png) | ![Pilot with white hair outlined in ink and a shaded scarf](docs/examples/ref-fast/d1-forge.png) |
| **D2 · [knight portrait](docs/examples/knight.png)** | Seed `8708056` |
| ![Elf knight in crosshatched armor against tree branches](docs/examples/ref-fast/d2-comfy.png) | ![Elf knight with a sideways glance and finely hatched armor](docs/examples/ref-fast/d2-forge.png) |

### Watercolor

| ComfyUI | Forge Neo |
| :---: | :---: |
| **D3 · [pilot portrait](docs/examples/pilot.png)** | Seed `8708736` |
| ![Pilot in watercolor with a distinct lapel and medals](docs/examples/ref-fast/d3-comfy.png) | ![Pilot in watercolor with loose washes around the shoulders](docs/examples/ref-fast/d3-forge.png) |
| **D4 · [knight portrait](docs/examples/knight.png)** | Seed `8708787` |
| ![Blonde knight with closed eyes against pale foliage](docs/examples/ref-fast/d4-comfy.png) | ![Blonde knight with closed eyes and deeper green washes](docs/examples/ref-fast/d4-forge.png) |

<details>
<summary>Prompts and generation settings</summary>

Both workflows used MOSS Image Base INT8 ConvRot, Qwen3.5 9B INT8 ConvRot and Flux2 VAE. Choose **Character** with Ref Fast v2 EP11, one portrait, background kept, strength and fidelity 1. The style comes from the text prompt.

Use txt2img at 704 × 960, batch size 1, Euler Simple, 20 steps, CFG 4, shift 5 and no extra LoRAs. In Forge, use CPU noise and disable skip-layer guidance and discard penultimate sigma.

**Manga ink · D1 and D2**

One adult woman, head fully in frame, upper body, same outfit as the reference. Monochrome manga ink drawing, black and white, crosshatched shadows and screentone. Three-quarter portrait, quiet smile, tree branches behind.

**Watercolor · D3 and D4**

One adult woman, head fully in frame, upper body, same outfit as the reference. Soft watercolor portrait, loose translucent washes on textured paper, pastel colors. Looking down, wistful. A garden in spring.

**Negative prompt · all four**

text, watermark, split screen, duplicate, bad hands, extra limbs, photo, green background, white background

</details>

## Try the two references

| [Pilot portrait](docs/examples/pilot.png) | [Knight portrait](docs/examples/knight.png) |
| :---: | :---: |
| <img src="docs/examples/pilot.png" width="250" alt="Pilot with a teal bob, brass goggles and an orange scarf"> | <img src="docs/examples/knight.png" width="250" alt="Blonde elf knight with polished green shoulder armor"> |

For the **SnapRef v4** examples below, start with **768 × 1024**, batch size **1**, Hires. fix off and Fidelity **1**. Describe the subject, outfit, camera angle and setting in the prompt. Keep the seed fixed while comparing modes.

- **Character** — Drop the pilot into the primary slot. Start at strength **1**. Add up to three more views of the same person for costume or profile details. Try **More freedom** if the pose sticks too closely to the portrait.
- **Style** — Replace the primary image with the knight and keep the pilot prompt. Start at **1**. Lower strength if the knight’s features carry over.
- **Character + Style** — Put the pilot on the left and the knight on the right. Start with the default **0.5 / 0.85**. Try **Identity focused** at **1 / 0.35** if the pilot loses distinctive features. Each role can take a second image.

**One picture for both roles** — Select **Use one image for both roles** before uploading, or drop a picture on either side and choose **Use character image** or **Use style image**. If both pictures are present, choose which one to share. Uncheck to reveal both slots again. Sharing uses two reads and one picture weight. Each strength still controls its own role. Character alone can also carry some of the reference style.

A shared txt2img preset stores the chosen primary picture and any additional references. The unused primary picture stays out of the export. PNG Info restores the shared setting from matching saved references.

- **Advanced Mix** — Assign Character, Style or Both to each picture. Try two views of the pilot at weights **1** and **0.5** plus the knight as Style at **1**. Leave **Separate characters** off for multiple views of one person. [Picture weights and limits](docs/controls.md#advanced-mix-and-picture-weights)

The primary slot carries over when you switch modes. Collapsing additional views keeps them active. Uncheck **Enable** to compare with plain MOSS or before switching checkpoints.

## Keep a reference setup

Open **Reference library** in txt2img. Drop several pictures to fill the empty slots in order, name the current setup and choose **Save current mode**. Load restores the mode, pictures, weights and sliders. **Enable** stays under your control.

Preview a saved preset before loading it. Drag a numbered thumbnail onto another to swap their positions. Use **Export all** for a library backup.

**Reusing a generation** — Open a SnapRef txt2img image in **PNG Info → Send to txt2img**, then choose **SnapRef MOSS → Reference library → Restore PNG references**. This requires the original pictures in saved presets. [Recovery and limits](docs/controls.md#png-info-recovery)

Presets live in this browser profile at the current Forge address. **Export** saves a portable JSON file containing the pictures. Keep a backup before clearing browser data. See [reference management](docs/controls.md#reference-library) for details.

**Advanced settings → Global strength** adjusts all active roles together. Try 0.5 to halve the guidance without disturbing your mix. Return to 1 for the original result.

## Multiple Characters

| Pilot on the left | Pilot on the right |
| :---: | :---: |
| ![Pilot on the left and knight on the right on an airship](docs/examples/pilot-left.png) | ![Knight on the left and pilot on the right with the same upload order](docs/examples/pilot-right.png) |

Both images use the pilot in slot 1 and the knight in slot 2. **The prompt changes their positions.** Describe each person’s side, hair and costume together. Check the result for character bleed, especially pointed ears, freckles and accessories.

Use **Conversation** for facing profiles. It sets Character to **0.75** and optional shared Style to **0.85**. Four slots allow four portraits, or three portraits plus a shared style.

## Adapter and character background

FP8 and Keep are the defaults. See [optional files](docs/install.md#optional-files) for FP32 and local automatic background removal. Transparency and manual masks work without extra downloads.

In **Character background**, choose **Transparency** for a PNG cutout, **Manual** for separate grayscale masks or **Remove** for automatic segmentation. White excludes and black keeps. [Mask guide](docs/controls.md#character-background)

## Whole-image img2img

SnapRef v4 offers all five modes and up to four reference reads alongside the source. **Ref Fast v2** supports **Character** with one portrait. Use the standard img2img tab, set the native MOSS reference method to Disable and put the source image in Forge. [Choosing denoising for Ref Fast](docs/controls.md#ref-fast-v2-in-img2img). The preset library lives in txt2img.

| Original | Denoising 0.45 | Denoising 0.75 |
| :---: | :---: | :---: |
| ![Original pilot looking toward the viewer](docs/examples/original.png) | ![Low denoising preserves framing and softens the face](docs/examples/subtle.png) | ![Higher denoising redraws the scarf, hair and sky](docs/examples/strong.png) |

1. Set **[Moss-Image] Reference Method** to **Disable**. Load the original into standard **img2img** without a mask.
2. Open **SnapRef MOSS → Style**, enable it and drop the knight into **Style reference**. Keep Strength and Fidelity at **1**.
3. Start with Forge denoising at **0.45**. Raise it toward **0.75** to redraw more of the source. At **1** the original composition can disappear.

[Download the inputs and copy the exact prompts](docs/recipes.md)

## Compatibility

Tested on Windows with an RTX 4080. Four references left little spare VRAM in some trials. Start with one image per batch. [Memory and recovery results](docs/validation.md) include a 100-generation run and installation tests. Inpainting, Hires. fix and native MOSS reference conditioning are unsupported.

## Licenses and credits

The original Forge integration uses [AGPL-3.0-only](LICENSE). This independent port adapts [SnapRef Moss v4 by 0ppxnhximxr](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4) for Forge Neo. The bundled upstream code retains its [Apache-2.0 license](snapref_moss/vendor/LICENSE). Model weights are separate downloads. See [third-party notices and image credits](THIRD_PARTY.md).
