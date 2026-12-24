# Controls and workflows

Clear **Enable** before switching away from MOSS Image Base. You can leave portraits loaded. For four references, start with batch size one. See [LoRA, checkpoint and VRAM tests](validation.md#compatibility-and-stability) and the [100-generation stability test](validation.md#100-consecutive-generations) for measured peaks and limits.

Open **txt2img → SnapRef MOSS**, check **Enable**, then choose one mode. Drop or paste your primary reference. The status line shows the mode, count and fitted dimensions.

- **Character** guides identity and costume. Start with a clear portrait, then add complementary views of the same person. Character can also carry over the art style of the portrait. Try Strength 0.5 if you want more freedom in the rendering.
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

The panel is available only on the standard **img2img** subtab. Switching to Sketch, Inpaint, Inpaint sketch, Inpaint upload or Batch hides the panel and turns off its guidance. Returning to img2img restores the previous Enable state, reference and sliders in the same browser session. API clients must still disable SnapRef for masked requests.

1. Select MOSS Image Base. Set **[Moss-Image] Reference Method** to **Disable**. The native edit modes use a separate reference path.
2. Put the original in Forge’s standard **img2img** tab. Match its aspect ratio and describe the original subject, pose and setting in the prompt.
3. Open **SnapRef MOSS · Style transfer**, check **Enable** and drop a rendering example into **Style reference**. Start with Style strength 1 and Fidelity 1.
4. Use Forge’s **Denoising strength** to control how much of the source is redrawn. Start at 0.45 for small changes. Try 0.65–0.75 for a stronger effect. At 1 the original composition can disappear.
5. Hold seed and denoise fixed while tuning Style strength. Reduce it if features from the style example leak in. Disable SnapRef or set strength to zero to compare plain img2img. Reset style sliders leaves denoise unchanged.

For a ComfyUI comparison, enable Forge’s **During img2img, do exactly the number of Steps the slider specifies**. Use the same seed, steps, sampler, schedule and denoise. Connect the VAE-encoded original to KSampler and the style example to SnapRef Advanced in Style mode. Use the same VAE in both paths.
