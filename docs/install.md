# Install SnapRef MOSS

[Back to the overview](../README.md) · [Example prompts](recipes.md) · [Troubleshooting](validation.md#troubleshooting)

## Check Forge first

Use the [Neo branch of Forge](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo). Confirm a normal txt2img generation works using [MOSS Image Base](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base), the Qwen3.5 9B encoder and Flux2 VAE. The extension does not install those models. The [tested configuration](validation.md#reference-environment) uses the INT8 ConvRot checkpoint and encoder.

## Install from URL

In **Extensions → Install from URL**, paste this address, leave the other fields blank and click **Install**.

```text
https://github.com/chibi-mage/sd-forge-snapref-moss.git
```

If Forge reports an existing directory, check **Installed** before adding a second copy. Use a regular folder. A junction outside the Forge data directory can prevent the browser from loading styles and tooltips.

<details>
<summary>Manual installation if the URL installer is unavailable</summary>

Stop Forge. Open a terminal in the directory containing the active **extensions** folder. For a standard checkout this is the Forge root. If you launch with `--data-dir`, use that directory instead.

```sh
git clone https://github.com/chibi-mage/sd-forge-snapref-moss.git extensions/sd-forge-snapref-moss
```

If using a source ZIP, extract it so the extension folder directly contains **scripts**, **javascript** and **snapref_moss**. An extra nested repository folder can prevent discovery.

</details>

## Install the adapter

Download the [v4 FP8 file](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/resolve/05ca53f158e86d431da232d251ebda0e8f11b16b/snapref_moss_v4_fp8.safetensors) from [0ppxnhximxr’s pinned release](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b). Keep its filename. The extension looks under the active **models** directory. If you use `--model-ref`, create the **snapref_moss** folder directly inside the directory named by that option.

```text
Forge data directory
├── extensions/
│   └── sd-forge-snapref-moss/
│       ├── scripts/snapref_character.py
│       ├── javascript/snapref_help.js
│       ├── snapref_moss/
│       └── style.css
└── models/                         ← or your separate --model-ref root
    └── snapref_moss/
        └── snapref_moss_v4_fp8.safetensors
```

The pinned file is **740,043,664 bytes**. From the models directory, verify it in PowerShell.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ./snapref_moss/snapref_moss_v4_fp8.safetensors
```

On Linux use `sha256sum snapref_moss/snapref_moss_v4_fp8.safetensors`. Compare with the [publisher’s checksums](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/raw/05ca53f158e86d431da232d251ebda0e8f11b16b/SHA256SUMS).

```text
b8ab715273184e04524ac20be11fde44883d8a54acb3a330a5953fae3584eae9
```

## Confirm a first generation

1. Click **Extensions → Installed → Apply and restart UI**. If the button reads **Apply and quit**, relaunch Forge after it closes. Select the checkpoint, encoder and VAE. Open **txt2img → SnapRef MOSS**. The panel starts disabled.
2. Use the [pilot prompt](recipes.md#pilot-portrait) at 768 × 1024 with seed 197162, batch one and Hires. fix off. Generate the control.
3. Enable **Character**, upload the [pilot portrait](examples/pilot.png) and keep Strength and Fidelity at 1. The status should read **Ready** with one reference. Generate again without changing the prompt or seed.
4. Inspect the freckles, bangs and scarf against the control. In the generation information look for **SnapRef**, the reference digest and the fitted grid. Ready checks the inputs. The render confirms that the selected checkpoint and adapter work together.

If the panel is absent, check the folder layout and Forge startup log for script errors. If only the weights are missing, add them at the path shown and retry in the running process. A reference file can be replaced without reinstalling the extension.

## Update

From a clean extension checkout run `git pull --ff-only`, restart Forge and refresh the browser. Check this page for any change to the adapter filename or checksum.

## Optional files

Place optional weights alongside the default FP8 adapter. Select weights under **Reference adapter** and segmentation under **Character background**. The extension never downloads weights or installs packages automatically.

| Option | File | SHA-256 |
| --- | --- | --- |
| Ref Fast v2 EP11 | [moss_ref_fast_v2_r64_ep11_best_step044810_loss43050.safetensors](https://huggingface.co/dawn6666/ComfyUI-MOSS-Ref-Fast/blob/main/lora/moss_ref_fast_v2_r64_ep11_best_step044810_loss43050.safetensors) | `34e758b28cbdb4389b3ac50d31ff9f14f21133fd0193a3a9ba1c17b7acf1ef4c` |
| FP32 · 2.91 GB | [snapref_moss_v4.safetensors](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/resolve/05ca53f158e86d431da232d251ebda0e8f11b16b/snapref_moss_v4.safetensors) | `0246b96a35a138c0a989f8f4b0cc79a142fad9ba62fe57accea93444f209f33c` |
| Remove · 176 MB | [isnetis.onnx](https://huggingface.co/skytnt/anime-seg/resolve/main/isnetis.onnx) | `f15622d853e8260172812b657053460e20806f04b9e05147d49af7bed31a6e99` |

FP32 selects the full adapter export. Forge still computes in its sampling dtype. This setting leaves checkpoint and VAE precision unchanged.

Automatic removal on opaque portraits requires ONNX Runtime with CPU support. If missing, install `onnxruntime` in Forge’s Python environment and restart Forge. All other options work without it.
