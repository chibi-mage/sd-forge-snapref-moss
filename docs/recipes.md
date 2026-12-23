# Reproduce the examples

[Return to the illustrated overview](../README.md) · [Control reference](controls.md) · [API](api.md)

Download the full-size PNGs linked below. The generation text was removed from the files. Use the prompts on this page instead of PNG Info.

All eight Forge outputs use seed **197162**, Euler with Simple scheduling, 28 steps, CFG 4, shift 5, CPU noise, SLG single layer 22 from 0 to 1, batch size one and no LoRAs. The tested checkpoint was MOSS Image Base INT8 ConvRot with Qwen3.5 9B INT8 ConvRot and Flux2 VAE. Fidelity was 1. Keep Hires. fix off. Other builds and hardware can produce different pixels.

## Pilot portrait

An anime waist-up illustration of one adult woman, head fully in frame. She has medium brown skin, freckles across her nose and cheeks, amber eyes, thick teal eyebrows and a short asymmetrical teal bob with bangs. She wears brass aviator goggles on her head, a bright orange knotted scarf and a navy double-breasted pilot jacket with white piping, gold buttons and a small gold wing badge. Three-quarter view at eye level. She turns slightly to the right and smiles warmly at the viewer, lips closed. Bright sky and distant clouds behind her.

**Negative prompt**

text, watermark, split screen, duplicate, bad hands, extra limbs, photo, green background, white background

Use **768 × 1024** and clear additional slots. Keep the prompt fixed for the first four examples.

| Output | Primary input | Other input | Strength |
| --- | --- | --- | --- |
| [Plain MOSS](examples/plain.png) | Disabled | — | — |
| [Character](examples/character.png) | [Pilot](examples/pilot.png) | — | 1 |
| [Style](examples/style.png) | [Knight](examples/knight.png) | — | 1 |
| [Character + Style](examples/blend.png) | [Pilot](examples/pilot.png) | [Knight](examples/knight.png) in Style | 0.5 and 0.85 |

For the two **img2img** runs use this same portrait prompt. Load the [original](examples/original.png) into img2img and the [knight](examples/knight.png) into SnapRef Style. The original is a separate ComfyUI MOSS generation and differs slightly from the plain Forge control. Set the native MOSS reference method to Disable, use Style strength 1 and enable **During img2img, do exactly the number of Steps the slider specifies**. Change only denoising strength between [0.45](examples/subtle.png) and [0.75](examples/strong.png).

## Multiple Characters

Use **1152 × 832**, Character strength 1 and no shared Style. Upload the [pilot](examples/pilot.png) first and [knight](examples/knight.png) second for both runs. The written positions change.

## Pilot on the left

An anime illustration of exactly two adult women together in a single scene. Waist up, landscape framing, both faces fully visible. On the left is a brown-skinned adult pilot with freckles, amber eyes, a short teal bob, brass goggles on her head, an orange scarf and a navy double-breasted pilot jacket with white piping. On the right is a fair-skinned adult elf knight with long blonde twin ponytails, straight bangs, pointed ears, blue eyes, olive-green metal shoulder armor and a dark blue sleeveless tunic. They stand shoulder to shoulder on an airship deck under a blue sky. Both face the viewer. The pilot grins confidently. The elf looks serious.

**Negative prompt**

text, watermark, split screen, panels, extra person, twins, duplicate, merged bodies, malformed hands, photo

## Pilot on the right

An anime illustration of exactly two adult women together in a single scene. Waist up, landscape framing, both faces fully visible. On the left is a fair-skinned adult elf knight with long blonde twin ponytails, straight bangs, pointed ears, blue eyes, olive-green metal shoulder armor and a dark blue sleeveless tunic. On the right is a brown-skinned adult pilot with freckles, amber eyes, a short teal bob, brass goggles on her head, an orange scarf and a navy double-breasted pilot jacket with white piping. They stand shoulder to shoulder on an airship deck under a blue sky. Both face the viewer. The pilot grins confidently. The elf looks serious.

**Negative prompt**

text, watermark, split screen, panels, extra person, twins, duplicate, merged bodies, malformed hands, photo
