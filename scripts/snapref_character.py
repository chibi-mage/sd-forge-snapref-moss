# SPDX-License-Identifier: AGPL-3.0-only
"""Forge txt2img and img2img panels and request lifecycle for SnapRef MOSS."""
import hashlib
import json
from pathlib import Path
import weakref

import gradio as gr
from modules import scripts, shared
from modules.paths_internal import models_path

from snapref_moss.vendor import imaging
from snapref_moss import presets, pnginfo
from snapref_moss.references import ADV, DEFAULT_ROLES, MIX, MULTI, ROLES, SLOTS, resolve
from snapref_moss.validation import adapter_problem, check_size, picture

WEIGHTS = Path(models_path) / "snapref_moss" / "snapref_moss_v4_fp8.safetensors"


# Slider order is primary strength, fidelity, style strength.
BLEND = (.5, 1., .85)
IDENTITY = (1., 1., .35)
SINGLE = (1., 1., BLEND[2])


def guidance(mode):
    if mode == ADV:
        return "Assign each picture a role. Both guides identity and rendering. Use up to four reads in total."
    if mode == MULTI:
        return ("Use one portrait per person. Describe positions and outfits in the prompt. "
                "Try “pilot on the left, knight on the right, "
                "their eyes meet.” Upload order does not assign sides.")
    if mode == MIX:
        return "Character guides identity and clothing. Style guides rendering. Set either strength to zero to skip it."
    if mode == "Style":
        return "Guide linework, shading and color. Describe the subject in your prompt. Details from the reference can carry over."
    return "Guide identity and clothing. Use one person across all views and describe the new pose in your prompt."


def panel_status(enabled, image, strength, mode="Character", style_image=None, style_strength=BLEND[2],
                 char_extra=None, style_extra=None, view2=None, view3=None, view4=None,
                 person2=None, person3=None, person4=None, shared_image=None, shared_strength=.85, *options):
    if not enabled:
        return "Off · References ignored"
    if not strength and (mode not in (MIX, ADV) or not style_strength):
        return "Off · Strength is zero"
    if len(options) > 16 and options[16] == 0:
        return "Off · Global strength is zero"
    problem = adapter_problem(WEIGHTS)
    if problem:
        return problem
    try:
        images = (image, view2, view3, view4, style_image, char_extra, style_extra,
                  person2, person3, person4, shared_image)
        groups = resolve(mode, images, strength, style_strength, shared_strength, options)
        for _, _, cards in groups:
            for card in cards:
                check_size(card.image)
    except ValueError as exc:
        return str(exc)
    if not groups:
        return "Off · No active references"
    if mode == MULTI and groups[0][0] == MULTI:
        finish = f"Shared style at {groups[-1][1]:g}" if len(groups) == 2 else "Shared style off"
        return f"Ready · {len(groups[0][2])} characters at {groups[0][1]:g} · {finish}"
    if mode in ("Character", "Style"):
        cards = groups[0][2]
        w, h = imaging.ref_size(*cards[0].image.size)
        label = "reference" if len(cards) == 1 else "references"
        return f"Ready · {mode} · {len(cards)} {label} · strength {groups[0][1]:g} · primary {w} × {h} · background kept"
    parts = [f"{name} × {len(cards)} at {gain:g}" for name, gain, cards in groups]
    if mode == ADV:
        parts.append(f"{sum(len(cards) for _, _, cards in groups)}/4 reads")
    return "Ready · " + " · ".join(parts)


def defaults(mode):
    return BLEND if mode in (MIX, ADV) else SINGLE


def switch_mode(mode, previous, strength, fidelity, style_strength):
    # Forge can restore an old Style strength from ui-config.json. Initialize
    # combined mode independently and retain manual changes in this session.
    last, saved = previous
    saved = {**saved, last: (strength, fidelity, style_strength)}
    primary, shared, style = saved.get(mode, defaults(mode))
    advanced, multi = mode == ADV, mode == MULTI
    mix = mode in (MIX, ADV)
    label = "Reference 1" if advanced else "Character 1" if multi else "Character reference" if mix else f"{mode} reference"
    return (guidance(mode), gr.update(visible=mix), gr.update(visible=advanced or not (mix or multi), open=advanced),
            gr.update(visible=mode == MIX), gr.update(label=label),
            gr.update(label="Character strength" if mix or multi else "Strength", value=primary),
            shared, style, gr.update(visible=mix), gr.update(visible=not (mix or multi)),
            gr.update(value="Reset to blend" if mix else "Reset sliders"), (mode, saved),
            gr.update(visible=multi), gr.update(visible=multi), gr.update(visible=multi),
            gr.update(visible=mode == MIX), gr.update(visible=advanced),
            *(gr.update(visible=advanced) for _ in range(4)))


def fail(message):
    def raise_error(*args, **kwargs):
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


LIBRARY = """
<div class="sr-library">
  <div class="sr-head"><strong id="sr-active">New setup</strong><span id="sr-dirty" hidden>Unsaved changes</span></div>
  <div id="sr-png" hidden><span></span><button id="sr-restore">Restore PNG references</button></div>
  <div class="sr-line">
    <label>Saved on this browser<select id="sr-list"></select></label>
    <button id="sr-load">Load</button><button id="sr-export">Export</button>
    <button id="sr-import">Import</button>
  </div>
  <div class="sr-line">
    <div id="sr-preview"></div>
  </div>
  <div class="sr-line">
    <label>Preset name<input id="sr-name" maxlength="64" placeholder="e.g. Pilot · flight suit"></label>
    <button id="sr-save">Save current mode</button>
  </div>
  <div class="sr-line sr-small">
    <button id="sr-rename">Rename</button><button id="sr-duplicate">Duplicate</button>
    <button id="sr-delete">Delete</button>
    <button id="sr-backup">Export all</button><button id="sr-merge">Import library</button>
  </div>
  <div class="sr-drop" tabindex="0" role="button">Drop pictures here or click to fill empty slots</div>
  <div class="sr-line">
    <label>Swap<select id="sr-from"></select></label>
    <label>With<select id="sr-to"></select></label>
    <button id="sr-swap">Swap</button><button id="sr-clear">Clear all pictures</button>
  </div>
  <div id="sr-strip" aria-label="Drag to swap pictures"></div>
  <div role="status" id="sr-message">Presets include pictures and sliders. Export a backup before clearing browser data.</div>
</div>
"""


def install_library(execute, command, reply, mode, previous, layout, levels, images, weights,
                    roles, separate, inputs, status):
    controls = [*levels, *images, *weights, *roles, separate]
    outputs = [reply, mode, *layout, *(c for c in controls if c not in layout)]

    def apply_action(raw, current, state, *values):
        try:
            if len(raw) > presets.LIMIT + 1024:
                raise ValueError("Choose a file under 64 MiB.")
            data = json.loads(raw)
            action = data["action"]
            gains = list(values[:5])
            pics, amounts = values[5:16], values[16:27]
            labels, split = values[27:31], values[31]
            if action == "validate":
                target, settings, refs, ws, rs, sep = presets.restore(
                    data["preset"], [None] * 11, [1.] * 11, DEFAULT_ROLES, False)
                saved = presets.save(target, settings, refs, ws, rs, sep)
                saved["hashes"] = [pnginfo.fingerprint(refs[i]) if refs[i] is not None else None
                                   for i in presets.LAYOUTS[target]]
                return {reply: json.dumps({"preset": saved})}
            if action == "save":
                saved = presets.save(current, gains, pics, amounts, labels, split)
                saved["hashes"] = [pnginfo.fingerprint(pics[i]) if pics[i] is not None else None
                                   for i in presets.LAYOUTS[current]]
                return {reply: json.dumps({"preset": saved})}
            result = {}
            if action == "load":
                target, gains, pics, amounts, labels, split = presets.restore(
                    data["preset"], pics, amounts, labels, split)
                if data.get("png"):
                    actual = [pnginfo.fingerprint(pics[i]) if pics[i] is not None else None
                              for i in presets.LAYOUTS[target]]
                    if data["preset"]["hashes"] != actual:
                        raise ValueError("Picture fingerprint mismatch. Nothing was loaded.")
                result.update(zip(layout, switch_mode(target, state, *values[:3])))
                result[mode] = target
                # Preserve the dynamic label supplied by switch_mode.
                result[levels[0]]["value"] = gains[0]
                result[images[0]]["value"] = pics[0]
                for control, value in zip(roles, labels):
                    result[control]["value"] = value
                result.update(zip(levels[1:], gains[1:]))
                result[separate] = split
                slots = presets.LAYOUTS[target]
                message = "Preset loaded. Enable stays unchanged."
            else:
                pics, amounts, labels = presets.arrange(action, data, current, pics, amounts, labels)
                if action == "add":
                    try:
                        presets.validate(current, gains, pics, amounts, labels, split)
                    except ValueError as exc:
                        if "four active reads" in str(exc):
                            raise
                slots = range(len(images)) if action == "clear" else presets.LAYOUTS[current]
                if current == ADV:
                    result.update(zip(roles, labels))
                message = {"add": "Pictures added. Check additional references below.",
                           "swap": "Pictures and weights swapped.", "clear": "All pictures cleared."}[action]
            for i in slots:
                if images[i] not in result:
                    result[images[i]] = pics[i]
                result[weights[i]] = amounts[i]
            result[reply] = json.dumps({"message": message})
            return result
        except (ValueError, KeyError, IndexError, TypeError, RecursionError, OSError) as exc:
            return {reply: json.dumps({"error": str(exc)[:150] if isinstance(exc, ValueError)
                                      else "Invalid preset. No changes applied."})}

    event = execute.click(apply_action, [command, mode, previous, *controls], outputs, queue=False)
    event.then(None, [reply], [], _js="(value) => { window.snaprefResult(value); return []; }")
    event.then(panel_status, inputs, status, queue=False)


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
                gr.HTML('<span class="sr-tag">MOSS Base · v4</span><span class="sr-version">v1.3.0</span>')
            gr.Markdown("Put the **original** in img2img above and a **style example** below. "
                        "Set **[Moss-Image] Reference Method** to **Disable**.")
            with gr.Row():
                image = gr.Image(label="Style reference", type="pil", image_mode="RGBA", format="png",
                                 sources=["upload", "clipboard"], height=240, min_width=200, elem_id="sri-image")
                with gr.Column(min_width=200, elem_id="sri-controls"):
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
                gr.HTML('<span class="sr-tag">MOSS Base · v4</span><span class="sr-version">v1.3.0</span>')
            mode = gr.Radio(["Character", "Style", MIX, MULTI, ADV], value="Character", label="Mode", elem_id="sr-mode")
            hint = gr.Markdown(guidance("Character"), elem_id="sr-guidance")
            with gr.Accordion("Reference library", open=False, elem_id="sr-library"):
                gr.HTML(LIBRARY, elem_id="sr-tools")
                png = gr.Textbox(value="", elem_id="sr-png-data", container=False, interactive=True)
                png.do_not_save_to_config = True
                self.infotext_fields = [(png, pnginfo.from_info)]
                command = gr.Textbox(value="", elem_id="sr-request", container=False)
                reply = gr.Textbox(visible=False, value="")
                command.do_not_save_to_config = reply.do_not_save_to_config = True
                execute = gr.Button("Apply reference action", elem_id="sr-execute")
            weights, roles = {}, []

            def slot(label, key, height=210, index=None):
                ref = gr.Image(label=label, type="pil", image_mode="RGBA", format="png",
                               sources=["upload", "clipboard"], height=height, min_width=165, elem_id=key)
                if index is not None:
                    roles.append(gr.Radio(list(ROLES), value=DEFAULT_ROLES[index], label=f"Role {index+1}",
                                          visible=False, elem_id=f"sr-role-{index+1}", elem_classes=["sr-role"]))
                weights[key[3:]] = gr.Slider(0, 2, value=1., step=.05, label="Picture weight",
                                             elem_id=key + "-weight", elem_classes=["sr-weight"])
                # Forge persists controls by label, which would link all picture weights.
                weights[key[3:]].do_not_save_to_config = True
                return ref

            with gr.Row():
                with gr.Column(min_width=190, elem_id="sr-primary"):
                    image = slot("Character reference", "sr-image", index=0)
                    strength = gr.Slider(0, 2, value=1, step=.05, label="Strength", elem_id="sr-strength")
                with gr.Column(min_width=190, visible=False) as second_column:
                    person2 = slot("Character 2", "sr-person2")
                    conversation = gr.Button("Conversation", elem_id="sr-conversation", size="sm")
                    gr.HTML('<div class="sr-help">Character 0.75 · Fidelity 1 · Optional style 0.85</div>')
                with gr.Column(min_width=190, visible=False) as style_column:
                    with gr.Column(min_width=160, elem_id="sr-fixed-style") as fixed_style:
                        style_image = slot("Style reference", "sr-style")
                    with gr.Column(visible=False, elem_id="sr-advanced") as advanced_controls:
                        gr.HTML('<div class="sr-mix-title">Reference settings</div>')
                        separate = gr.Checkbox(label="Separate characters", value=False, elem_id="sr-separate")
                        gr.Markdown("Off combines views of one person. On uses one identity per Character or Both card. Describe each position in the prompt.")
                        gr.Markdown("Weight 1 is neutral. Zero skips a picture. The highest active weight also scales its role.")
                        reset_weights = gr.Button("Reset picture weights", size="sm", elem_id="sr-reset-weights")
                    style_strength = gr.Slider(0, 2, value=BLEND[2], step=.05, label="Style strength",
                                               elem_id="sr-style-strength")
            with gr.Row():
                fidelity = gr.Slider(0, 1, value=1, step=.05, label="Fidelity", elem_id="sr-fidelity")
                with gr.Column(min_width=155, elem_id="sr-presets"):
                    soft = gr.Button("More freedom", size="sm")
                    identity = gr.Button("Identity focused", visible=False, size="sm", elem_id="sr-identity")
                    reset = gr.Button("Reset sliders", size="sm")
            with gr.Accordion("Advanced settings", open=False, elem_id="sr-adjust"):
                scale = gr.Slider(0, 2, value=1, step=.05, label="Global strength", elem_id="sr-scale")
                scale.do_not_save_to_config = True
                gr.Markdown("Scales all active roles together across modes. 1 keeps the original balance. 0 bypasses SnapRef.")
            with gr.Column(visible=False, elem_id="sr-finish") as shared_panel:
                with gr.Row():
                    with gr.Column(min_width=175):
                        shared_image = slot("Shared style (optional)", "sr-shared", 145)
                    with gr.Column(min_width=180):
                        shared_strength = gr.Slider(0, 2, value=.85, step=.05,
                                                    label="Shared style strength", elem_id="sr-shared-strength")
                        gr.Markdown("Leave empty for character guidance alone. Use up to three people with style.")
            with gr.Column(visible=False) as people_panel:
                with gr.Accordion("More characters · optional", open=False):
                    with gr.Row():
                        with gr.Column(min_width=175):
                            person3 = slot("Character 3", "sr-person3", 150)
                        with gr.Column(min_width=175):
                            person4 = slot("Character 4", "sr-person4", 150)
                    gr.Markdown("Loaded portraits remain active when collapsed.")
                    clear_people = gr.Button("Clear characters 3 and 4", size="sm")
                    clear_people.click(lambda: (None, None), outputs=[person3, person4], queue=False)
            with gr.Column(visible=False) as mixed_views:
                with gr.Accordion("Additional references · one per role", open=False):
                    with gr.Row():
                        with gr.Column(min_width=175):
                            char_extra = slot("Extra character view", "sr-char-extra", 160)
                        with gr.Column(min_width=175):
                            style_extra = slot("Extra style example", "sr-style-extra", 160)
                    clear_mix = gr.Button("Clear both extras", size="sm")
                    clear_mix.click(lambda: (None, None), outputs=[char_extra, style_extra], queue=False)
            with gr.Accordion("Additional references", open=False, elem_id="sr-views") as single_views:
                gr.Markdown("Shared by Character, Style and Advanced Mix. Loaded images stay active when collapsed.")
                with gr.Row():
                    extras = []
                    for i in range(2, 5):
                        with gr.Column(min_width=180, elem_classes=["sr-extra"]):
                            extras.append(slot(f"Reference {i}", f"sr-view-{i}", 175, index=i-1))
                clear = gr.Button("Clear extra references", size="sm")
                clear.click(lambda: (None, None, None), outputs=extras, queue=False)
            status = gr.Markdown(panel_status(False, None, 1), elem_id="sr-status")
            gr.HTML('<div class="sr-help">The first image carries across modes. Transparency becomes white.</div>')
            previous = gr.State(("Character", {}))
            sliders = [strength, fidelity, style_strength]
            layout = [hint, style_column, single_views, mixed_views, image, *sliders,
                         identity, soft, reset, previous, second_column, shared_panel, people_panel,
                         fixed_style, advanced_controls, *roles]
            mode.input(switch_mode, [mode, previous, *sliders], layout, queue=False)
            identity.click(lambda: IDENTITY, outputs=sliders, queue=False)
            soft.click(lambda: (.5, 1.), outputs=[strength, fidelity], queue=False)
            conversation.click(lambda: (.75, 1., .85), outputs=[strength, fidelity, shared_strength], queue=False)
            multi_inputs = [person2, person3, person4, shared_image, shared_strength]
            weight_inputs = [weights[k] for k in SLOTS]
            def reset_mode(m):
                # Weights follow the image. Clear only the slots used by this mode.
                slots = {"Character": (0, 1, 2, 3), "Style": (0, 1, 2, 3), ADV: (),
                         MIX: (0, 4, 5, 6), MULTI: (0, 7, 8, 9, 10)}
                values = [1. if i in slots[m] else gr.update() for i in range(len(SLOTS))]
                return (*defaults(m), .85 if m == MULTI else gr.update(), *values)

            reset.click(reset_mode, inputs=mode, outputs=[*sliders, shared_strength, *weight_inputs], queue=False)
            weight_reset = reset_weights.click(lambda: (1.,) * 4, outputs=weight_inputs[:4], queue=False)
            options = [*weight_inputs, *roles, separate, scale]
            inputs = [enabled, image, strength, mode, style_image, style_strength, char_extra, style_extra, *extras, *multi_inputs, *options]
            weight_reset.then(panel_status, inputs, status, queue=False)
            install_library(execute, command, reply, mode, previous, layout,
                            [*sliders, shared_strength, scale],
                            [image, *extras, style_image, char_extra, style_extra, *multi_inputs[:4]],
                            weight_inputs, roles, separate, inputs, status)
            for component in inputs:
                listener = component.input if component in weight_inputs + roles + [separate, scale] else component.change
                listener(panel_status, inputs, status, queue=False)
        return [enabled, image, strength, fidelity, *extras, mode, style_image, style_strength, char_extra, style_extra, *multi_inputs, *options]

    def process_before_every_sampling(self, p, enabled=False, image=None, strength=None, fidelity=1.,
                                      view2=None, view3=None, view4=None, mode="Character", style_image=None,
                                      style_strength=BLEND[2], char_extra=None, style_extra=None, person2=None,
                                      person3=None, person4=None, shared_image=None, shared_strength=.85, *options, **kwargs):
        if self.is_img2img:
            mode = "Style"
        if mode == "Mix":
            mode = MIX
        if strength is None:
            strength = defaults(mode)[0]
        if not enabled or (strength == 0 and (mode not in (MIX, ADV) or style_strength == 0)):
            return
        objects = p.sd_model.forge_objects
        try:
            if self.is_img2img:
                if getattr(p, "image_mask", None) is not None or getattr(p, "mask", None) is not None:
                    raise ValueError("SnapRef Style requires whole-image img2img. Remove the mask or disable SnapRef.")
                if shared.opts.moss_do_reference != "Disable":
                    raise ValueError("Set [Moss-Image] Reference Method to Disable for SnapRef img2img.")
            images = (image, view2, view3, view4, style_image, char_extra, style_extra,
                      person2, person3, person4, shared_image)
            groups = resolve(mode, images, strength, style_strength, shared_strength, options)
            if not groups:
                return
            from snapref_moss import engine
            dm = objects.unet.model.diffusion_model
            if not isinstance(dm, engine.moss.MOSSImage):
                raise ValueError("Select MOSS Image Base before enabling SnapRef.")
            if getattr(p, "enable_hr", False):
                raise ValueError("Disable Hires. fix for this single-pass version.")
            if not 0 <= fidelity <= 1:
                raise ValueError("Strength must be 0–2 and fidelity 0–1.")
            problem = adapter_problem(WEIGHTS)
            if problem:
                raise ValueError(problem)
            branches, digests, grids, roles = [], [], [], []
            prepared = {}
            for name, gain, cards in groups:
                latents = []
                for card in cards:
                    if card.slot not in prepared:
                        rgb = picture(card.image)
                        digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
                        prepared[card.slot] = (engine.prepare(objects.vae, rgb), digest[:16])
                    latent, digest = prepared[card.slot]
                    latents.append(latent)
                    digests.append(digest)
                    grids.append(f"{latent.shape[-1]}x{latent.shape[-2]}")
                    roles.append(name)
                branches.append((name, latents, gain, [card.weight for card in cards]))
            banks = [z for _, group, _, _ in branches for z in group]
            extra = sum(z.shape[-2] * z.shape[-1] for z in banks[1:])
            # Leave headroom for the full Style adapter and the second read.
            reserve = 2 * 1024**3 if "Style" in roles else 0
            unet = objects.unet.clone()
            previous = unet.model_options.get("model_function_wrapper")
            if reserve or extra:
                unet.add_extra_preserved_memory_during_sampling(extra * 640 * 1024 + reserve)
            state = engine.Session(branches, WEIGHTS, fidelity)
            p.snapref_session = state
            unet.set_model_unet_function_wrapper(bind(dm, state, previous))
            objects.unet = unet
            p.extra_generation_params.update({
                "SnapRef": f"{mode} v4 FP8",
                "SnapRef fidelity": fidelity, "SnapRef reference": "+".join(digests),
                "SnapRef grid": "+".join(grids), "SnapRef views": len(banks),
                "SnapRef background": "keep",
            })
            if not self.is_img2img:
                p.extra_generation_params["SnapRef global strength"] = options[16] if len(options) > 16 else 1.
                active = {c.slot: c for _, _, cards in groups for c in cards}
                p.extra_generation_params["SnapRef cards"] = " + ".join(
                    f"{slot} {active[slot].role} {active[slot].weight:g}" for slot in SLOTS if slot in active)
                if mode == ADV:
                    p.extra_generation_params["SnapRef separate"] = bool(len(options) >= 16 and options[15])
            if mode == MULTI:
                p.extra_generation_params.update({"SnapRef character strength": strength,
                                                  "SnapRef characters": len(groups[0][2]),
                                                  "SnapRef style strength": shared_strength if "Style" in roles else 0})
            elif mode in (MIX, ADV):
                p.extra_generation_params.update({"SnapRef character strength": strength,
                                                  "SnapRef style strength": style_strength,
                                                  "SnapRef roles": "+".join(roles)})
            else:
                p.extra_generation_params["SnapRef strength"] = strength
        except Exception as exc:
            # Forge swallows exceptions from script hooks. Stop at the next
            # call on this request's sampler, before loading a failed UNet
            # clone into the GPU model manager. Never patch the sampler class.
            reject = fail(str(exc))
            method = "sample_img2img" if self.is_img2img else "sample"
            try:
                setattr(p.sampler, method, reject)
            except (AttributeError, TypeError):
                # Nonstandard read-only sampler. Keep the original fail-closed path.
                objects.unet = objects.unet.clone()
                objects.unet.set_model_unet_function_wrapper(reject)

    def postprocess_batch(self, p, *args, **kwargs):
        p.snapref_session = None

    def postprocess(self, p, processed, *args):
        p.snapref_session = None
