# Forge API

Start Forge with `--api` and select the MOSS checkpoint, text encoder and VAE first. Use base64 image bytes or a data URL. Local file paths are unsupported.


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

The API key remains **SnapRef Character** for compatibility. The optional eighth argument selects **Character** (default), **Style**, **Character + Style** or **Multiple Characters**. With a single Style reference, send

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<base64 PNG>", 1.0, 1.0, null, null, null, "Style"]}
    }

For independent sources and strengths use the following argument order. Replace the image placeholders with base64.

    "alwayson_scripts": {
      "SnapRef Character": {"args": [true, "<character>", 0.5, 1.0, null, null, null, "Character + Style", "<style>", 0.85, null, null]}
    }

Pass both strengths explicitly in arguments 3 and 10. For **Identity focused**, change them to 1.0 and 0.35 respectively. Argument 4 is fidelity. Slots 5–7 are ignored in combined mode. Optional arguments 11 and 12 add a character and style example respectively. The API also accepts Mix as an alias. For ComfyUI Advanced choose Mix with roles char,style,char,style, style_share -1, global strength 1, the same independent strengths and fidelity, background kept and separate characters off. Assign the primary images to slots 1 and 2. ComfyUI Character & Style reads each source for both roles.

In single modes append up to three more base64 images after fidelity. For example, [true, "portrait", 1, 1, "three-quarter", "back", null] uses three images once the placeholders are replaced. The primary image is required when active. Empty extra slots are skipped. For ComfyUI comparisons, use the matching mode in Advanced with separate characters off, background kept and equal weights. Use one output per job for comparisons. Avoid other block replacements and native reference conditioning. Per-view weights, masking and inpainting are outside this version. See [validation](validation.md) and the [adapter-off baseline](baseline.md).

For Multiple Characters, keep the same txt2img script key. Argument 2 is the first portrait, 3 is character strength, 4 is fidelity and 8 is the mode. Arguments 13–15 are portraits 2–4, 16 is the optional shared style image and 17 is its strength. Supply base64 images. For example, two people with the Conversation preset and optional style use

    {
      "SnapRef Character": {"args": [true, "<person 1>", 0.75, 1.0, null, null, null, "Multiple Characters", null, 0.85, null, null, "<person 2>", null, null, "<style>", 0.85]}
    }
