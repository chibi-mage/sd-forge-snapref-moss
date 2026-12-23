"""Forge txt2img and img2img panels and request lifecycle for SnapRef MOSS."""
import base64
import hashlib
import io
from pathlib import Path
import weakref

import gradio as gr
from PIL import Image, ImageOps
from modules import scripts, shared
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
        raise ValueError("Upload a reference image or disable SnapRef.")
    if min(value.size) < 16 or max(value.size) > 8192 or value.width * value.height > 24000000:
        raise ValueError("Choose an image between 16 and 8192 pixels per side, up to 24 MP.")
    rgb, _ = imaging.to_rgb(ImageOps.exif_transpose(value))
    return rgb


MIX = "Character + Style"
MULTI = "Multiple Characters"
# Slider order is primary strength, fidelity, style strength.
BLEND = (.5, 1., .85)
IDENTITY = (1., 1., .35)
SINGLE = (1., 1., BLEND[2])


def guidance(mode):
    if mode == MULTI:
        return ("Use one portrait per person. Name each side, hair and outfit in the prompt. "
                "For conversation, try “pilot on the left facing right, knight on the right facing left, "
                "their eyes meet.” Upload order does not assign positions.")
    if mode == MIX:
        return "Left guides identity and clothing. Right guides rendering. Set either strength to zero to ignore that side."
    if mode == "Style":
        return "Guide linework, shading and color. Describe the subject in your prompt. Details from the reference can carry over."
    return "Guide identity and clothing. Use one person across all views and describe the new pose in your prompt."


def sources(mode, image, strength, extras, style_image, style_strength, char_extra, style_extra,
            people=(), shared_image=None, shared_strength=.85):
    if mode == MULTI:
        if image is None or not people or people[0] is None:
            raise ValueError("Add portraits for Character 1 and Character 2.")
        portraits = (image, *(x for x in people if x is not None))
        groups = [(MULTI, strength, portraits)]
        if shared_image is not None and shared_strength:
            if len(portraits) > 3:
                raise ValueError("Use up to three characters with shared style, or set shared strength to zero.")
            groups.append(("Style", shared_strength, (shared_image,)))
        return groups
    if mode == MIX:
        return [("Character", strength, (image, char_extra)),
                ("Style", style_strength, (style_image, style_extra))]
    if mode not in ("Character", "Style"):
        raise ValueError("Choose Character, Style or Character + Style.")
    return [(mode, strength, (image, *extras))]


def panel_status(enabled, image, strength, mode="Character", style_image=None, style_strength=BLEND[2],
                 char_extra=None, style_extra=None, view2=None, view3=None, view4=None,
                 person2=None, person3=None, person4=None, shared_image=None, shared_strength=.85):
    extras = (view2, view3, view4)
    if not enabled:
        return "Off · References ignored"
    if not strength and (mode != MIX or not style_strength):
        return "Off · Strength is zero"
    if not WEIGHTS.is_file():
        return "Adapter missing · Add snapref_moss_v4_fp8.safetensors to models/snapref_moss."
    if mode == MULTI:
        try:
            groups = sources(mode, image, strength, (), None, 0, None, None,
                             (person2, person3, person4), shared_image, shared_strength)
        except ValueError as exc:
            return str(exc)
        finish = f"Shared style at {shared_strength:g}" if len(groups) == 2 else "Shared style off"
        return f"Ready · {len(groups[0][2])} characters at {strength:g} · {finish}"
    parts = []
    for name, gain, images in sources(mode, image, strength, extras, style_image,
                                      style_strength, char_extra, style_extra):
        if not gain:
            continue
        if images[0] is None:
            return f"Add a {name.lower()} reference before generating."
        count = sum(x is not None for x in images)
        if mode != MIX:
            w, h = imaging.ref_size(*image.size)
            label = "reference" if count == 1 else "references"
            return f"Ready · {mode} · {count} {label} · primary {w} × {h} · background kept"
        parts.append(f"{name} × {count} at {gain:g}")
    return "Ready · " + " · ".join(parts)


def defaults(mode):
    return BLEND if mode == MIX else SINGLE


def switch_mode(mode, previous, strength, fidelity, style_strength):
    # Forge can restore an old Style strength from ui-config.json. Initialize
    # combined mode independently and retain manual changes in this session.
    last, saved = previous
    saved = {**saved, last: (strength, fidelity, style_strength)}
    primary, shared, style = saved.get(mode, defaults(mode))
    mix = mode == MIX
    multi = mode == MULTI
    return (guidance(mode), gr.update(visible=mix), gr.update(visible=not (mix or multi)),
            gr.update(visible=mix), gr.update(label="Character 1" if multi else "Character reference" if mix else "Primary reference"),
            gr.update(label="Character strength" if mix or multi else "Strength", value=primary),
            shared, style, gr.update(visible=mix), gr.update(visible=not (mix or multi)),
            gr.update(value="Reset to blend" if mix else "Reset sliders"), (mode, saved),
            gr.update(visible=multi), gr.update(visible=multi), gr.update(visible=multi))


def fail(message):
    # Forge logs exceptions from script hooks and continues sampling. Fail
    # inside the sampler instead, so an enabled job cannot silently bypass.
    def raise_error(fn, args):
        raise RuntimeError("SnapRef MOSS: " + message)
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
        return scripts.AlwaysVisible

    def restyle_ui(self):
        with gr.Accordion("SnapRef MOSS · Style transfer", open=False, elem_id="snapref-restyle"):
            with gr.Row():
                enabled = gr.Checkbox(label="Enable", value=False, elem_id="sri-enable")
                gr.HTML('<span class="sr-tag">MOSS BASE &nbsp; / &nbsp; WHOLE IMAGE</span>')
            gr.Markdown("Put the **original** in img2img above and a **style example** below. "
                        "Set **[Moss-Image] Reference Method** to **Disable**.")
            with gr.Row():
                image = gr.Image(label="Style reference", type="pil", image_mode="RGBA", format="png",
                                 sources=["upload", "clipboard"], height=240, min_width=200, elem_id="sri-image")
                with gr.Column(min_width=200):
                    strength = gr.Slider(0, 2, value=1, step=.05, label="Style strength", elem_id="sri-strength")
                    fidelity = gr.Slider(0, 1, value=1, step=.05, label="Fidelity", elem_id="sri-fidelity")
                    reset = gr.Button("Reset style sliders", size="sm")
                    gr.Markdown("**Denoising strength** in img2img controls how much gets redrawn. "
                                "Try 0.45 for subtle changes or 0.65 for a stronger restyle. "
                                "At 1 the composition can change completely.")
            status = gr.Markdown(panel_status(False, None, 1), elem_id="sri-status")
            reset.click(lambda: (1., 1.), outputs=[strength, fidelity], queue=False)
            inputs = [enabled, image, strength]
            for component in inputs:
                component.change(lambda on, ref, gain: panel_status(on, ref, gain, "Style"),
                                 inputs, status, queue=False)
        return [enabled, image, strength, fidelity]

    def ui(self, is_img2img):
        if is_img2img:
            return self.restyle_ui()

        with gr.Accordion("SnapRef MOSS", open=False, elem_id="snapref-character"):
            with gr.Row():
                enabled = gr.Checkbox(label="Enable", value=False, elem_id="sr-enable")
                gr.HTML('<span class="sr-tag">MOSS BASE &nbsp; / &nbsp; v4</span>')
            mode = gr.Radio(["Character", "Style", MIX, MULTI], value="Character", label="Mode", elem_id="sr-mode")
            hint = gr.Markdown(guidance("Character"), elem_id="sr-guidance")
            def slot(label, key, height=210):
                return gr.Image(label=label, type="pil", image_mode="RGBA", format="png",
                                sources=["upload", "clipboard"], height=height, min_width=165, elem_id=key)

            with gr.Row():
                with gr.Column(min_width=190):
                    image = slot("Primary reference", "sr-image")
                    strength = gr.Slider(0, 2, value=1, step=.05, label="Strength", elem_id="sr-strength")
                with gr.Column(min_width=190, visible=False) as second_column:
                    person2 = slot("Character 2", "sr-person2")
                    conversation = gr.Button("Conversation", elem_id="sr-conversation", size="sm")
                    gr.HTML('<div class="sr-help">Character 0.75 · Fidelity 1 · Optional style 0.85</div>')
                with gr.Column(min_width=190, visible=False) as style_column:
                    style_image = slot("Style reference", "sr-style")
                    style_strength = gr.Slider(0, 2, value=BLEND[2], step=.05, label="Style strength",
                                               elem_id="sr-style-strength")
            with gr.Row():
                fidelity = gr.Slider(0, 1, value=1, step=.05, label="Fidelity", elem_id="sr-fidelity")
                with gr.Column(min_width=155):
                    soft = gr.Button("More freedom", size="sm")
                    identity = gr.Button("Identity focused", visible=False, size="sm", elem_id="sr-identity")
                    reset = gr.Button("Reset sliders", size="sm")
            with gr.Column(visible=False) as shared_panel:
                with gr.Row():
                    shared_image = slot("Shared style (optional)", "sr-shared", 145)
                    with gr.Column(min_width=180):
                        shared_strength = gr.Slider(0, 2, value=.85, step=.05,
                                                    label="Shared style strength", elem_id="sr-shared-strength")
                        gr.Markdown("Leave empty for character guidance alone. Use up to three people with style.")
            with gr.Column(visible=False) as people_panel:
                with gr.Accordion("More characters · optional", open=False):
                    with gr.Row():
                        person3 = slot("Character 3", "sr-person3", 150)
                        person4 = slot("Character 4", "sr-person4", 150)
                    gr.Markdown("Loaded portraits remain active when collapsed.")
                    clear_people = gr.Button("Clear characters 3 and 4", size="sm")
                    clear_people.click(lambda: (None, None), outputs=[person3, person4], queue=False)
            with gr.Column(visible=False) as mixed_views:
                with gr.Accordion("Additional references · one per role", open=False):
                    with gr.Row():
                        char_extra = slot("Extra character view", "sr-char-extra", 160)
                        style_extra = slot("Extra style example", "sr-style-extra", 160)
                    clear_mix = gr.Button("Clear both extras", size="sm")
                    clear_mix.click(lambda: (None, None), outputs=[char_extra, style_extra], queue=False)
            with gr.Accordion("Additional references", open=False, elem_id="sr-views") as single_views:
                gr.Markdown("These slots apply to single modes only. Loaded images stay active when collapsed.")
                with gr.Row():
                    extras = [slot(f"Reference {i}", f"sr-view-{i}", 175) for i in range(2, 5)]
                clear = gr.Button("Clear extra references", size="sm")
                clear.click(lambda: (None, None, None), outputs=extras, queue=False)
            status = gr.Markdown(panel_status(False, None, 1), elem_id="sr-status")
            gr.HTML('<div class="sr-help">The primary image stays loaded across modes. Transparent areas become white.</div>')
            previous = gr.State(("Character", {}))
            sliders = [strength, fidelity, style_strength]
            mode.change(switch_mode, [mode, previous, *sliders],
                        [hint, style_column, single_views, mixed_views, image, *sliders,
                         identity, soft, reset, previous, second_column, shared_panel, people_panel], queue=False)
            identity.click(lambda: IDENTITY, outputs=sliders, queue=False)
            soft.click(lambda: (.5, 1.), outputs=[strength, fidelity], queue=False)
            conversation.click(lambda: (.75, 1., .85), outputs=[strength, fidelity, shared_strength], queue=False)
            reset.click(lambda m: (*defaults(m), .85 if m == MULTI else gr.update()),
                        inputs=mode, outputs=[*sliders, shared_strength], queue=False)
            multi_inputs = [person2, person3, person4, shared_image, shared_strength]
            inputs = [enabled, image, strength, mode, style_image, style_strength, char_extra, style_extra, *extras, *multi_inputs]
            for component in inputs:
                component.change(panel_status, inputs, status, queue=False)
        return [enabled, image, strength, fidelity, *extras, mode, style_image, style_strength, char_extra, style_extra, *multi_inputs]

    def process_before_every_sampling(self, p, enabled=False, image=None, strength=None, fidelity=1.,
                                      view2=None, view3=None, view4=None, mode="Character", style_image=None,
                                      style_strength=BLEND[2], char_extra=None, style_extra=None, person2=None,
                                      person3=None, person4=None, shared_image=None, shared_strength=.85, **kwargs):
        if self.is_img2img:
            mode = "Style"
        if mode == "Mix":
            mode = MIX
        if strength is None:
            strength = defaults(mode)[0]
        if not enabled or (strength == 0 and (mode != MIX or style_strength == 0)):
            return
        objects = p.sd_model.forge_objects
        unet = objects.unet.clone()
        objects.unet = unet
        previous = unet.model_options.get("model_function_wrapper")
        try:
            if self.is_img2img:
                if getattr(p, "image_mask", None) is not None or getattr(p, "mask", None) is not None:
                    raise ValueError("SnapRef Style requires whole-image img2img. Remove the mask or disable SnapRef.")
                if shared.opts.moss_do_reference != "Disable":
                    raise ValueError("Set [Moss-Image] Reference Method to Disable for SnapRef img2img.")
            groups = sources(mode, image, strength, (view2, view3, view4), style_image,
                             style_strength, char_extra, style_extra, (person2, person3, person4),
                             shared_image, shared_strength)
            from snapref_moss import engine
            dm = unet.model.diffusion_model
            if not isinstance(dm, engine.moss.MOSSImage):
                raise ValueError("Select MOSS Image Base before enabling SnapRef.")
            if getattr(p, "enable_hr", False):
                raise ValueError("Disable Hires. fix for this single-pass version.")
            if not (all(0 <= gain <= 2 for _, gain, _ in groups) and 0 <= fidelity <= 1):
                raise ValueError("Strength must be 0–2 and fidelity 0–1.")
            if not WEIGHTS.is_file():
                raise ValueError(panel_status(True, None, 1))
            branches, digests, grids, roles = [], [], [], []
            for name, gain, images in groups:
                if not gain:
                    continue
                if images[0] is None:
                    raise ValueError(f"Add a {name.lower()} reference or set its strength to zero.")
                latents = []
                for value in images:
                    if value is None:
                        continue
                    rgb = picture(value)
                    digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
                    latent = engine.prepare(objects.vae, rgb)
                    latents.append(latent)
                    digests.append(digest[:16])
                    grids.append(f"{latent.shape[-1]}x{latent.shape[-2]}")
                    roles.append(name)
                branches.append((name, latents, gain))
            banks = [z for _, group, _ in branches for z in group]
            extra = sum(z.shape[-2] * z.shape[-1] for z in banks[1:])
            # Leave headroom for the full Style adapter and the second read.
            reserve = 2 * 1024**3 if "Style" in roles else 0
            if reserve or extra:
                unet.add_extra_preserved_memory_during_sampling(extra * 640 * 1024 + reserve)
            state = engine.Session(branches, WEIGHTS, fidelity)
            p.snapref_session = state
            unet.set_model_unet_function_wrapper(bind(dm, state, previous))
            p.extra_generation_params.update({
                "SnapRef": f"{mode} v4 FP8",
                "SnapRef fidelity": fidelity, "SnapRef reference": "+".join(digests),
                "SnapRef grid": "+".join(grids), "SnapRef views": len(banks),
                "SnapRef background": "keep",
            })
            if mode == MULTI:
                p.extra_generation_params.update({"SnapRef character strength": strength,
                                                  "SnapRef characters": len(groups[0][2]),
                                                  "SnapRef style strength": shared_strength if "Style" in roles else 0})
            elif mode == MIX:
                p.extra_generation_params.update({"SnapRef character strength": strength,
                                                  "SnapRef style strength": style_strength,
                                                  "SnapRef roles": "+".join(roles)})
            else:
                p.extra_generation_params["SnapRef strength"] = strength
        except Exception as exc:
            unet.set_model_unet_function_wrapper(fail(str(exc)))

    def postprocess_batch(self, p, *args, **kwargs):
        p.snapref_session = None

    def postprocess(self, p, processed, *args):
        p.snapref_session = None
