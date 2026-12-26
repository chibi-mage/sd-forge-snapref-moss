# Forge API

Start Forge with `--api` and select the MOSS checkpoint, text encoder and VAE first. Use base64 image bytes or a data URL. Local file paths are unsupported.


For `/sdapi/v1/img2img`, supply the original in `init_images` and the style example in argument 2. The legacy four arguments select Style. To use another mode, pass the same arguments as txt2img with the mode at position 8. Omitted modes default to Character on txt2img and Style on img2img.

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

The API key remains **SnapRef Character** for compatibility. The optional eighth argument selects **Character** (default), **Style**, **Character + Style**, **Multiple Characters** or **Advanced Mix**. With a single Style reference, send

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0, null, null, null, "Style"]}
    }

For independent sources and strengths use the following argument order. Replace the image placeholders with base64.

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<character>", 0.5, 1.0, null, null, null, "Character + Style", "<style>", 0.85, null, null]}
    }

Pass both strengths explicitly in arguments 3 and 10. For **Identity focused**, change them to 1.0 and 0.35 respectively. Argument 4 is fidelity. Slots 5–7 are ignored in combined mode. Optional arguments 11 and 12 add a character and style example respectively. The API also accepts Mix as an alias. For ComfyUI Advanced choose Mix with roles char,style,char,style, style_share -1, global strength 1, the same independent strengths and fidelity, background kept and separate characters off. Assign the primary images to slots 1 and 2. ComfyUI Character & Style reads each source for both roles.

In single modes append up to three more base64 images after fidelity. For example, [true, "portrait", 1, 1, "three-quarter", "back", null] uses three images once the placeholders are replaced. The primary image is required when its weight and role strength are active. Empty extra slots are skipped. For ComfyUI comparisons, use the matching mode in Advanced with separate characters off, background kept and equal weights. Use one output per job for comparisons. Avoid other block replacements and native reference conditioning. Masking and inpainting are outside this version. See [validation](validation.md) and the [adapter-off baseline](baseline.md).

For Multiple Characters, keep the same txt2img script key. Argument 2 is the first portrait, 3 is character strength, 4 is fidelity and 8 is the mode. Arguments 13–15 are portraits 2–4, 16 is the optional shared style image and 17 is its strength. Supply base64 images. For example, two people with the Conversation preset and optional style use

    {
      "SnapRef Character": {"args": [true, "<person 1>", 0.75, 1.0, null, null, null, "Multiple Characters", null, 0.85, null, null, "<person 2>", null, null, "<style>", 0.85]}
    }

## Optional arguments in v1.2.0

Positions below are **one-based**. Arguments 1–17 keep their previous order. Omit trailing options to use their defaults. Send numeric weights from 0 to 2, using 1 for unused placeholders.

| Positions | Values in order |
| --- | --- |
| 18–21 | Weights for primary and views 2–4 (images 2, 5, 6, 7) |
| 22–24 | Weights for Style, extra Character, extra Style (9, 11, 12) |
| 25–28 | Weights for people 2–4 and shared Style (13–16) |
| 29–32 | Advanced Mix roles for primary and views 2–4. Defaults are Character, Style, Character, Character |
| 33 | Advanced Mix separate characters, default false |

Choose **Advanced Mix** in argument 8. The legacy **Mix** alias still selects Character + Style. Use **Character**, **Style** or **Both** for each Advanced Mix role. The example pools two character views with weights 1 and 0.5 and uses a separate Style source. Supply real base64 data in place of the placeholders.

    "alwayson_scripts": {
      "SnapRef Character": {"args": [
        true, "<portrait>", 0.5, 1.0, "<side>", "<style>", null, "Advanced Mix",
        null, 0.85, null, null, null, null, null, null, 0.85,
        1, 0.5, 1, 1, 1, 1, 1, 1, 1, 1, 1,
        "Character", "Character", "Style", "Character", false
      ]}
    }

Each active Both input counts as one read for each enabled role. Maximum four reads. A zero weight skips the input. Relative weights apply per key and each role's strength is multiplied by its highest active weight. See [controls](controls.md#advanced-mix-and-picture-weights).

## Global strength in v1.3.0

Optional argument **34** (one-based) is a number from 0 to 2. Its default is 1. Append it immediately after the Separate characters flag in the complete v1.2.0 example. At 0 the adapter is bypassed. At 0.5 all active role gains are halved. Existing shorter calls keep their argument order. The original four img2img arguments keep their positions.

The reference library is browser-local. For API jobs, continue sending pictures and settings directly. A preset name alone cannot load pictures into an API request.

## Adapter and masks

Append optional arguments after global strength on either endpoint. Positions are one-based.

| Position | Value |
| --- | --- |
| 35 | `FP8` (default), `FP32` or `Ref Fast v2` |
| 36 | Keep (default), Transparency, Manual or Remove |
| 37–40 | Primary mask and masks for views 2, 3 and 4 |
| 41 | Extra character view mask in Character + Style |
| 42–44 | Masks for people 2, 3 and 4 in Multiple Characters |
| 45 | Optional [regional mapping](regional-prototype.md) or an empty string |
| 46 | Character + Style source. Use an empty string for separate pictures, `image` for the primary character picture or `style` for the primary style picture |
| 47 | Optional character mask for a shared `style` source |

Sharing reads the selected picture and its weight for both roles. Character and Style strengths stay independent. A shared `image` source uses the primary mask in argument 37. Style always reads the full picture. When using regions, map the selected slot (`image` or `style`). Extra views stay role-specific. Earlier requests with no shared source keep separate pictures.

For `Ref Fast v2`, set mode to `Character` and supply exactly one active portrait. Leave regional assignments off. Strength, global scale and the active picture weight multiply. Fidelity is binary for this adapter. At 1 only positive rows read the reference. Below 1 both branches read it at full strength. Reference conditioning runs for the entire schedule at a 0.5 MP reference limit. Keys are reused within a sampling request. Each new request rebuilds them. The optional Turbo LoRA is loaded separately by Forge.

Use base64 grayscale PNGs at the reference dimensions, with white marking the area to exclude. Use null placeholders for unused masks. Example suffix starting at position 34 is `[1, "FP8", "Manual", "<base64 mask>"]`. Keep the img2img request itself unmasked. Metadata lists retained keys in read order.
