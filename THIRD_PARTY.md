# Licensing and attribution

## Original integration

The original SnapRef MOSS for Forge Neo integration by Chibi Mage is licensed under the GNU Affero General Public License version 3 only ([AGPL-3.0-only](LICENSE)). This covers the original Forge scripts, integration modules, interface assets, tests and tools. The source is available in [chibi-mage/sd-forge-snapref-moss](https://github.com/chibi-mage/sd-forge-snapref-moss).

## Included upstream code

[SnapRef Moss v4](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b) by **0ppxnhximxr** includes the [ComfyUI SnapRef Moss 4.1.0 node](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b/comfyui/ComfyUI-SnapRef-Moss). The following files in [snapref_moss/vendor](snapref_moss/vendor) retain the [Apache License 2.0](snapref_moss/vendor/LICENSE).

| Files | Origin and changes |
| --- | --- |
| adapter.py, attn.py, imaging.py, lora.py | Copied unchanged from the upstream core. Their hashes and the license match the [published manifest](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/raw/05ca53f158e86d431da232d251ebda0e8f11b16b/SHA256SUMS). |
| matting.py | Adapted from the upstream core for local CPU segmentation. Forge supplies the model directory. Removed download and cache discovery. |
| runtime.py | Adapted from the upstream core for Forge. Retains reference rotation, batch selection and block operations. Forge manages model and request lifetimes. The file carries its own modification notice. |

The pinned source tree contains no separate NOTICE file. Preserve the bundled license and modification notice when redistributing the code.

## Separate downloads

- [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/tree/2900d5948a17ec993075fb810a695ce4f674bd0c) is the host application. Its [license](https://github.com/Haoming02/sd-webui-forge-classic/blob/2900d5948a17ec993075fb810a695ce4f674bd0c/LICENSE) credits AUTOMATIC1111, lllyasviel and Haoming02.
- Optional [isnetis.onnx by skytnt](https://huggingface.co/skytnt/anime-seg) runs with [ONNX Runtime](https://github.com/microsoft/onnxruntime). Both are separate downloads.
- The [SnapRef adapter](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4/tree/05ca53f158e86d431da232d251ebda0e8f11b16b) is distributed by its author under Apache-2.0.
- [OpenMOSS-Team’s MOSS Image Base](https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base) is a separate model. Check the terms of the actual checkpoint, encoder, VAE and any additional weights you download.

This repository ships no model weights, Forge distribution or ComfyUI installation. The port is independent of the upstream projects.

## Example artwork

The [example gallery](docs/recipes.md) uses AI-generated illustrations from Chibi Mage’s tests. The pilot and knight are pre-existing Illustrious reference images. The img2img original was generated in ComfyUI with MOSS. The eight SnapRef v4 gallery outputs were generated in Forge Neo. The [Ref Fast v2 comparison](README.md#ref-fast-v2-comparison) pairs four ComfyUI outputs with four Forge Neo outputs using the same pilot and knight portraits. The example files preserve the original pixels with embedded generation text removed. The integration’s software license grants no separate artwork license.

## MOSS Ref Fast v2

The optional [EP11 adapter](https://huggingface.co/dawn6666/ComfyUI-MOSS-Ref-Fast) and [ComfyUI reference implementation](https://github.com/dawn66668888/ComfyUI-MOSS-Ref-Fast) are by dawn6666 / dawn66668888. The Forge reader implements the asymmetric dual-stream format using this extension’s existing SnapRef utilities and Forge block hooks. Reference behavior was checked against revision `662d622`. No Ref Fast weights or ComfyUI node files are bundled.
