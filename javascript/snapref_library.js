// SPDX-License-Identifier: AGPL-3.0-only
"use strict";
(() => {
    const root = () => gradioApp().querySelector("#sr-tools");
    const find = id => root().querySelector("#sr-" + id);
    const limit = 64 * 1024 * 1024;
    let db, pending, timer;
    function storage(method, ...args) {
        if (!db) db = new Promise((resolve, reject) => {
            const open = indexedDB.open("snapref-moss", 1);
            open.onupgradeneeded = () => open.result.createObjectStore("presets");
            open.onerror = () => reject(open.error);
            open.onsuccess = () => resolve(open.result);
        });
        return db.then(database => new Promise((resolve, reject) => {
            const tx = database.transaction("presets", ["put","delete"].includes(method) ? "readwrite" : "readonly");
            const request = tx.objectStore("presets")[method](...args);
            tx.oncomplete = () => resolve(request.result);
            tx.onabort = () => reject(tx.error);
        }));
    }
    function note(message) { find("message").textContent = message; }
    function error(e) { note(e.message || "Could not complete that action."); }
    let active = "", dirty = false, pngData = "", serial = 0;
    const modeSlots = () => {
        const mode = gradioApp().querySelector("#sr-mode input:checked")?.value;
        if (mode === "Character + Style") return ["image","style","char-extra","style-extra"];
        if (mode === "Multiple Characters") return ["image","person2","person3","person4","shared"];
        return ["image","view-2","view-3","view-4"];
    };
    function mark(name, changed) {
        active = name;
        dirty = changed;
        find("active").textContent = active || "New setup";
        find("dirty").hidden = !dirty;
    }
    const replaceOK = () => !dirty || confirm("Replace your unsaved reference changes?");
    function previewImage(src, label) {
        const img = new Image();
        img.src = src;
        img.alt = label;
        img.draggable = false;
        return img;
    }
    async function preview() {
        const request = ++serial;
        const key = find("list").value;
        const preset = key && await storage("get",key);
        if (request !== serial) return;
        const pane = find("preview");
        pane.replaceChildren();
        if (!preset) return;
        const text = document.createElement("span");
        text.textContent = preset.mode + " · " + preset.pictures.filter(Boolean).length + " saved";
        if (preset.link) text.textContent+=" · Shared "+(preset.link==="image"?"character":"style")+" image";
        if (preset.regional) {
            const r=preset.regional;
            const targets=Object.values(r.bindings).map((v,i)=>
                "P"+(i+1)+" → "+(Array.isArray(v.items)?v.items.map(i=>"#"+(i+1)).join(", "):v.items));
            text.textContent+=" · "+r.size.join(" × ")+" · "+targets.join(" · ");
            text.title="Influence "+r.influence+" · Outside "+r.outside+" · Feather "+r.feather+" px";
        }
        for (const [i,pic] of preset.pictures.entries()) {
            if (pic) pane.append(previewImage("data:image/png;base64," + pic,"Saved reference " + (i+1)));
        }
        pane.append(text);
    }
    function updateStrip() {
        const strip = find("strip");
        const sources = modeSlots().map(id => gradioApp().querySelector("#sr-"+id+" img")?.src || "");
        const shared = modeSlots()[1]==="style" && gradioApp().querySelector("#sr-link-source textarea")?.value;
        const key = JSON.stringify([shared,sources]);
        if (strip.dataset.images === key) return;
        strip.dataset.images = key;
        strip.replaceChildren();
        if (!sources.some(Boolean)) return;
        sources.forEach((src,i) => {
            if (shared && i===(shared==="image"?1:0)) return;
            const card = document.createElement("div");
            card.draggable = !!src;
            card.title = "Drag to swap with another slot";
            if (src) card.append(previewImage(src,"Slot "+(i+1)));
            card.append(String(i+1));
            card.ondragstart = e => {
                e.dataTransfer.setData("application/x-snapref-slot",String(i));
                e.dataTransfer.effectAllowed = "move";
                e.stopPropagation();
            };
            card.ondragover = e => {e.preventDefault();e.stopPropagation();card.classList.add("over");};
            card.ondragleave = () => card.classList.remove("over");
            card.ondrop = e => {
                e.preventDefault();e.stopPropagation();card.classList.remove("over");
                const source = e.dataTransfer.getData("application/x-snapref-slot");
                if (/^[0-4]$/.test(source) && +source !== i && sources[+source])
                    send({action:"swap",pair:[+source,i]});
            };
            strip.append(card);
        });
        const caption = document.createElement("span");
        caption.textContent = shared ? "Shared primary · Extras stay separate" : "Drag to swap";
        strip.append(caption);
    }
    function syncPNG() {
        const raw = gradioApp().querySelector("#sr-png-data textarea")?.value || "";
        if (pngData === raw) return;
        pngData = raw;
        const box = find("png");
        box.hidden = !raw;
        if (!raw) return;
        const recipe = JSON.parse(raw);
        find("restore").disabled = !!recipe.error;
        box.querySelector("span").textContent = recipe.error || "PNG Info · " + recipe.mode +
            " · " + recipe.hashes.filter(Boolean).length + (recipe.hashes.filter(Boolean).length === 1 ? " picture" : " pictures") +
            (recipe.link ? " · One image for both roles" : "") +
            (recipe.regional ? " · Regional · "+recipe.regional.size.join(" × ") : "");
    }
    async function restorePNG() {
        syncPNG();
        if (!pngData || !replaceOK()) return;
        const recipe = JSON.parse(pngData);
        const wanted = new Set(recipe.hashes.filter(Boolean));
        const matched = new Map();
        for (const name of await storage("getAllKeys")) {
            let p = await storage("get",name);
            if (!p.hashes) p = await validate(p);
            p.hashes.forEach((id,i) => {
                if (wanted.has(id)) matched.set(id,{image:p.pictures[i],mask:p.masks?.[i]});
            });
            if (matched.size === wanted.size) break;
        }
        if (matched.size !== wanted.size)
            throw Error("Missing from saved presets · " + [...wanted].filter(h=>!matched.has(h)).join(", ") + ". No changes made.");
        recipe.pictures = recipe.hashes.map(h=>matched.get(h)?.image||null);
        recipe.masks = recipe.hashes.map(h=>matched.get(h)?.mask||null);
        send({action:"load",png:true,preset:recipe});
    }
    async function writeBatch(entries, remove) {
        const database = await db;
        return new Promise((resolve,reject)=>{
            const tx = database.transaction("presets","readwrite");
            const store = tx.objectStore("presets");
            for (const {name,preset} of entries) store.put(preset,name);
            if (remove) store.delete(remove);
            tx.oncomplete = resolve;
            tx.onabort = () => reject(tx.error);
        });
    }
    function download(blob,name) {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = name;
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),3000);
        note("Export includes the reference pictures.");
    }
    async function backup() {
        const keys = await storage("getAllKeys");
        if (!keys.length) throw Error("Save a preset first.");
        const parts = ['{"format":"snapref-library/1","entries":['];
        for (const name of keys) {
            if (parts.length>1) parts.push(",");
            parts.push(JSON.stringify({name,preset:await storage("get",name)}));
        }
        parts.push("]}");
        const blob = new Blob(parts,{type:"application/json"});
        if (blob.size > limit*4) throw Error("Library exceeds 256 MiB. Export presets individually.");
        download(blob,"SnapRef-library.json");
    }
    async function merge([file]) {
        if (!file || file.size > limit*4) throw Error("Choose a library under 256 MiB.");
        const {format,entries} = JSON.parse(await file.text());
        if (format !== "snapref-library/1" || !Array.isArray(entries) || !entries.length)
            throw Error("Choose a SnapRef library export.");
        const keys = await storage("getAllKeys"), seen = new Set();
        for (const entry of entries) {
            if (typeof entry.name !== "string" || !entry.name.trim() || entry.name.length>64 || seen.has(entry.name))
                throw Error("Invalid or duplicate preset name.");
            seen.add(entry.name);
        }
        const overlap = keys.filter(k=>seen.has(k));
        if (overlap.length && !confirm("Replace these saved presets? "+overlap.join(", "))) return;
        for (const [i,entry] of entries.entries()) {
            note("Checking preset "+(i+1)+" of "+entries.length+"…");
            entry.preset = await validate(entry.preset);
        }
        await writeBatch(entries);
        if (overlap.includes(active)) mark(active,true);
        await refresh(entries[0].name);
        note("Imported "+entries.length+" presets. Current pictures unchanged.");
    }
    function validate(preset) {
        return new Promise((resolve,reject)=>send({action:"validate",preset},{resolve,reject}));
    }
    async function refresh(name) {
        const keys = await storage("getAllKeys");
        const select = find("list");
        select.replaceChildren(...(keys.length ? keys.map(k => new Option(k,k)) : [new Option("No presets yet","")]));
        if (keys.includes(name)) select.value = name;
        await preview();
        for (const id of ["load","delete","export","duplicate","rename","backup"]) find(id).disabled = !keys.length;
    }
    function send(data, deferred) {
        if (pending) throw Error("A library action is in progress.");
        if (data.action==="save") data.regional=window.snaprefLocalRegions?.read();
        const raw = JSON.stringify(data);
        if (raw.length > limit + 1024) throw Error("Choose smaller pictures. Maximum preset size is 64 MiB.");
        pending = {...data,deferred};
        note("Working…");
        timer = setTimeout(() => {pending = null; deferred?.reject(Error("Request timed out.")); note("Request timed out. Check Forge before retrying.");}, 90000);
        const field = gradioApp().querySelector("#sr-request textarea");
        field.value = raw;
        updateInput(field);
        setTimeout(() => gradioApp().querySelector("#sr-execute").click(), 75);
    }

    window.snaprefResult = async raw => {
        clearTimeout(timer);
        const job = pending;
        pending = null;
        if (!job) return;
        try {
            const result = JSON.parse(raw);
            if (result.error) throw Error(result.error);
            if (job.action==="load" || job.action==="clear")
                window.snaprefLocalRegions?.restore(result.regional,job.png?"PNG Info":"Preset");
            if (job.deferred) {job.deferred.resolve(result.preset);return;}
            if (job.action === "save" || job.importing) {
                await storage("put",result.preset || job.preset,job.name);
                await refresh(job.name);
                find("name").value = job.name;
                mark(job.name,false);
                note(job.importing ? "Imported and loaded." : "Saved on this browser.");
            } else {
                if (job.action === "load") {
                    mark(job.png ? "PNG Info" : job.name,!!job.png);
                    if (job.png) find("name").value = "";
                }
                else if (job.action === "clear") mark("",false);
                else mark(active,true);
                note(job.png ? "Restored active PNG references. Enable stays unchanged." : result.message);
            }
        } catch(e) { job.deferred?.reject(e); error(e); }
    };
    function readImage(file) {
        if (file.size > 24*1024*1024) throw Error("Use images smaller than 24 MiB each.");
        return new Promise((resolve,reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result.split(",")[1]);
            reader.onerror = () => reject(reader.error);
            reader.readAsDataURL(file);
        });
    }
    async function add(files) {
        if (files.length > 5 || files.reduce((s,f) => s + f.size,0) > 48*1024*1024)
            throw Error("Choose fewer or smaller pictures.");
        send({action:"add", pictures:await Promise.all(files.map(readImage))});
    }
    function choose(accept, multiple, handler) {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = accept;
        input.multiple = multiple;
        input.onchange = () => handler([...input.files]).catch(error);
        input.click();
    }
    async function storeName(value) {
        if (typeof value !== "string" || !value.trim() || value.length > 64)
            throw Error("Enter a preset name of 1–64 characters.");
        const name = value.trim();
        if (await storage("count",name) && !confirm("Replace preset “" + name + "”?")) return;
        return name;
    }
    async function importFile([file]) {
        if (!file || file.size > limit + 1024) throw Error("Choose a SnapRef preset under 64 MiB.");
        const data = JSON.parse(await file.text());
        if (data.preset?.format !== "snapref-moss/1") throw Error("Choose a SnapRef preset.");
        const name = await storeName(data.name);
        if (name && replaceOK()) send({action:"load", importing:true, name, preset:await validate(data.preset)});
    }
    async function act(id) {
        const key = find("list").value;
        if (pending) return;
        switch(id) {
        case "save": {
            const name = await storeName(find("name").value);
            if (name) send({action:id,name});
            break;
        }
        case "restore": return restorePNG();
        case "backup": return backup();
        case "merge": choose(".json",false,merge); break;
        case "rename":
        case "duplicate": {
            const value = prompt(id === "rename" ? "New name" : "Name for the copy", id === "rename" ? key : key+" copy");
            if (value == null || value.trim() === key) break;
            const name = await storeName(value);
            if (!name) break;
            await writeBatch([{name,preset:await storage("get",key)}], id === "rename" ? key : undefined);
            if (id === "rename" && active === key) {mark(name,dirty);find("name").value=name;}
            else if (active === name) mark(active,true);
            await refresh(name);
            note(id==="rename"?"Preset renamed.":"Preset duplicated.");
            break;
        }
        case "load":
            if (!replaceOK()) return;
            send({action:id,name:key,preset:await storage("get",key)});
            find("name").value = key;
            break;
        case "delete":
            if (confirm("Delete preset “" + key + "” from this browser?")) {
                await storage("delete",key);
                if (active === key) mark("",true);
                await refresh();
                note("Preset deleted.");
            }
            break;
        case "export": {
            const blob = new Blob([JSON.stringify({name:key,preset:await storage("get",key)})],{type:"application/json"});
            download(blob,key.replace(/[^a-z0-9 _-]/gi,"_")+".snapref.json");
            break;
        }
        case "import": choose(".json",false,importFile); break;
        case "swap": send({action:id,pair:[+find("from").value,+find("to").value]}); break;
        case "clear": if (confirm("Clear pictures and reset weights in every txt2img mode? Saved presets stay available.")) send({action:id}); break;
        }
    }
    function attach() {
        const ui = root()?.querySelector(".sr-library");
        if (!ui) return;
        const mode = gradioApp().querySelector("#sr-mode input:checked")?.value || "";
        if (ui.dataset.mode !== mode) {
            ui.dataset.mode = mode;
            const slots = mode === "Character + Style" ? ["Character","Style","Extra character","Extra style"] :
                mode === "Multiple Characters" ? ["Person 1","Person 2","Person 3","Person 4","Shared style"] :
                ["Reference 1","Reference 2","Reference 3","Reference 4"];
            for (const id of ["from","to"]) find(id).replaceChildren(...slots.map((s,i)=>new Option(s,i)));
            find("to").selectedIndex = 1;
        }
        if (ui.dataset.ready) return;
        ui.dataset.ready = "1";
        refresh().catch(error);
        find("list").onchange = () => preview().catch(error);
        const panel = gradioApp().querySelector("#snapref-character");
        function changed(event) {
            if (pending || event.target.closest("#sr-library,#sr-enable,#sr-regional-config,#sr-regional-query")) return;
            if (event.type === "click" && !event.target.closest("button:not(.label-wrap)")) return;
            if (event.target.closest(".sr-info,.label-wrap,.sr-balance,button[aria-label='Upload file']")) return;
            mark(active,true);
        }
        for (const event of ["input","change","click","drop"]) panel.addEventListener(event,changed,true);
        const watcher = setInterval(() => {
            if (!ui.isConnected) return clearInterval(watcher);
            syncPNG();
            if (ui.offsetWidth) updateStrip();
        },400);
        ui.onclick = e => {
            const button = e.target.closest("button");
            if (button) { e.preventDefault(); act(button.id.slice(3)).catch(error); }
        };
        const zone = ui.querySelector(".sr-drop");
        zone.onclick = () => choose("image/png,image/jpeg,image/webp",true,add);
        zone.onkeydown = e => {if (["Enter"," "].includes(e.key)) {e.preventDefault();zone.click();}};
        for (const type of ["dragenter","dragover","dragleave","drop"]) zone.addEventListener(type,e=>{
            e.preventDefault();e.stopPropagation();
            zone.classList.toggle("over",type==="dragenter" || type==="dragover");
            if (type==="drop") add([...e.dataTransfer.files]).catch(error);
        });
    }
    onUiUpdate(attach);
})();
