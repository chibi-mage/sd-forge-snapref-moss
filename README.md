# SnapRef for Forge Neo

Planned reference-image conditioning for MOSS-Image Base in Stable Diffusion WebUI Forge Neo.

**Status** — Design and validation planning. This repository has no runnable extension yet.

The first milestone is a single character reference in txt2img. The goal is to carry a character's face, hair and costume across new shots while keeping the prompt in control of pose and expression.

## Scope

- Start disabled. Enable one local reference for MOSS-Image Base.
- Support SnapRef v4 Character mode with adjustable strength and fidelity.
- Match a pinned ComfyUI workflow before exposing controls in Forge or its API.
- Keep reference images, model weights and generated outputs outside version control.

Style transfer, multiple references and inpainting are separate follow-up decisions.

## Development

See the [implementation and validation plan](docs/validation.md). The initial numerical baseline and a small visual comparison are the first deliverables.

## Upstream

[SnapRef-Moss-v4](https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4) supplies the reference adapter and ComfyUI implementation. This is an independent integration project. No upstream code or weights are bundled. Check licensing and attribution before distributing a build.
