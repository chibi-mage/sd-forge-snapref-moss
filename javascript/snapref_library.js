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
    async function refresh(name) {
        const keys = await storage("getAllKeys");
        const select = find("list");
        select.replaceChildren(...(keys.length ? keys.map(k => new Option(k,k)) : [new Option("No presets yet","")]));
        if (keys.includes(name)) select.value = name;
        for (const id of ["load","delete","export"]) find(id).disabled = !keys.length;
    }
    function send(data) {
        if (pending) return;
        const raw = JSON.stringify(data);
        if (raw.length > limit + 1024) throw Error("Choose smaller pictures. Maximum preset size is 64 MiB.");
        pending = data;
        note("Working…");
        timer = setTimeout(() => {pending = null; note("Request timed out. Check Forge before retrying.");}, 90000);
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
            if (job.action === "save" || job.importing) {
                await storage("put",result.preset || job.preset,job.name);
                await refresh(job.name);
                find("name").value = job.name;
                note(job.importing ? "Imported and loaded." : "Saved on this browser.");
            } else note(result.message);
        } catch(e) { error(e); }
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
        if (name) send({action:"load", importing:true, name, preset:data.preset});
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
        case "load":
            send({action:id,preset:await storage("get",key)});
            find("name").value = key;
            break;
        case "delete":
            if (confirm("Delete preset “" + key + "” from this browser?")) {
                await storage("delete",key);
                await refresh();
                note("Preset deleted.");
            }
            break;
        case "export": {
            const blob = new Blob([JSON.stringify({name:key,preset:await storage("get",key)})],{type:"application/json"});
            const link = document.createElement("a");
            link.href = URL.createObjectURL(blob);
            link.download = key.replace(/[^a-z0-9 _-]/gi,"_")+".snapref.json";
            link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),3000);
            note("Export includes the reference pictures.");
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
