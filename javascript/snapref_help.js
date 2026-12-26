// SPDX-License-Identifier: AGPL-3.0-only
"use strict";

(() => {
    function attach(panel, restyle) {
        if (panel.dataset.helpReady) return;
        panel.dataset.helpReady = "true";

        const help = {
            Character: [
                "Controls how strongly the portrait guides the face, hair and outfit. Character can also carry over the art style of the portrait. Start at 1. Try 0.5 for more freedom in style or pose.",
                "At 1, only the positive prompt gets character guidance. Lower values also guide the negative branch, which can loosen the likeness when CFG is above 1."
            ],
            Style: [
                "Controls how strongly the example guides lines, shading and color. Lower it if the example’s costume or facial features creep in.",
                "At 1, only the positive prompt gets style guidance. Lower values also guide the negative branch, which can soften the style effect when CFG is above 1."
            ],
            "Multiple Characters": [
                "Controls likeness for everyone. Portraits can also carry over their art style. Start at 1 for outfits or try Conversation at 0.75 for more freedom to turn. At zero all SnapRef guidance stops.",
                "Applies to all characters and shared style. Start at 1. Lower values can soften the match under CFG.",
                "",
                "One rendering example for the entire scene. Try 0.85 for a strong finish or 0.35 to protect costumes. Empty or zero turns style off."
            ],
            "Character + Style": [
                "Raise this to recover hair, facial features or clothing from the character reference. Character can also carry over the art style of the portrait. Lower it to give Style more influence. Zero ignores the character images.",
                "Shared by both references. At 1, only the positive prompt gets guidance. Lower values can loosen both matches under CFG. Use the strength sliders to change their balance.",
                "Raise this to borrow more linework, shading and color from the style reference. Lower it if the outfit changes. Zero ignores the style images."
            ]
        };
        help["Advanced Mix"] = help["Character + Style"];
        const weightHelp = "1 is neutral. Zero skips this picture. Relative weights balance pictures in a role. The highest active weight multiplies the strength of that role. Both applies the weight to both roles.";
        const guide = document.createElement("details");
        guide.className = "sr-balance";
        guide.innerHTML = '<summary>Balancing character and style</summary>' +
            '<p>Start at <b>0.5 Character / 0.85 Style</b>. If the face or outfit drifts, raise Character first. If the reference still changes the costume, lower Style or try Identity focused (1 / 0.35).</p>' +
            '<p>For more of the target finish, raise Style in small steps. Keep Fidelity at 1 and reuse the same seed while comparing. The strengths are independent and can add up to more than 1.</p>';
        const tip = document.createElement("div");
        tip.id = restyle ? "sri-tooltip" : "sr-tooltip";
        tip.setAttribute("role", "tooltip");
        tip.hidden = true;
        document.body.append(tip);
        let active, anchor;
        function close() {
            active?.removeAttribute("aria-describedby");
            active = null;
            tip.hidden = true;
        }
        function show(button) {
            close();
            active = button;
            tip.textContent = button.dataset.help;
            tip.hidden = false;
            button.setAttribute("aria-describedby", tip.id);
            const r = button.getBoundingClientRect();
            anchor = r;
            tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, r.left + (r.width - tip.offsetWidth) / 2)) + "px";
            tip.style.top = (r.top > tip.offsetHeight + 12 ? r.top - tip.offsetHeight - 6 : r.bottom + 6) + "px";
        }
        const bleed = document.createElement("button");
        bleed.type = "button";
        const prefix = restyle ? "sri-" : "sr-";
        bleed.id = prefix + "bleed";
        bleed.className = "sr-info";
        bleed.textContent = "ⓘ Character bleed";
        bleed.dataset.help = "Traits can cross between people even when everyone stands in the right place. Describe each person’s position and distinctive features. Check ears, freckles, hair and clothing at full size. If traits cross over, try a different seed or lineup.";
        bleed.onfocus = bleed.onmouseenter = bleed.onclick = () => show(bleed);
        bleed.onblur = bleed.onmouseleave = close;

        // Persist explicit choices per panel. A preset or PNG may override one
        // request without silently replacing the user's preferred adapter.
        const adapterKey = "snapref.adapter." + prefix;
        const adapter = "#" + prefix + "precision input";
        let restored = false;
        panel.addEventListener("change", e => {
            if (!e.target.matches(adapter)) return;
            restored = true;
            try { localStorage.setItem(adapterKey, e.target.value); } catch {}
            close();
            refresh();
        });
        function restoreAdapter() {
            if (restored) return;
            const radios = Array.from(panel.querySelectorAll(adapter));
            if (!restored && radios.length === 3 && radios.some(r => r.checked)) {
                restored = true;
                try {
                    const saved = localStorage.getItem(adapterKey);
                    const match = radios.find(r => r.value === saved);
                    if (match && !match.checked) match.click();
                } catch {}
            }
        }
        // Wait for Gradio to attach change handlers before restoring the radio.
        if (typeof onAfterUiUpdate === "function") onAfterUiUpdate(restoreAdapter);
        else setTimeout(restoreAdapter, 600);

        function refresh() {
            const radios = Array.from(panel.querySelectorAll(adapter));
            const fast = radios.some(r => r.checked && r.value === "Ref Fast v2");
            panel.classList.toggle("sr-fast", fast);
            const mode = panel.querySelector("#" + prefix + "mode input:checked")?.value;
            const hint = panel.querySelector("#" + prefix + "guidance");
            if (!help[mode]) return;
            const status = panel.querySelector(restyle ? "#sri-status" : "#sr-status");
            if (status) {
                const text = status.textContent.trim();
                status.dataset.state = text.startsWith("Off") ? "off" : text.startsWith("Ready") ? "ready" : "check";
            }
            if (hint && !guide.isConnected) hint.after(guide);
            if (hint && !bleed.isConnected) hint.after(bleed);
            bleed.hidden = mode !== "Multiple Characters" && !(mode === "Advanced Mix" && panel.querySelector("#" + prefix + "separate input:checked"));
            guide.hidden = !["Character + Style", "Advanced Mix"].includes(mode);
            const sliders = ["strength", "fidelity", "style-strength", "shared-strength"];
            const controls = sliders.map(id => panel.querySelector((restyle ? "#sri-" : "#sr-") + id));
            controls.push(panel.querySelector("#" + prefix + "scale"));
            controls.push(...panel.querySelectorAll(".sr-weight"));
            controls.forEach((control, index) => {
                const label = control?.querySelector(".head label");
                if (!label) return;
                let button = label.parentElement.querySelector(".sr-info");
                if (!button) {
                    button = document.createElement("button");
                    button.type = "button";
                    button.className = "sr-info";
                    button.textContent = "ⓘ";
                    button.onfocus = button.onmouseenter = button.onclick = () => show(button);
                    button.onblur = button.onmouseleave = close;
                    label.after(button);
                }
                button.dataset.help = index === 4 ? "Multiplies every active role after picture weighting. Start at 1. Zero bypasses SnapRef. This setting carries across modes." : index > 4 ? weightHelp : help[mode][index] || "";
                if (fast && index === 1) button.dataset.help = "Ref Fast v2 uses two settings. At 1 only the positive prompt reads the portrait. Any lower value also guides the negative branch with the same strength.";
                button.setAttribute("aria-label", "About " + label.textContent.trim());
            });
        }
        panel.addEventListener("change", e => {
            if (e.target.closest("#sr-mode, #sr-separate, #sri-mode, #sri-separate")) { close(); refresh(); }
        });
        document.addEventListener("keydown", e => { if (active && e.key === "Escape") close(); });
        window.addEventListener("scroll", () => {
            if (!active) return;
            const rect = active.getBoundingClientRect();
            if (rect.x !== anchor.x || rect.y !== anchor.y) close();
        }, true);
        window.addEventListener("resize", close);
        new MutationObserver(refresh).observe(panel, {childList: true, characterData: true, subtree: true});
        refresh();
    }
    // Forge shares one set of script inputs across all six img2img tabs.
    // Change the actual Gradio checkbox so hidden settings cannot reach sampling.
    function bindRestyleTabs(panel) {
        const nav = document.querySelector("#mode_img2img > .tab-nav");
        const enabled = panel.querySelector("#sri-enable input[type=checkbox]");
        if (!nav || !enabled || panel.dataset.tabsReady) return;
        panel.dataset.tabsReady = "true";
        let resume = false;
        function sync() {
            const first = nav.querySelector("button");
            const supported = first?.classList.contains("selected");
            panel.classList.toggle("sr-inactive", !supported);
            if (!supported && enabled.checked) {
                resume = true;
                enabled.click();
            } else if (supported && resume) {
                resume = false;
                if (!enabled.checked) enabled.click();
            }
        }
        new MutationObserver(sync).observe(nav, {
            attributes: true, attributeFilter: ["class"], childList: true, subtree: true
        });
        enabled.addEventListener("change", sync);
        sync();
    }

    function init() {
        const txt = document.querySelector("#snapref-character");
        const img = document.querySelector("#snapref-restyle");
        if (txt) attach(txt, false);
        if (img) attach(img, true);
        if (img) bindRestyleTabs(img);
        if (txt && img?.dataset.tabsReady) observer.disconnect();
    }
    const observer = new MutationObserver(init);
    observer.observe(document.documentElement, {childList: true, subtree: true});
    init();
})();
