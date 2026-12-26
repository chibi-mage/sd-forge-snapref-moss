# Implementation and validation plan

## Reference environment

- Forge Neo revision inspected locally — `2900d594`. Recheck the target checkout before implementing hooks.
- ComfyUI 0.44.0, SnapRef node 4.1.0, [upstream revision](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b).
- Adapter — `snapref_moss_v4_fp8.safetensors`, SHA-256 `b8ab715273184e04524ac20be11fde44883d8a54acb3a330a5953fae3584eae9`.
- MOSS Base INT8 ConvRot, Qwen3.5 9B INT8 ConvRot, Flux2 VAE. Record exact hashes and dependency versions per run.

## 1. Measure the baseline

Use one locally owned portrait and a fixed prompt. Keep private inputs and all generated data under an ignored directory such as `.local/`. Use 768 × 1024, batch one, 28 steps, Euler simple, CFG 4, SLG single block 22 throughout and no LoRAs.

First compare Forge and ComfyUI without the adapter. Match noise, sigmas, shift, text conditioning, VAE and precision. Check the penultimate sigma setting. The reference graph draws CPU float32 noise of shape `(1, 128, 64, 48)`. Capture the noise and first denoiser output if the images diverge. A shared seed alone cannot establish parity.

## 2. Prototype Character mode

Inspect `backend/nn/moss_image.py` for `preprocess_refs`, per-block `ref_kv` and the single-block replacement hooks. Verify the upstream encoder and reader contracts, including CFG rows and SLG. Native reference support does not establish compatibility with the adapter.

Use a request-scoped model clone. Avoid global patches and persistent caches in the first prototype. Verify reference resizing, alpha handling, latent dimensions and attention key counts. Compare the first conditioned prediction before comparing final images.

## 3. UI and API

Provide matching controls for one image, explicit background handling, strength and fidelity. Start at 1.0 for both. Zero strength bypasses the adapter. Reject incompatible models or missing inputs with an actionable error. Do not silently drop conditioning. Record configuration and input digest without storing reference bytes or private paths in output metadata.

## 4. Acceptance

- Run four matched outputs per case, crossing Forge and ComfyUI with the adapter off and on. Review the four before starting the next case.
- Test generic and descriptive prompts, two seeds, a smile, a strict profile, closed-eye laughter and an over-the-shoulder view. Compare strength 0.5 on profiles.
- Score identity and shot compliance separately. Track asymmetry, clothing details, gaze and angle. Keep failed cases as evidence.
- Log cold and warm timings, peak VRAM, image differences and baseline drift. Use blind visual review for near matches. Report limitations before claiming parity.
- Test off → on → off, changed references, cancellation, exceptions and switching to a different checkpoint family. Verify cleanup and unchanged disabled behavior via UI and API.

Proceed to additional modes only after the Character comparison is reviewed. Preserve upstream notices and review redistribution terms before incorporating any upstream source.

## Character trial on Forge Neo 2900d594

The single-portrait build was exercised in a separate Forge data directory using the baseline environment. Twelve matched prompts and seeds were run with the adapter off and at strength 1, plus two profile repetitions at strength 0.5. Fidelity was 1, background kept. Across 14 enabled pairs the median of the per-image RGB mean absolute errors was 10.28/255. Across 12 disabled pairs it was 5.44/255. Human review is pending. Results are visually close with shared failures on strict profiles, expressions and reverse angles. Exact cross-engine equivalence is unproven.

Warm enabled requests took a median 13.22 seconds on a 16 GB RTX 4080. The first request took 210 seconds under competing VRAM use. Avoid using that outlier to estimate cold start. No isolated peak VRAM or first conditioned tensor was measured.

The browser test covered portrait upload, status, preset, reset and disable. API tests covered reference changes, fidelity 0.5, a missing portrait, zero strength, interruption at step 3 and subsequent plain generation. Run the following with six outputs using the same settings and seed.

    python tools/check_controls.py before.png enabled.png after.png zero.png swapped.png lower_fidelity.png

The disabled and zero-strength images matched the prior plain baseline exactly, including after interruption. A missing portrait failed explicitly. Switching model families and interactions with additional block replacement extensions remain unverified.

## Multiple views of one character

Tested the same environment with two seeds, six held-out shots and eight matched pairs. Each run used the first two, three or four views from a fixed ordered list. The original portrait was followed by a three-quarter smile, a rear turn and a laugh from the preceding single-reference study. All outputs used the same settings as the single-view test. ComfyUI Advanced used Character mode with multi_character false, background kept and all weights at 1.

| Views | Pairs | Median pair RGB error / 255 | Forge seconds per request |
|---|---:|---:|---|
| 2 | 4 | 7.01 | 60.50 cold, 15.59, 21.14, 18.37 |
| 3 | 2 | 10.19 | 30.36, 24.68 |
| 4 | 2 | 19.96 | 25.69, 19.01 |

These are observations on different prompts and a small sample. The cache alone used about 2, 3 and 4 GiB respectively in ComfyUI. Both engines recovered missing hair and costume details with two views. Both missed strict profile. One closed-eye expression worked only in Forge with three views. Pixel equality between engines is not a release criterion.

Browser checks covered adding each view, counts from one through four, clearing just the extra views and resetting sliders. A four-argument legacy request reproduced its archived single image exactly. Moving the second image to slot four with two empty slots also preserved every RGB value. Repeat these checks after changes to the reference encoder or argument order.

## Style and universal Enable

Forge Neo 2900d594, same baseline stack and sampler. Compare Advanced Style with background kept, strength and fidelity both 1. The full v4 adapter supplies Style. The Character subset remains the default. The UI title is SnapRef MOSS and the API title stays SnapRef Character.

Four fresh ComfyUI pairs tested a cross-subject reference without LoRAs. Three archived style requests and one off control used three model-only LoRAs. Seven active pairs had a median per-image RGB mean absolute difference of 10.41/255. Fine costume details differed. Both engines could weaken a requested closed-eye expression. All Style renders here used one image. Multiple inputs were tested in the UI only for Style.

The cold Forge render took 105.5 seconds with low VRAM warnings. Subsequent active requests took 14.2–19.1 seconds. These are local observations with no guarantee for other hardware or concurrent workloads.

Confirmed exact decoded RGB matches for disabled Style with an image loaded, zero strength against a plain baseline, and the four-argument legacy Character request against its archived render. Browser checks covered changing mode, switching Enable off and on, keeping the primary image and clearing extra references. The subsequent combined-mode trials are documented below.

## Separate Character + Style references

Compared ten fresh pairs across three seeds, using the same stack and sampler as the earlier Character trial and no LoRAs. In Advanced Mix set style_share to -1 and global strength to 1. All matched cases used one image per role and fidelity 1. Two smile seeds covered (1, 0.35), (1, 0.85) and (0.5, 0.85). A laugh and rear turn used (1, 0.35). A second character tested (0.5, 0.5) against (1, 0.35).

Median per-image RGB mean absolute error was 12.25/255. Forge took 57.6 seconds cold and 15.5–21.8 seconds warm on the trial machine. These are visual comparisons. The engines differed in small clothing and prop details. Lowering identity strength increased the influence of the rendering example. Equal strengths lost important costume features on one subject. Closed eyes remained difficult.

A Forge-only four-input smoke test completed in 26.5 seconds and recorded two active references per role. Browser checks covered the mode switch, separate upload slots, clearing optional examples, slider resets, retained inputs and disabling. A missing active style input failed with an actionable error.
The combined requests at (1, 0), (0, 1) and (0, 0) exactly reproduced the decoded RGB of prior Character, Style and plain renders respectively. The legacy four-argument request also matched Character exactly.

## Four-reference comparison and preset selection

We compared eight matched Forge and ComfyUI pairs with two character views and two style examples. Four shots used both strength pairs, with the same seed across engines for each shot. The trials used seeds 8701426 and 197162, 768 x 1024, Euler Simple, 28 steps, CFG 4, shift 5 and no LoRAs.

Visual review favored Character 0.5 and Style 0.85 for combining identity and finish. Character 1.0 and Style 0.35 remains available as **Identity focused** for closer costume matches. Check closed eyes and strict profiles in both engines.

A separate Forge browser test verified the new default with an older saved style strength of 0.35, the preset and reset buttons, and independent slider recall across modes.

## Character strength and whole-image trials

Four Forge comparisons used the same portrait, prompts, seeds and Fidelity 1 as the archived Character renders. With 0.8 the laugh was wider and the rear jacket simpler. At 1.0 more uniform details survived in the smiling and surprised views. Neither achieved a strict profile. Keep 1.0 as the default pending broader review. Try 0.8 for expressions.

The installed ComfyUI Advanced node worked with a VAE-encoded whole image in place of the empty latent. Four renders compared Style off and on at denoise 0.45 and 0.75 with a separate style reference, strength 1, fidelity 1 and seed 197162. The higher denoise showed the clearer finish change. This verifies the ComfyUI path only. The following milestone covers Forge.


## Forge whole-image img2img Style

Eight paired tests on two illustrated inputs with one shared style example, seeds 197162 and 8701426, 768 × 1024, Euler Simple, 28 actual steps, CFG 4, SLG 22 and no LoRAs. Native MOSS reference mode was disabled. Five Style pairs and three plain controls covered denoise 0.45, 0.65, 0.75 and 1.0. At 0.65 we tested strengths 0.6 and 1 at fidelity 1.

Median per-pair RGB MAE across all eight pairs was 2.19/255. Styled pairs below full denoise ranged from 1.69 to 3.23. At 1.0 the cross-engine difference was 6.74. Swapping only the source image at 1.0 yielded identical Forge pixels, so use less denoise to preserve composition. These are limited comparisons with a single character.

With an uploaded reference, disabled and zero-strength runs omitted adapter metadata. Their RGB MAE versus the plain Forge control was 1.74 and 1.69 respectively. The installed Flux2 VAE samples the source posterior, a possible source of variation. Exact bypass pixel parity was not established. Browser checks covered upload, enable, missing reference, help, slider reset, disable and independent txt2img controls. Masked workflows and native edit modes are unsupported.

## Multiple Characters

Compared 12 two-person Forge renders to archived ComfyUI Advanced outputs across two seeds. Replayed the original prompts, input order and references with the v4 multi-person weights, 1152 × 832, 28 Euler Simple steps, CFG 4, SLG 22, Fidelity 1 and no LoRAs. Character strength was 1 or 0.75. Five cases also used a shared style example at 0.85. The median per-pair RGB MAE was 13.45/255 (range 6.88–31.66). The largest difference involved framing and costume details in a styled portrait. The facing directions were more reliable with explicit opposing profiles than with three-quarter conversation prompts. Visual agreement does not imply exact parity.

Browser checks covered missing portraits, the two-person preset, optional style, four-slot limit, clearing extra portraits, mode changes, reset, disable and the existing img2img controls. The follow-up below covers three- and four-person renders.


### Three and four distinct people

Eight matched pairs (16 renders) across seeds 197162 and 8701426 used MOSS Base, v4 FP8, 1344 × 768, Euler Simple, 28 steps, CFG 4, SLG 22, Character 1, Fidelity 1 and no LoRAs. Reference order stayed fixed within each group. Prompts specified left-to-right placement. Every frame contained the requested people in the requested order.

- Three portraits. Reversing the outer positions worked. Adding shared Style 0.85 on the second seed brought framing and lighting closer between engines. Both styled outputs gave the elf faint freckles. The tall central figure’s topknot was frequently clipped.
- Four portraits. All slots went to identity. The wider framing improved headroom in some shots. A reversed lineup gave the human warrior pointed ears in both engines. Forge repeated this on another seed with the original order. Clothing and framing also varied.
- Median per-pair RGB MAE was 17.49/255 (range 9.31–39.89). The reversed quartet scored 9.42 despite the shared ear error. Check each person against their portrait independently of engine agreement.

This small sample tests group portraits. It does not establish a bleed rate or a reliable relationship between cast size and error frequency.

## Compatibility and stability

Forge Neo 2.31, RTX 4080 (16,376 MiB), MOSS Image Base INT8, Qwen3.5 9B INT8, Flux2 VAE and SnapRef v4 FP8. Single-image txt2img requests used 28 Euler Simple steps, CFG 4, shift 5, SLG layer 22 and CPU noise. Tests ran in one isolated Forge process.

### Reference count

One character at 768 × 1024, seed 197162, strength and fidelity 1. Each step added one view to the same reference set. The order was 1 → 2 → 3 → 4 → 3 → 2 → 1, then a four-view replay after the LoRA tests.

| Views | First peak (MiB) | Replay peak (MiB) | Exact RGB replay |
| --- | ---: | ---: | --- |
| 1 | 14,560 | 10,884 | Yes |
| 2 | 13,711 | 12,051 | Yes |
| 3 | 14,786 | 13,264 | Yes |
| 4 | 16,014 | 13,979 | Yes |

NVML sampled total device use roughly every 100 ms. Short spikes may be missed. Other desktop activity, loading and offloading affect the readings. Even the cold plain MOSS request reached 15,632 MiB. The first four-view peak left only 362 MiB free. Use batch size one and close other GPU workloads if memory is tight. These numbers cannot establish a minimum VRAM requirement or a fixed cost per view.

### LoRA interaction

At 768 × 1024 and seed 471011, the same prompt ran with SnapRef off and Character on for each of four conditions. These were no LoRAs, a character bundle (0.90), two artist LoRAs (0.36 and 0.05) and all three together. Style also ran with no LoRAs and the full stack. Both modes used one identical reference at strength and fidelity 1.

All ten requests completed with the expected LoRA hashes where applicable. Switching Character on changed the output in every pair, and changing the LoRA mix changed the result with Character active. Style also changed both controls. Hair and costume tracked the portrait even without the character bundle. Small prop details varied. Replaying plain MOSS after removing all conditioning reproduced the original RGB pixels. This covers the tested MOSS LoRAs at one seed.

### Switching checkpoints

MOSS Base → WAI Illustrious SDXL v17 → MOSS Base completed without restarting Forge. A deliberate attempt to run SnapRef on WAI returned HTTP 500 with “Select MOSS Image Base before enabling SnapRef.” With Enable cleared and the portrait still present, WAI reproduced its plain control exactly. After restoring the MOSS checkpoint, Qwen encoder and Flux2 VAE, both plain MOSS and one-view Character reproduced their pre-switch RGB pixels. This was one round trip through the Forge API.

### Group portraits after switching back

All four Multiple Characters replays matched their archived Forge images pixel for pixel. Device peaks were 15,168 MiB for two portraits at 1152 × 832, then 14,957 MiB for three portraits, 14,536 MiB for three plus shared Style 0.85, and 14,507 MiB for four portraits at 1344 × 768. Prompts, seeds and memory residency varied across cases. These runs check reproducibility and do not isolate the cost of adding another character.

Across the session, 28 valid renders finished with no out-of-memory errors. The wrong-model probe was the only intentional rejection. A short single-GPU run cannot rule out long-session memory growth.

## 100 consecutive generations

At commit 2839a6c, one Forge Neo 2.31 API process ran ten identical cycles without restarts, manual cache clearing or request retries. The RTX 4080 and MOSS settings were the same as in the compatibility test. Each cycle included plain MOSS, one through four views of the same character, Character and Style separately with the three-LoRA stack, two people, three people with shared Style and four people. The same archived seeds, references, resolutions and prompts were reused each cycle.

All 100 saved PNGs matched their archived controls pixel for pixel in RGB. Forge reported zero CUDA allocation retries and zero out-of-memory events. The sequence took 40 min 37 s including measurement pauses.

| Memory in MiB | Median of runs 11–40 | Median of runs 71–100 |
| --- | ---: | ---: |
| PyTorch allocated | 5,387 | 5,395 |
| PyTorch reserved | 5,632 | 5,552 |
| Forge dedicated GPU | 5,912 | 5,832 |
| Forge shared GPU | 84 | 84 |
| Forge private bytes | 24,481 | 24,460 |
| Forge working set | 11,025 | 10,679 |
| Device peak per request | 14,188 | 14,162 |

The first cycle included cold loads. Each comparison window covers three complete warm cycles. Forge CUDA statistics and Windows process counters were sampled about one second after each response. NVML measured peak use across the whole GPU at roughly 100 ms intervals during each request. The highest sample was 15,836 of 16,376 MiB on the first four-view request. Keep batch size one on this card.

**No sustained memory growth was observed.** Across cycles 2–10, median PyTorch allocations ranged from 5,376 to 5,403 MiB. At the identical four-person endpoint, allocation fell from 5,392 MiB at generation 20 to 5,371 MiB at generation 100. It remained at 5,371 MiB after a minute idle, with 5,784 MiB of dedicated GPU memory still in use by Forge. This test covers a fixed set of repeated inputs on one GPU. It cannot rule out growth with unique references, other extensions, longer sessions or different hardware.

## Clean extension installation and recovery

Tests ran on Windows with Forge Neo 2.31 at 2900d594, its existing Python environment and the existing checkpoint, encoder and VAE directories. Each trial used an empty data directory, a private model root and SnapRef as the only third-party extension. The first checkout came directly from GitHub at 7f50610. Follow-up trials used clean checkouts with the fixes applied. This covers a fresh extension install on a working Forge setup. Installing Forge or CUDA from scratch is outside this test.

### Troubleshooting

| Symptom | Action |
| --- | --- |
| Adapter missing | Put the v4 FP8 file in the folder shown in the panel. The active model root may differ from the Forge installation folder. |
| Invalid or incomplete adapter | Finish the download, compare its SHA-256 with the digest at the top of this document and replace the file if necessary. Change a panel input to refresh the status or retry generation. |
| Invalid reference encoding | For API calls, send the base64 image bytes or an image data URL. File paths are not accepted. |
| Cannot open or decode an image | Re-export the image as PNG or JPEG. Use 16–8192 pixels per side and at most 24 megapixels. |
| Incorrect checkpoint | Clear Enable for other checkpoints. For SnapRef, select MOSS Image Base with Qwen3.5 and Flux2 VAE. |
| Missing inputs | Supply the primary reference for each active role. Multiple Characters requires the first two portraits. |
| Incompatible pass | Turn off Hires. fix. For img2img use a whole image without a mask and set the MOSS reference method to Disable. |

The validator checks the safetensors structure, adapter description and presence of the lam tensor key. A successful header check is cached by path, file identity, size and modification time. This does not verify every tensor or detect arbitrary changes to the payload. Use the published SHA-256 for integrity verification.

Run the offline tests from the repository root with Forge’s Python interpreter using `python -m unittest discover -s tests -v`. The tests use temporary files and require no model weights.

### Results

Both txt2img and img2img registered on startup. The panel started disabled. In the browser, a missing adapter showed its configured folder. With weights installed, a 15-pixel-wide upload showed the size limit, replacing it with a valid portrait restored Ready, and disabling the panel ignored the loaded portrait.

All 13 deliberate errors returned HTTP 500 with a SnapRef-specific explanation through the Forge API. The expected failures were missing and incomplete weights, malformed base64, non-image bytes, an undersized image, missing primary portrait, excessive strength, missing Style in combined mode, missing second character, Hires. fix, an Illustrious checkpoint, a mask and native ai-toolkit conditioning. Disabled and zero-strength requests ignored malformed reference data even when the adapter was absent. Both three-step bypass outputs matched the plain control.

After replacing the incomplete adapter in the running process, the 28-step Character replay matched its archived RGB pixels. WAI Illustrious v17 with SnapRef disabled, Character after switching back to MOSS with a data URL, and whole-image Style at 0.45 denoising also matched their respective 28-step controls. No restart was needed between failures and successful retries.

The original rejection path installed a failing wrapper on a cloned model. During the validation-only trial, Forge logged 33 KModel memory warnings. Rejecting invalid requests at the request-local sampler entry point instead produced zero such warnings across the final run. The count measures log entries, not leaked allocations. Forge still handles model selection and may load a checkpoint before a script can reject a request. The earlier 100-generation test predates this change.

## v1.1.1 img2img tab isolation

Tested with Forge Neo 2.31 (`2900d594`) in an isolated data directory. The test browser loaded Forge's base scripts and styles from the matching standard installation. The extension and generation requests used the isolated instance.

- In light and dark themes, switched from standard img2img to Sketch, Inpaint, Inpaint sketch, Inpaint upload and Batch. The panel disappeared and Enable switched off. Returning restored the image, Strength 0.65, Fidelity 0.8 and the prior Enable state. A manually disabled panel stayed disabled. A separate test exercised Forge's programmatic switch to Inpaint with the panel collapsed.
- Checked the style carryover tip in Character, Character + Style and Multiple Characters.
- Ran four Inpaint upload generations using the pilot original, an elliptical mask, seed 197162, 768 × 1024, six steps, denoising 0.6 and mask blur 4. Compared switching away with Style enabled and a knight reference loaded against explicitly disabling it first. Both Only masked and Whole picture matched their respective controls exactly in decoded RGB and generation parameters. No SnapRef metadata appeared.
- Direct API requests with SnapRef enabled still rejected a mask and native MOSS reference conditioning. These checks cover browser tab changes within a session. They do not test persistence across reloads.

## v1.2.0 picture weights and Advanced Mix

Compared Forge Neo 2.31 in an isolated data directory against 29 archived outputs from the ComfyUI SnapRef 4.1.0 node. Reused the graph seeds, prompts, input files, dimensions, MOSS Base INT8, v4 FP8 adapter, 28 Euler Simple steps, CFG 4, shift 5 and SLG layer 22. No LoRAs. Background kept throughout. Three masked examples were excluded. Reviewed each group of three or four before starting the next. All fixed-seed comparisons count, including visual misses.

| Test | Pairs | Median RGB MAE / 255 |
| --- | ---: | ---: |
| Two views of one character, varying weights | 8 | 20.49 |
| One picture as Character or Both | 6 | 21.02 |
| Three character views plus one style | 6 | 12.68 |
| Two distinct people | 6 | 11.34 |
| Single Character controls | 3 | 12.42 |

Overall median absolute RGB difference was 14.82/255. This metric is sensitive to camera shifts. The engines can agree on a poor result, including loose hair replacing a reference hairstyle. In the single-picture tests the ComfyUI graph used Character, Character & Style or Mix depending on the case. These examples vary both mode and strength. The two-person prompt explicitly assigned sides and described both outfits. Both engines preserved the lineup on all six pairs. Unequal weights showed no consistent advantage there.

Tested the panel in both themes with the matching standard installation supplying Forge's common scripts and styles. Checked initial roles, role changes, weight retention during mode changes, the read limit, reset, tooltips and a narrow layout. One light-theme run had missing thumbnails during upload. Repeating with unique filenames and waiting for each browser image to decode displayed all four. The cause was not isolated.

The API rejected a five-read request. A second Character picture at weight zero and the legacy four-argument Character request both reproduced the active single-card control exactly in decoded RGB. At the same seed with Style enabled, one Both picture and the same picture uploaded separately in Character + Style produced similar images with RGB MAE 11.96/255. Each request reproduced its own output exactly on replay. Both reuses one VAE encoding across roles, while separate slots encode independently. Keep the original slot arrangement for reproducibility.

## v1.2.1 preview reliability and v1.3.0 library

Tested with Forge Neo 2.31 in an isolated data directory. As in the earlier UI tests, the standard Forge installation served common scripts and styles. The test extension, uploads and generation requests used the isolated instance.

- Uploaded four same-name images at once and repeated with identical files. The original intermittent failure did not occur reliably. The fix assigns unique filenames to file-input uploads and retries transient local thumbnail failures up to three times. A deliberately interrupted preview recovered in both themes without another upload. A missing or invalid source can still require replacement.
- In both themes, exercised all five txt2img modes and a 415 px panel. Saved an Advanced Mix with three pictures, a Both role, Separate characters, a 0.55 picture weight and 0.65 global strength. Tested a swap, clear, load from another mode, export, deletion, import and loading after a browser refresh. Enable stayed off after loading into a disabled panel. Verified multi-file selection and a two-file drop.
- The offline suite covers all five preset layouts, round-trip picture pixels including alpha, validation failures, swaps, bulk overflow, clearing and global gain. The browser round-trip used Advanced Mix. Storage limits and persistence depend on the browser profile.
- In both themes a failed img2img Style preview recovered. Inpaint hid the panel and returning to whole-image img2img restored Enable.
- Six 28-step MOSS Base renders used one Advanced Mix Both card, seed 197162, CFG 4 and Euler Simple. Decoded RGB matched exactly in each pair. Omitting argument 34 matched explicit global 1. Global 0.5 with strengths 1 and 0.8 matched global 1 with strengths 0.5 and 0.4. Global 0 matched disabled SnapRef, with no adapter metadata.

## v1.3.0 finishing pass

The 25 offline tests include preset read limits and PNG metadata recovery for all five modes. Separately, 33 archived PNGs from the weights and multiplier comparisons matched the original reference files in the recorded read order. This checks the active fingerprints, fidelity and global multiplier without resampling.

In dark and light themes, sent an Advanced Mix PNG through Forge PNG Info to txt2img. A portrait saved in Character mode restored as one Both card with two reads at 1 and 0.8. After deleting the saved preset, the missing-picture warning left the current references in place. This browser test used one PNG. Other modes were checked offline.

Both themes exercised preview thumbnails, duplicate, rename, export all, merge, drag swapping and cancelling a load after editing. A two-item import with five reads in the second item failed before either item was saved. The browser retained the two original presets after a reload.

## Expanded v1.3.0 checks

Isolated Forge Neo, MOSS Image Base INT8 ConvRot, Euler Simple, 28 steps, batch size 1. See [optional model checksums](install.md#optional-files).

- Five txt2img renders at seed 615423, 768 × 1024. FP8 Keep reproduced the previous Forge control exactly. FP32 Keep changed the belt details and shading. One pair is insufficient to rank adapter quality.
- Of 2,028 reference keys, a grayscale mask and its corresponding PNG alpha each retained 1,186. CPU segmentation retained 1,188. Manual and alpha compositing differ around soft edges. The matched ComfyUI manual-mask result had similar character features and different framing and armor details.
- Five whole-image img2img renders at seed 197162. The four-argument Style call at denoising 0.45 stayed close to the previous Forge render (mean absolute RGB difference 1.76 on a 0–255 scale). Character, Character + Style and Advanced Mix used 0.65. Advanced Mix used FP32 and Remove, retaining 1,244 character keys and all 1,989 style keys. Multiple Characters used two portraits at 0.55 on a 1152 × 832 source.
- Browser checks covered all five modes on both tabs in light and dark themes, manual mask visibility, adapter selection, saving and restoring masked txt2img presets and switching to Inpaint and back.
- These trials cover a small set of inputs. The earlier endurance results apply to the earlier build. No extended FP32 memory test was performed.

## Ref Fast v2 · v1.5.0

Compared 29 matched-seed txt2img pairs against the ComfyUI EP11 node. The two applications used MOSS Image Base INT8 ConvRot, Qwen3.5 9B INT8 ConvRot, Flux2 VAE, one portrait at 0.5 MP, strength and fidelity 1, background kept, and 704 × 960 output. Forge Neo used CPU noise and no skip-layer guidance. Every pair was retained. Review batches were limited to five new images.

| Recipe | Pairs | Median RGB MAE | Forge preferred | ComfyUI preferred | Tie |
| --- | ---: | ---: | ---: | ---: | ---: |
| Euler Simple, 20 steps, CFG 4, shift 5 | 24 | 14.73 | 8 | 6 | 10 |
| LCM Simple, DMD2 v2 BF16 at 1, 8 steps, CFG 1, shift 4.4817 requested | 5 | 34.88 | 5 | 0 | 0 |

These are reviewer preferences on a small set of repeated characters. The Turbo sample overlaps the standard prompts and seeds. Forge used its native LoRA loader and displayed shift 4.48. ComfyUI used bypass loading. The standard pairs agreed most closely on over-the-shoulder shots and uniforms. Expressions, ink fills and watercolor detail could differ substantially. The implementation targets visual similarity. Do not expect pixel identity or extrapolate these results to multiple references.

The browser checks covered both themes, initial FP8 selection, all five mode messages, preference recovery after reload, preset save and load, and PNG Info recovery with a matching library image. Unsupported modes and a second active portrait produced explicit errors in the Forge API. A v4 control rendered after switching adapters. Ref Fast reserves an extra 2 GiB through the Forge patcher for sampling on the active request. Repeating the first seed after that change produced identical pixels on the test GPU. No cross-request reference cache is retained. Segmentation and extended stability with Ref Fast remain untested.

### Ref Fast v2 whole-image img2img

Twenty pairs, four scenes and seeds. Compared ComfyUI VAE Encode with Forge whole-image img2img at 768 × 1024. Both used the standard 20-step recipe above, with Forge fixed img2img steps enabled and native MOSS reference disabled. All cases kept the original background in the portrait. The comparison included one disabled control per scene, three denoising levels with the original prompt, then a second 0.85 pass naming the character traits and costume. Every group of four new images was inspected before continuing. No failures were removed.

| Denoising | Prompt | Forge preferred | ComfyUI preferred | Tie |
| --- | --- | ---: | ---: | ---: |
| 0.65 disabled | Original | 0 | 1 | 3 |
| 0.45 | Original | 0 | 0 | 4 |
| 0.65 | Original | 0 | 1 | 3 |
| 0.85 | Original | 3 | 1 | 0 |
| 0.85 | Explicit | 2 | 0 | 2 |

Low denoising preserved framing but missed character and costume swaps. Explicit prompts at 0.85 recovered pointed ears and white fabric more consistently. Higher denoising could shift framing or pose. Ties include shared failures. These preferences describe this set only. The img2img panel accepted a portrait in both light and dark themes, disabled itself on Inpaint and restored the active adapter on return to whole-image img2img.
