# SPDX-License-Identifier: AGPL-3.0-only
"""Forge txt2img and img2img panels and request lifecycle for SnapRef MOSS."""
import json
from pathlib import Path
import weakref

import gradio as gr
from modules import scripts, shared
from modules.paths_internal import models_path

from snapref_moss.vendor import imaging
from snapref_moss import ref_fast, presets, pnginfo, region_record, foreground as fg
from snapref_moss.references import ADV, DEFAULT_ROLES, MIX, MULTI, ROLES, SLOTS, link_source, resolve
from snapref_moss.validation import adapter_problem, check_size

FOLDER = Path(models_path) / "snapref_moss"


# Slider order is primary strength, fidelity, style strength.
BLEND = (.5, 1., .85)
IDENTITY = (1., 1., .35)
SINGLE = (1., 1., BLEND[2])


def adapter_note(value, mode):
    path = FOLDER / fg.FILES[value]
    problem = adapter_problem(path)
    if value == ref_fast.FAST:
        note = ("One portrait in Character mode. Fidelity 1 guides only the positive prompt. "
                "Any lower value guides both CFG branches. Use SnapRef v4 for multiple views or regions.")
        if mode != "Character":
            note = "**Switch to Character or select SnapRef v4 to use this mode.**"
        link = ref_fast.URL
    else:
        note = "All modes and regional assignments."
        link = "https://huggingface.co/0ppxnhximxr/SnapRef-Moss-v4"
    if problem:
        return f"{problem} [Download weights]({link})"
    return f"**Ready · {value}** · {note}"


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
    precision, background, masks = fg.settings(options)
    problem = adapter_problem(FOLDER / fg.FILES[precision])
    if problem:
        return problem
    try:
        images = (image, view2, view3, view4, style_image, char_extra, style_extra,
                  person2, person3, person4, shared_image)
        groups = resolve(mode, images, strength, style_strength, shared_strength, options)
        if precision == ref_fast.FAST:
            ref_fast.compatible(mode, groups)
        fg.check_masks(groups, background, masks)
        for _, _, cards in groups:
            for card in cards:
                check_size(card.image)
    except ValueError as exc:
        return str(exc)
    if not groups:
        return "Off · No active references"
    info = f"Ready · {precision} · {background if groups[0][0] != 'Style' else 'Full image'}"
    if mode == MULTI and groups[0][0] == MULTI:
        finish = f"Shared style at {groups[-1][1]:g}" if len(groups) == 2 else "Shared style off"
        return f"{info} · {len(groups[0][2])} characters at {groups[0][1]:g} · {finish}"
    if mode in ("Character", "Style"):
        cards = groups[0][2]
        w, h = imaging.ref_size(*cards[0].image.size)
        label = "reference" if len(cards) == 1 else "references"
        return f"{info} · {mode} · {len(cards)} {label} · strength {groups[0][1]:g} · primary {w} × {h}"
    parts = [f"{name} × {len(cards)} at {gain:g}" for name, gain, cards in groups]
    if mode == ADV:
        parts.append(f"{sum(len(cards) for _, _, cards in groups)}/4 reads")
    return info + " · " + " · ".join(parts)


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
                    roles, separate, inputs, status, precision, background, mask_inputs, link_input):
    mask_keys = (*fg.MASK_SLOTS, "style")
    controls = [*levels, *images, *weights, *roles, separate, precision, background, *mask_inputs, link_input]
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
            adapter, bg = values[32:34]
            masks = dict(zip(mask_keys, values[34:]))
            link = link_source(current, values[-1]) if current == MIX else ""
            if action in ("add", "swap"):
                data["link"] = link
            if action == "clear":
                link = ""
            if action in ("load", "validate"):
                source = data["preset"]
                if not isinstance(source, dict):
                    raise ValueError("Invalid preset.")
                adapter, bg = fg.validate(source.get("adapter", "FP8"), source.get("background", "Keep"))
                link = link_source(source["mode"], source.get("link"))
                ids = presets.LAYOUTS[source["mode"]]
                encoded = source.get("masks", [None]*len(ids))
                if not isinstance(encoded, list) or len(encoded) != len(ids):
                    raise ValueError("Invalid mask count.")
                masks.update({SLOTS[i]: presets.unpack(v) for i, v in zip(ids, encoded)})

            def check_preset(target, levels, refs, ws, rs, sep):
                if adapter == ref_fast.FAST:
                    c, fidelity, s, shared_gain, scale = levels
                    groups = resolve(target, refs, c, s, shared_gain, [*ws, *rs, sep, scale])
                    ref_fast.compatible(target, groups)

            def mapping(target, levels, refs, ws, rs, sep, hashes):
                raw = data.get("regional") if action == "save" else source.get("regional")
                if raw is not None:
                    if adapter == ref_fast.FAST:
                        raise ValueError("Regional presets require SnapRef v4.")
                    return region_record.for_preset(raw, target, levels, refs, ws, rs, sep,
                        {SLOTS[i]: h for i, h in zip(presets.LAYOUTS[target], hashes)}, link)

            def attach(saved, target, refs, ws, rs, sep):
                check_preset(target, saved["levels"], refs, ws, rs, sep)
                ids = presets.LAYOUTS[target]
                if target == MIX:
                    refs = list(refs)
                    if link:
                        unused = 4 if link == "image" else 0
                        refs[unused] = None
                        masks.pop(SLOTS[unused], None)
                    if link != "style":
                        masks.pop("style", None)
                if target == "Style":
                    masks.clear()
                saved.update(adapter=adapter, background=bg,
                             masks=[presets.pack(masks.get(SLOTS[i])) if bg == "Manual" else None for i in ids])
                saved["hashes"] = [fg.fingerprint(refs[i], bg, masks.get(SLOTS[i])) if refs[i] is not None else None
                                   for i in ids]
                record = mapping(target, saved["levels"], refs, ws, rs, sep, saved["hashes"])
                if record:
                    saved["regional"] = record
                if len(json.dumps(saved)) > presets.LIMIT:
                    raise ValueError("Preset exceeds 64 MiB with masks.")
                return {reply: json.dumps({"preset": saved})}

            if action == "validate":
                target, settings, refs, ws, rs, sep = presets.restore(
                    data["preset"], [None] * 11, [1.] * 11, DEFAULT_ROLES, False)
                saved = presets.save(target, settings, refs, ws, rs, sep, link)
                return attach(saved, target, refs, ws, rs, sep)
            if action == "save":
                saved = presets.save(current, gains, pics, amounts, labels, split, link)
                return attach(saved, current, pics, amounts, labels, split)
            result = {}
            record = None
            if action == "load":
                target, gains, pics, amounts, labels, split = presets.restore(
                    data["preset"], pics, amounts, labels, split)
                check_preset(target, gains, pics, amounts, labels, split)
                result[precision], result[background] = adapter, bg
                if data.get("png") or source.get("regional") is not None:
                    actual = [fg.fingerprint(pics[i], bg, masks.get(SLOTS[i])) if pics[i] is not None else None
                              for i in presets.LAYOUTS[target]]
                    record = mapping(target, gains, pics, amounts, labels, split, actual)
                    if data.get("png") and data["preset"]["hashes"] != actual:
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
                if action == "clear":
                    masks.clear()
                elif action == "swap":
                    a, b = (SLOTS[presets.LAYOUTS[current][i]] for i in data["pair"])
                    if link and ("style" if link == "image" else "image") in (a, b):
                        raise ValueError("Unlink the reference before swapping the separate picture.")
                    if (a not in fg.MASK_SLOTS or b not in fg.MASK_SLOTS) and (masks.get(a) or masks.get(b)):
                        raise ValueError("Clear the mask before swapping into a Style-only slot.")
                    masks[a], masks[b] = masks.get(b), masks.get(a)
                pics, amounts, labels = presets.arrange(action, data, current, pics, amounts, labels)
                if action == "add":
                    for i in presets.LAYOUTS[current]:
                        if values[5+i] is None:
                            masks.pop(SLOTS[i], None)
                    try:
                        presets.validate(current, gains, pics, amounts, labels, split, link)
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
            if action in ("clear", "load"):
                result[link_input] = link
            result[reply] = json.dumps({"message": message, "regional": record})
            result.update({control: masks.get(key) for key, control in zip(mask_keys, mask_inputs)})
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

    def ui(self, is_img2img):
        initial = "Style" if is_img2img else "Character"
        prefix = "sri-" if is_img2img else "sr-"
        root = "snapref-restyle" if is_img2img else "snapref-character"
        with gr.Accordion("SnapRef MOSS", open=False, elem_id=root):
            if is_img2img:
                gr.Markdown("Put the **original** in img2img and references below. Set **[Moss-Image] Reference Method** "
                            "to **Disable**. Try denoising 0.45 for subtle changes or 0.65 for a stronger redraw.")
            with gr.Row():
                enabled = gr.Checkbox(label="Enable", value=False, elem_id=prefix + "enable")
                gr.HTML('<span class="sr-tag">MOSS Base</span><span class="sr-version">v1.5.0</span>')
            precision = gr.Radio([("SnapRef v4 · FP8", "FP8"), ("SnapRef v4 · FP32", "FP32"),
                                  ("Ref Fast v2 · Recommended", ref_fast.FAST)], value="FP8",
                                 label="Reference adapter", elem_id=prefix + "precision")
            adapter_info = gr.Markdown(adapter_note("FP8", initial), elem_id=prefix + "availability")
            mode = gr.Radio(["Character", "Style", MIX, MULTI, ADV], value=initial, label="Mode", elem_id=prefix + "mode")
            for field in (precision, mode):
                field.change(adapter_note, [precision, mode], adapter_info, queue=False)
            mode.do_not_save_to_config = True
            hint = gr.Markdown(guidance(initial), elem_id=prefix + "guidance")
            gr.HTML('<div class="sr-region"></div>', elem_id=prefix + "regions")
            regional_config = gr.Textbox(value="", interactive=True, container=False, elem_id=prefix + "regional-config")
            inspect_request = gr.Textbox(value="", interactive=True, container=False, elem_id=prefix + "regional-query")
            inspect_result = gr.Textbox(visible=False, value="")
            inspect_button = gr.Button("Read regional inputs", elem_id=prefix + "regional-read")
            for control in (regional_config, inspect_request, inspect_result):
                control.do_not_save_to_config = True
            if not is_img2img:
                with gr.Accordion("Reference library", open=False, elem_id=prefix + "library"):
                    gr.HTML(LIBRARY, elem_id=prefix + "tools")
                    png = gr.Textbox(value="", elem_id=prefix + "png-data", container=False, interactive=True)
                    png.do_not_save_to_config = True
                    self.infotext_fields = [(png, pnginfo.from_info)]
                    command = gr.Textbox(value="", elem_id=prefix + "request", container=False)
                    reply = gr.Textbox(visible=False, value="")
                    command.do_not_save_to_config = reply.do_not_save_to_config = True
                    execute = gr.Button("Apply reference action", elem_id=prefix + "execute")
            masks, weights, roles = {}, {}, []
            with gr.Accordion("Character background", open=False, elem_id=prefix + "adapter"):
                background = gr.Radio(list(fg.BACKGROUNDS), value="Keep", label="Character background",
                                      elem_id=prefix + "background")
                precision.do_not_save_to_config = background.do_not_save_to_config = True
                gr.Markdown("**Keep** reads the full picture. **Transparency** uses PNG alpha. "
                            "**Manual** adds mask uploads below each portrait. White excludes, black keeps. "
                            "Match the reference dimensions. Unmasked pictures use alpha if present. "
                            "**Remove** uses alpha first, then local isnetis.onnx on CPU. Style always reads the whole picture.")


            def slot(label, key, height=210, index=None):
                ref = gr.Image(label=label, type="pil", image_mode="RGBA", format="png",
                               sources=["upload", "clipboard"], height=height, min_width=165, elem_id=prefix + key[3:])
                if index is not None:
                    roles.append(gr.Radio(list(ROLES), value=DEFAULT_ROLES[index], label=f"Role {index+1}",
                                          visible=False, elem_id=prefix + f"role-{index+1}", elem_classes=["sr-role"]))
                weights[key[3:]] = gr.Slider(0, 2, value=1., step=.05, label="Picture weight",
                                             elem_id=prefix + key[3:] + "-weight", elem_classes=["sr-weight"])
                # Forge persists controls by label, which would link all picture weights.
                weights[key[3:]].do_not_save_to_config = True
                if key[3:] in fg.MASK_SLOTS or key == "sr-style":
                    mask = gr.Image(label="Exclude white · keep black", type="pil", image_mode="RGB", format="png",
                                    sources=["upload", "clipboard"], height=135, min_width=150, visible=False,
                                    elem_id=prefix + key[3:] + "-mask")
                    masks[key[3:]] = mask
                    ref.input(lambda: None, outputs=mask, queue=False)
                return ref

            link_input = gr.Textbox(value="", container=False, interactive=True, elem_id=prefix + "link-source")
            link_input.do_not_save_to_config = True
            gr.HTML('<div class="sr-link-bar"></div>', elem_id=prefix + "link")
            with gr.Row(elem_id=prefix + "mix-row"):
                with gr.Column(min_width=190, elem_id=prefix + "primary"):
                    image = slot(initial + " reference", "sr-image", index=0)
                    strength = gr.Slider(0, 2, value=1, step=.05, label="Strength", elem_id=prefix + "strength")
                with gr.Column(min_width=190, visible=False) as second_column:
                    person2 = slot("Character 2", "sr-person2")
                    conversation = gr.Button("Conversation", elem_id=prefix + "conversation", size="sm")
                    gr.HTML('<div class="sr-help">Character 0.75 · Fidelity 1 · Optional style 0.85</div>')
                with gr.Column(min_width=190, visible=False, elem_id=prefix + "style-column") as style_column:
                    with gr.Column(min_width=160, elem_id=prefix + "fixed-style") as fixed_style:
                        style_image = slot("Style reference", "sr-style")
                    with gr.Column(visible=False, elem_id=prefix + "advanced") as advanced_controls:
                        gr.HTML('<div class="sr-mix-title">Reference settings</div>')
                        separate = gr.Checkbox(label="Separate characters", value=False, elem_id=prefix + "separate")
                        gr.Markdown("Off combines views of one person. On uses one identity per Character or Both card. Describe each position in the prompt.")
                        gr.Markdown("Weight 1 is neutral. Zero skips a picture. The highest active weight also scales its role.")
                        reset_weights = gr.Button("Reset picture weights", size="sm", elem_id=prefix + "reset-weights")
                    style_strength = gr.Slider(0, 2, value=BLEND[2], step=.05, label="Style strength",
                                               elem_id=prefix + "style-strength")
            with gr.Row():
                fidelity = gr.Slider(0, 1, value=1, step=.05, label="Fidelity", elem_id=prefix + "fidelity")
                with gr.Column(min_width=155, elem_id=prefix + "presets"):
                    soft = gr.Button("More freedom", size="sm")
                    identity = gr.Button("Identity focused", visible=False, size="sm", elem_id=prefix + "identity")
                    reset = gr.Button("Reset sliders", size="sm")
            with gr.Accordion("Advanced settings", open=False, elem_id=prefix + "adjust"):
                scale = gr.Slider(0, 2, value=1, step=.05, label="Global strength", elem_id=prefix + "scale")
                scale.do_not_save_to_config = True
                gr.Markdown("Scales all active roles together across modes. 1 keeps the original balance. 0 bypasses SnapRef.")
            with gr.Column(visible=False, elem_id=prefix + "finish") as shared_panel:
                with gr.Row():
                    with gr.Column(min_width=175):
                        shared_image = slot("Shared style (optional)", "sr-shared", 145)
                    with gr.Column(min_width=180):
                        shared_strength = gr.Slider(0, 2, value=.85, step=.05,
                                                    label="Shared style strength", elem_id=prefix + "shared-strength")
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
                    clear_people.click(lambda: (None,) * 4, outputs=[person3, person4, masks["person3"], masks["person4"]], queue=False)
            with gr.Column(visible=False) as mixed_views:
                with gr.Accordion("Additional references · one per role", open=False):
                    with gr.Row():
                        with gr.Column(min_width=175):
                            char_extra = slot("Extra character view", "sr-char-extra", 160)
                        with gr.Column(min_width=175):
                            style_extra = slot("Extra style example", "sr-style-extra", 160)
                    clear_mix = gr.Button("Clear both extras", size="sm")
                    clear_mix.click(lambda: (None,) * 3, outputs=[char_extra, style_extra, masks["char-extra"]], queue=False)
            with gr.Accordion("Additional references", open=False, elem_id=prefix + "views") as single_views:
                gr.Markdown("Shared by Character, Style and Advanced Mix. Loaded images stay active when collapsed.")
                with gr.Row():
                    extras = []
                    for i in range(2, 5):
                        with gr.Column(min_width=180, elem_classes=["sr-extra"]):
                            extras.append(slot(f"Reference {i}", f"sr-view-{i}", 175, index=i-1))
                clear = gr.Button("Clear extra references", size="sm")
                clear.click(lambda: (None,) * 6, outputs=[*extras, *(masks[k] for k in SLOTS[1:4])], queue=False)
            status = gr.Markdown(panel_status(False, None, 1), elem_id=prefix + "status")
            gr.HTML('<div class="sr-help">The first image carries across modes. Style reads the full picture with transparency on white.</div>')
            previous = gr.State((initial, {}))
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
            mask_inputs = [masks[k] for k in fg.MASK_SLOTS]

            def show_masks(bg, m, source, *labels):
                return [gr.update(visible=bg == "Manual" and m != "Style" and
                                  not (m == ADV and i < 4 and labels[i] == "Style"))
                        for i in range(len(mask_inputs))] + [
                            gr.update(visible=bg == "Manual" and m == MIX and source == "style")]

            for control in [mode, background, link_input, *roles]:
                control.change(show_masks, [background, mode, link_input, *roles], [*mask_inputs, masks["style"]], queue=False)
            options = [*weight_inputs, *roles, separate, scale, precision, background, *mask_inputs]
            extended = [*options, regional_config, link_input, masks["style"]]
            inputs = [enabled, image, strength, mode, style_image, style_strength, char_extra, style_extra, *extras, *multi_inputs, *extended]
            from snapref_moss.layout import snapshot
            inspection = inspect_button.click(snapshot, [inspect_request, mode, strength, style_strength,
                shared_strength, image, *extras, style_image, char_extra, style_extra, *multi_inputs[:4],
                *extended], inspect_result, queue=False)
            inspection.then(None, [inspect_result], [], _js=
                "(result) => { window.snaprefRegions?.['" + prefix + "']?.(result); return []; }")
            weight_reset.then(panel_status, inputs, status, queue=False)
            if not is_img2img:
                install_library(execute, command, reply, mode, previous, layout,
                                [*sliders, shared_strength, scale],
                                [image, *extras, style_image, char_extra, style_extra, *multi_inputs[:4]],
                                weight_inputs, roles, separate, inputs, status, precision, background, [*mask_inputs, masks["style"]], link_input)
            for component in inputs:
                if component is regional_config:
                    continue
                listener = component.input if component in weight_inputs + roles + [separate, scale] else component.change
                listener(panel_status, inputs, status, queue=False)
        return [enabled, image, strength, fidelity, *extras, mode, style_image, style_strength, char_extra, style_extra, *multi_inputs, *extended]

    def process_before_every_sampling(self, p, enabled=False, image=None, strength=None, fidelity=1.,
                                      view2=None, view3=None, view4=None, mode=None, style_image=None,
                                      style_strength=BLEND[2], char_extra=None, style_extra=None, person2=None,
                                      person3=None, person4=None, shared_image=None, shared_strength=.85, *options, **kwargs):
        if mode is None:
            mode = "Style" if self.is_img2img else "Character"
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
                    raise ValueError("SnapRef requires whole-image img2img. Remove the mask or disable SnapRef.")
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
            precision, background, masks = fg.settings(options)
            if precision == ref_fast.FAST:
                ref_fast.compatible(mode, groups)
            weights = FOLDER / fg.FILES[precision]
            fg.check_masks(groups, background, masks)
            problem = adapter_problem(weights)
            if problem:
                raise ValueError(problem)
            branches, digests, grids, roles = [], [], [], []
            prepared = {}
            for name, gain, cards in groups:
                latents = []
                for card in cards:
                    bg = "Keep" if name == "Style" else background
                    # Match the two-upload path, including both VAE calls, for fixed mix.
                    key = (card.slot, bg, name if mode == MIX else None)
                    if key not in prepared:
                        mask = masks.get(card.slot) if mode != "Style" else None
                        rgb, keep = fg.prepare(card.image, bg, mask, FOLDER)
                        digest = fg.fingerprint(card.image, background, mask)
                        prepared[key] = (engine.prepare(objects.vae, rgb), keep, digest)
                    latent, keep, digest = prepared[key]
                    latents.append((latent, keep))
                    digests.append(digest)
                    grids.append(f"{latent.shape[-1]}x{latent.shape[-2]}")
                    roles.append(name)
                branches.append((name, latents, gain, [card.weight for card in cards]))
            banks = [z for _, group, _, _ in branches for z, _ in group]
            extra = sum(z.shape[-2] * z.shape[-1] for z in banks[1:])
            # Leave headroom for the full Style adapter and the second read.
            # Ref Fast holds the target projections, reference KV and original
            # rotary axes outside Forge's model manager. Allow for transient projections.
            reserve = 2 * 1024**3 if "Style" in roles or precision == ref_fast.FAST else 0
            unet = objects.unet.clone()
            previous = unet.model_options.get("model_function_wrapper")
            if reserve or extra:
                unet.add_extra_preserved_memory_during_sampling(extra * 640 * 1024 + reserve)
            regions = None
            if len(options) > 27 and options[27]:
                from snapref_moss import regional
                portraits = [c for role, _, cards in groups if role != "Style" for c in cards]
                regions = regional.bind(options[27], p.prompts, (p.width, p.height), portraits,
                                        digests[:len(portraits)])
                if regions is not None:
                    if precision == ref_fast.FAST:
                        raise ValueError("Regional assignments require SnapRef v4. Disable regions for Ref Fast.")
                    p.extra_generation_params["SnapRef regions"] = region_record.encode(regions.record)
                    p.extra_generation_params["SnapRef regional"] = "v1"
                    p.extra_generation_params["SnapRef mapping"] = str(regions.targets)
                    p.extra_generation_params["SnapRef regional settings"] = (
                        f"{regions.influence:g}/{regions.feather:g}/{regions.outside:g}")
            state = engine.Session(branches, weights, fidelity, regions)
            p.snapref_session = state
            unet.set_model_unet_function_wrapper(bind(dm, state, previous))
            objects.unet = unet
            p.extra_generation_params.update({
                "SnapRef": f"{mode} {precision}" if precision == ref_fast.FAST else f"{mode} v4 {precision}",
                "SnapRef fidelity": fidelity, "SnapRef reference": "+".join(digests),
                "SnapRef grid": "+".join(grids), "SnapRef views": len(banks),
                "SnapRef background": background.lower(),
                "SnapRef keys": "+".join(str(len(k) if k is not None else z.shape[-2] * z.shape[-1])
                                         for _, group, _, _ in branches for z, k in group),
            })
            p.extra_generation_params["SnapRef global strength"] = options[16] if len(options) > 16 else 1.
            active = {c.slot: c for _, _, cards in groups for c in cards}
            p.extra_generation_params["SnapRef cards"] = " + ".join(
                f"{slot} {active[slot].role} {active[slot].weight:g}" for slot in SLOTS if slot in active)
            if mode == MIX and len(options) > 28 and options[28]:
                p.extra_generation_params["SnapRef shared source"] = options[28]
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
        state = getattr(p, "snapref_session", None)
        if state is not None and state.regional is not None:
            print(f"SnapRef regional reads executed: {state.regional.calls}", flush=True)
        p.snapref_session = None

    def postprocess(self, p, processed, *args):
        p.snapref_session = None
