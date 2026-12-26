# Controls and workflows

Clear **Enable** before switching away from MOSS Image Base. You can leave portraits loaded. For four references, start with batch size one. See [LoRA, checkpoint and VRAM tests](validation.md#compatibility-and-stability) and the [100-generation stability test](validation.md#100-consecutive-generations) for measured peaks and limits.

Open **txt2img → SnapRef MOSS**, check **Enable**, then choose one mode. Drop or paste your primary reference. The status line shows the mode, count and fitted dimensions.

- **Character** guides identity and costume. Start with a clear portrait, then add complementary views of the same person. Character can also carry over the art style of the portrait. Try Strength 0.5 if you want more freedom in the rendering.
- **Style** guides linework, shading and color. Describe the target subject and composition explicitly. Details from the source may carry over. Use examples with a consistent rendering style.

- **Character + Style** uses separate inputs. Put the character on the left and a rendering example on the right. The default blend uses Character 0.5 and Style 0.85. Choose **Identity focused** for Character 1.0 and Style 0.35 if hair or costume details drift. **Reset to blend** restores the default. Both presets set Fidelity to 1. Each mode remembers its slider values while the panel stays open. Fidelity affects both. Set either strength to zero to ignore that side completely.

**Enable** controls all modes. Turning it off bypasses SnapRef and keeps your images loaded. The primary image carries over between modes. In combined mode it serves as the character even if it was previously used for Style. Replace it if needed. Hidden slots from other modes are ignored. By default the background stays visible and transparency becomes white.

Open **Additional references** to add up to three more images in a single mode, or one extra per role in combined mode. A primary image is required for each active role unless its weight is zero. By default, each view uses its own fitted size and equal weight per key. Each extra full-size view adds about 1 GiB of KV data plus working memory. Clearing extras preserves the primary images. Collapsing the section leaves its images active.

- In Character or Style alone, start with both sliders at 1. Describe the visible outfit, hair, expression and camera angle.
- In either standalone mode, **More freedom** sets strength to 0.5 and fidelity to 1. Try this if the portrait dominates the pose. It can also weaken costume and hair details.
- **Fidelity** controls how selectively the reference guides the positive branch under CFG. Lower it for a looser match. **Reset sliders** restores the standalone defaults.
- Uncheck the box or set all active strengths to zero for plain generation. Output metadata records the active settings, view count, grids and short RGB digests in slot order. Supply the same images again to reproduce a run.

## Reference library

In **txt2img**, open **Reference library**. Presets store the current mode’s pictures, empty slots, weights, strengths, Fidelity and global multiplier. Advanced Mix also stores roles and Separate characters. The prompt, model, LoRAs, seed and Enable are independent. Whole-image img2img has its own Style input.

- **Add pictures** by dropping several PNG, JPEG or WebP files onto the library drop area or clicking it. Empty slots fill in order. Existing images stay in place. Open the additional slots to check the result. In Character + Style, the order is Character, Style, extra Character and extra Style. In Multiple Characters the shared style is last. The four-read limit still applies.
- **Swap** moves the pictures and their weights. In Advanced Mix their roles travel too. Other modes retain their fixed roles. Swap with an empty position to move a picture.
- **Clear all pictures** clears every txt2img slot, including hidden ones, and resets picture weights. Saved presets stay available.
- **Save current mode** creates a named snapshot. Confirm before replacing one. **Load** replaces that mode’s slots, including the primary image shared between modes. **Delete** removes the saved copy.
- **Export** writes a JSON file with embedded pictures. **Import** saves and loads it. A file can contain private artwork. Share it only with people who should have those images.

Presets use IndexedDB. Different browsers, profiles, ports and hostnames have separate libraries. Your local address and LAN IP can show different lists for the same Forge server. Private browsing, site-data cleanup and browser storage limits can affect persistence. Keep exported backups. Pictures still go to your Forge server for processing, just like a regular upload. The extension does not create a shared server library. Presets are limited to 64 MiB of JSON and 24 MiB per encoded picture before base64. Large images can exceed the limit after conversion to PNG.

### Managing presets

The heading identifies the current setup. Selecting a different saved name previews its pictures without loading them. **Rename**, **Duplicate**, **Delete** and **Export** act on the selected saved copy. Save any changes to the working setup separately. A change indicator warns before loading over edits. The indicator tracks editing actions, so manually undoing a change may leave it visible.

The numbered strip below the swap selectors shows the current slots, including empty positions. Drag a thumbnail onto another slot to swap them. The selectors and **Swap** button offer the same operation without dragging.

**Export all** saves a single library JSON. **Import library** merges it with presets in this browser. Confirm before replacing matching names. The whole file must pass validation before anything is saved. The limit is 256 MiB per library backup. Export individual presets if your library is larger. Imported pictures are checked by the connected Forge server. Only import files you trust.

Presets must fit the active four-read budget. A Both card counts twice when both strengths are nonzero. A zero-weight picture uses no reads. To save four people with a spare style picture, turn the shared style strength down to zero.

## PNG Info recovery

1. Save the original reference pictures in one or more presets in this browser. Names and preset modes can differ from the original job.
2. In **PNG Info**, upload the generated PNG and choose **Send to txt2img**. Forge handles the ordinary generation parameters.
3. Open **SnapRef MOSS → Reference library**. Choose **Restore PNG references** and check **Enable** before generating. Sending the prompt alone leaves the reference setup untouched.

SnapRef matches active pictures by their short RGB fingerprints and checks them before loading. The same portrait used for Both restores as one card. A missing fingerprint leaves the current pictures in place. Save the matching original in a preset and retry. If a PNG lacks the required fields, use a saved preset instead.

Recovery targets txt2img PNGs with SnapRef card metadata from v1.2.0 or later. Older files without the global field default to 1. Inactive slots and muted pictures are not recorded. The PNG does not contain the source pictures, private file paths or saved preset names. Cropping, resizing or changing the RGB pixels can break a match. This workflow does not restore the img2img source or guarantee matching output across models.

## Global strength

Open **Advanced settings**. This multiplier persists across modes and applies after the role strengths and picture weights. For example, Character 1 and Style 0.8 at global 0.5 give effective strengths of 0.5 and 0.4 with neutral picture weights. Set global strength to 0 for a bypass, 1 for normal operation or up to 2 to amplify both roles. High combined values can distort the result. The mode-specific reset buttons leave global strength alone.

## Advanced Mix and picture weights

**Picture weight** is available in every mode. Start at **1**. Reduce a secondary view to **0.5** if it overrides the main outfit. Set it to **0** to ignore it without clearing the upload. Weights range from 0 to 2.

**Advanced Mix** gives each of four pictures its own role. Try this first.

1. Put the pilot portrait in Reference 1 as **Character**. Set Reference 2 to **Style** and add the knight.
2. Add a second pilot angle in Reference 3 as **Character**. Start at Character **0.5**, Style **0.85**, Fidelity **1**.
3. Leave **Separate characters** off to combine views. Turn it on for distinct people, with one Character or Both picture per person. Describe positions in the prompt.
4. Try **Both** to use a single picture for identity and finish. It counts twice when both strengths are active. For repeatable results keep the same slot arrangement. Uploading the picture twice in separate roles can give a slightly different render. Two Both images fill all four reads. Zeroing a role strength frees its reads. Check the status line before generating.

Weights change the balance within a role. The largest active weight in each role also multiplies that role's strength. With Character strength 0.5 and weights 1 and 0.5, the effective strength stays 0.5. With weights 2 and 1 the balance stays the same and the effective strength rises to 1. For a Both picture the same weight participates in each role. To adjust each role independently use the strength sliders.

The first image and its weight carry across modes. Character, Style and Advanced Mix also share the three extra views and their weights. Collapsed views remain active. **Reset picture weights** restores the four Advanced Mix weights to 1. Switching a role or lowering a weight can still change the framing, expression or clothing. Character can also carry style.

## Multiple Characters

Select **txt2img → SnapRef MOSS → Multiple Characters**. Upload a different person in each of the first two slots. Use **More characters** for up to two more. For several views of one person use Character mode instead. The first portrait is shared with the other modes. Extra portraits and the shared style belong only to this mode.

- Start at Character 1 and Fidelity 1. Describe each person’s position, hair and costume in the prompt. Upload order does not assign screen positions.
- **Character bleed** can occur even when the lineup is correct. Inspect faces, ears, hair, accessories and clothing at full size. Describe each person’s position and distinctive traits together. If a trait transfers, try a different seed or lineup. The ⓘ Character bleed tooltip summarizes these checks.
- **Conversation** sets Character 0.75, Fidelity 1 and shared style strength 0.85. For eye contact try “two opposing profiles, pilot on the left facing right, knight on the right facing left, their eyes meet.” Keep distinct visual cues for each person.
- An optional **Shared style** image guides the entire scene. Leave it empty or set its strength to zero to skip style. The four-image budget allows three people plus one style or four people alone. Extra portraits stay active when collapsed.
- **Reset sliders** restores 1 / 1 / 0.85 and keeps images loaded. Character strength zero bypasses this mode entirely.
- For ComfyUI Advanced use **Separate characters** with Character mode or Mix, one char role per portrait followed by style if present, style_share -1, global strength 1 and independent strengths. Keep the background and input order unchanged. Review facial features, eyelines and wardrobe individually.

## Character background

Choose an adapter and background separately in each tab. FP8 and Keep are the defaults. A txt2img preset includes both choices and manual masks when Manual is active. PNG Info recovery for masked images needs matching masked pictures in your saved library.

| Setting | Character reads |
| --- | --- |
| Keep | Use the whole picture, compositing transparency onto white. |
| Transparency | Use existing alpha. Opaque pictures keep their full background. |
| Manual | Upload a same-size grayscale image for at least one active character. White excludes and black keeps. Other portraits use their alpha if present. |
| Remove | Prefer alpha. On opaque images run [local CPU segmentation](install.md#optional-files). Missing dependencies stop generation. |

Character masks filter the reference after encoding. A 16 × 16 block must average at least 50% foreground to participate. Thin details can disappear. If no foreground remains, check the mask polarity. Style reads the full original, even on a Both card. These controls leave the img2img source and output canvas untouched.

## Whole-image style transfer

Choose any SnapRef v4 mode for whole-image img2img. Ref Fast v2 uses Character mode only. Forge denoising controls how much the original changes. SnapRef strengths adjust the influence of references independently. The following example uses Style.


The panel is available only on the standard **img2img** subtab. Switching to Sketch, Inpaint, Inpaint sketch, Inpaint upload or Batch hides the panel and turns off its guidance. Returning to img2img restores the previous Enable state, reference and sliders in the same browser session. API clients must still disable SnapRef for masked requests.

1. Select MOSS Image Base. Set **[Moss-Image] Reference Method** to **Disable**. The native edit modes use a separate reference path.
2. Put the original in Forge’s standard **img2img** tab. Match its aspect ratio and describe the original subject, pose and setting in the prompt.
3. Open **SnapRef MOSS → Style**, check **Enable** and drop a rendering example into **Style reference**. Start with Style strength 1 and Fidelity 1.
4. Use Forge’s **Denoising strength** to control how much of the source is redrawn. Start at 0.45 for small changes. Try 0.65–0.75 for a stronger effect. At 1 the original composition can disappear.
5. Hold seed and denoise fixed while tuning Style strength. Reduce it if features from the style example leak in. Disable SnapRef or set strength to zero to compare plain img2img. Reset style sliders leaves denoise unchanged.

For a ComfyUI comparison, enable Forge’s **During img2img, do exactly the number of Steps the slider specifies**. Use the same seed, steps, sampler, schedule and denoise. Connect the VAE-encoded original to KSampler and the style example to SnapRef Advanced in Style mode. Use the same VAE in both paths.

## Ref Fast v2 in img2img

1. Load **MOSS Image Base**. Open the standard **img2img** tab and set **[Moss-Image] Reference Method** to **Disable**.
2. Put the scene to redraw in Forge's source box. In **SnapRef MOSS**, enable **Ref Fast v2**, choose **Character** and add one portrait of the intended subject. Start with strength and fidelity at 1 and background set to Keep.
3. Set **Denoising strength** in Forge. Describe the desired pose and expression. Name important hair, ears, accessories and clothing colors if they differ from the source.

| Denoising | What to look for |
| --- | --- |
| 0.45 | Preserve an existing pose and face. Clothing and hair usually stay close to the source. |
| 0.65 | Try this for an existing character. Check facial detail, expression and the silhouette of the original. |
| 0.85 | Try this for a character or outfit change. Check framing, background, expression and head angle for drift. |

These are starting points from four scenes with 20 effective Euler Simple steps. Forge's fixed-step img2img setting affects the number of steps actually run. You can compare the adapter on and off at the same seed and denoising to isolate what it contributes. Keep the source and portrait separate. The extension hides and suspends guidance on masked tabs.
