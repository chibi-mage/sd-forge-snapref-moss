// SPDX-License-Identifier: AGPL-3.0-only
"use strict";
(() => {
    const scope = "#snapref-character, #snapref-restyle";
    // A repeated upload can overwrite the same Gradio cache file while it is being served.
    document.addEventListener("change", event => {
        const input = event.target;
        if (!(input instanceof HTMLInputElement) || input.type !== "file" ||
            !input.closest(scope) || !input.files.length || !window.DataTransfer) return;
        const files = new DataTransfer();
        for (const file of input.files) {
            const suffix = file.name.match(/\.[a-z0-9]{1,8}$/i)?.[0] || "";
            const id = crypto.getRandomValues(new Uint32Array(3)).join("-");
            files.items.add(new File([file], "reference-" + id + suffix, {type: file.type}));
        }
        input.files = files.files;
    }, true);

    // Gradio can move uploads asynchronously. Retry the preview only, never the upload.
    document.addEventListener("error", event => {
        const img = event.target;
        if (!(img instanceof HTMLImageElement) || !img.closest(scope) || !img.src) return;
        const url = new URL(img.src);
        if (url.origin !== location.origin || !url.pathname.includes("/file=")) return;
        const attempt = Number(url.searchParams.get("sr_preview") || 0);
        if (attempt >= 3) {
            img.alt = "Preview unavailable. Clear the image and upload it again.";
            return;
        }
        const src = img.src;
        setTimeout(() => {
            if (!img.isConnected || img.src !== src || img.naturalWidth) return;
            url.searchParams.set("sr_preview", String(attempt + 1));
            img.src = url.href;
        }, [200, 600, 1400][attempt]);
    }, true);
})();
