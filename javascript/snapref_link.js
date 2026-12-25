// SPDX-License-Identifier: AGPL-3.0-only
"use strict";
(() => {
    function install(prefix) {
        const node = id => document.getElementById(prefix + id);
        const container = node("link"), bar = container?.querySelector(".sr-link-bar");
        const input = node("link-source")?.querySelector("textarea");
        if (!bar || !input || bar.dataset.ready) return;
        bar.dataset.ready = "1";
        const panel = container.closest("#snapref-character,#snapref-restyle");
        bar.innerHTML = `
          <label title="Use one picture to guide identity and rendering. Character alone can also carry some style.">
            <input type="checkbox"> Use one image for both roles
          </label>
          <span class="sr-link-note" role="status"></span>
          <button type="button" data-pick="image">Use character image</button>
          <button type="button" data-pick="style">Use style image</button>
          <button type="button" data-pick="">Cancel</button>`;
        const toggle = bar.querySelector("input"), note = bar.querySelector("span");
        const loaded = id => !!node(id)?.querySelector("img[src]");
        let choosing = false, stamp = "";
        function write(value) {
            choosing = false;
            input.value = value;
            updateInput(input);
            render(true);
        }
        function render(force=false) {
            if (!bar.isConnected) {clearInterval(watch);return;}
            const mix = node("mode")?.querySelector("input:checked")?.value === "Character + Style";
            const a=loaded("image"), b=loaded("style"), source=mix ? input.value : "";
            if (!mix || !a || !b || source) choosing=false;
            const key = [mix,a,b,source,choosing].join("/");
            if (!force && key===stamp) return;
            stamp=key;
            container.hidden=!mix;
            panel.dataset.link=source;
            toggle.checked=!!source;
            toggle.indeterminate=choosing;
            const label = source==="image" ? "Character" : "Style";
            note.textContent = choosing ? "Which picture should guide both roles?" :
                source ? label+" image · Two independent strengths" : "";
            note.hidden=!note.textContent;
            for (const button of bar.querySelectorAll("button")) {
                const id=button.dataset.pick;
                button.hidden=!choosing && (!!source || !id || (id==="image" ? !a || b : !b || a));
            }
        }
        toggle.onchange=()=>{
            if (choosing) {write("");return;}
            if (toggle.checked && loaded("image") && loaded("style")) {
                choosing=true;
                render(true);
                bar.querySelector("button").focus();
            } else write(toggle.checked ? (loaded("style") ? "style" : "image") : "");
        };
        bar.onclick=e=>{
            const button=e.target.closest("button[data-pick]");
            if (button) write(button.dataset.pick);
        };
        const watch=setInterval(render,220);
        render(true);
    }
    const init=()=>{install("sr-");install("sri-");};
    onUiLoaded(init);
    onUiUpdate(init);
})();
