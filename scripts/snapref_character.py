"""Forge txt2img panel and request lifecycle for SnapRef Character."""
import base64
import hashlib
import io
from pathlib import Path
import weakref

import gradio as gr
from PIL import Image, ImageOps
from modules import scripts
from modules.paths_internal import models_path

from snapref_moss.vendor import imaging

WEIGHTS = Path(models_path) / "snapref_moss" / "snapref_moss_v4_fp8.safetensors"


def picture(value):
    if isinstance(value, str) and value:
        data = value.split(",", 1)[1] if value.startswith("data:") else value
        if len(data) > 32 * 1024 * 1024:
            raise ValueError("Reference file is too large. Use a smaller PNG or JPEG.")
        value = Image.open(io.BytesIO(base64.b64decode(data, validate=True)))
    if not isinstance(value, Image.Image):
        raise ValueError("Upload a character portrait or disable SnapRef.")
    if min(value.size) < 16 or max(value.size) > 8192 or value.width * value.height > 24000000:
        raise ValueError("Choose a portrait between 16 and 8192 pixels per side, up to 24 MP.")
    rgb, _ = imaging.to_rgb(ImageOps.exif_transpose(value))
    return rgb


def panel_status(enabled, image, strength):
    if not WEIGHTS.is_file():
        return "Adapter missing · Add snapref_moss_v4_fp8.safetensors to models/snapref_moss."
    if not enabled or not strength:
        return "Off · Normal generation"
    if image is None:
        return "Add a reference before generating."
    w, h = imaging.ref_size(*image.size)
    return f"Ready · {w} × {h} reference · background kept"


def fail(message):
    # Forge logs exceptions from script hooks and continues sampling. Fail
    # inside the sampler instead, so an enabled job cannot silently bypass.
    def raise_error(fn, args):
        raise RuntimeError("SnapRef Character: " + message)
    return raise_error


def bind(dm, state, previous):
    ref = weakref.ref(state)

    def wrapper(fn, args):
        active = ref()
        if active is None:
            raise RuntimeError("SnapRef session has expired.")
        return active.apply(dm, previous, fn, args)
    return wrapper


class Script(scripts.Script):
    sorting_priority = 14

    def title(self):
        return "SnapRef Character"

    def show(self, is_img2img):
        return False if is_img2img else scripts.AlwaysVisible

    def ui(self, is_img2img):
        with gr.Accordion("SnapRef Character", open=False, elem_id="snapref-character"):
            with gr.Row():
                enabled = gr.Checkbox(label="Use character reference", value=False, elem_id="sr-enable")
                gr.HTML('<span class="sr-tag">MOSS BASE &nbsp; / &nbsp; v4</span>')
            with gr.Row():
                with gr.Column(min_width=190, scale=5):
                    image = gr.Image(label="Character portrait", type="pil", image_mode="RGBA",
                                     format="png", sources=["upload", "clipboard"], height=230,
                                     elem_id="sr-image")
                with gr.Column(min_width=205, scale=6):
                    strength = gr.Slider(0, 2, value=1, step=.05, label="Strength",
                                         info="Start at 1.0. Try 0.5 for a difficult pose.", elem_id="sr-strength")
                    fidelity = gr.Slider(0, 1, value=1, step=.05, label="Fidelity",
                                         info="Lower for a looser match under CFG.", elem_id="sr-fidelity")
                    with gr.Row():
                        soft = gr.Button("More freedom", size="sm", min_width=94)
                        reset = gr.Button("Reset sliders", size="sm", min_width=94)
            status = gr.Markdown(panel_status(False, None, 1), elem_id="sr-status")
            gr.HTML('<div class="sr-help">Use one clear portrait. Describe the new pose, expression and visible outfit in your prompt. Transparency is filled with white.</div>')
            soft.click(lambda: (.5, 1.), outputs=[strength, fidelity], queue=False)
            reset.click(lambda: (1., 1.), outputs=[strength, fidelity], queue=False)
            for component in (enabled, image, strength):
                component.change(panel_status, [enabled, image, strength], status, queue=False)
        return [enabled, image, strength, fidelity]

    def process_before_every_sampling(self, p, enabled=False, image=None, strength=1., fidelity=1., **kwargs):
        if not enabled or strength == 0:
            return
        objects = p.sd_model.forge_objects
        unet = objects.unet.clone()
        objects.unet = unet
        previous = unet.model_options.get("model_function_wrapper")
        try:
            from snapref_moss import engine
            dm = unet.model.diffusion_model
            if not isinstance(dm, engine.moss.MOSSImage):
                raise ValueError("Select MOSS Image Base before enabling SnapRef.")
            if getattr(p, "enable_hr", False):
                raise ValueError("Disable Hires. fix for this single-pass version.")
            if not (0 < strength <= 2 and 0 <= fidelity <= 1):
                raise ValueError("Strength must be 0–2 and fidelity 0–1.")
            if not WEIGHTS.is_file():
                raise ValueError(panel_status(False, None, 1))
            rgb = picture(image)
            latent = engine.prepare(objects.vae, rgb)
            state = engine.Session(latent, WEIGHTS, strength, fidelity)
            p.snapref_session = state
            unet.set_model_unet_function_wrapper(bind(dm, state, previous))
            digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
            p.extra_generation_params.update({
                "SnapRef": "Character v4 FP8", "SnapRef strength": strength,
                "SnapRef fidelity": fidelity, "SnapRef reference": digest[:16],
                "SnapRef grid": f"{latent.shape[-1]}x{latent.shape[-2]}",
                "SnapRef background": "keep",
            })
        except Exception as exc:
            unet.set_model_unet_function_wrapper(fail(str(exc)))

    def postprocess_batch(self, p, *args, **kwargs):
        p.snapref_session = None

    def postprocess(self, p, processed, *args):
        p.snapref_session = None
