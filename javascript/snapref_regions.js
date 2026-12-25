// SPDX-License-Identifier: AGPL-3.0-only
"use strict";
(() => {
    const palette = ["#469cfc", "#fc9164", "#52bc9a", "#bd91fb", "#df82b5"];
    const $ = id => document.getElementById(id);
    const esc = value => String(value).replace(/[&<>"']/g, c =>
        ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);
    const slots = ["image","view-2","view-3","view-4","style","char-extra","style-extra","person2","person3","person4","shared"];
    const names = ["Primary","View 2","View 3","View 4","Style","Extra view","Extra style","Person 2","Person 3","Person 4","Shared"];
    const pending = JSON.stringify({version:1,enabled:true,pending:true});
    window.snaprefRegions = window.snaprefRegions || {};

    function install(tab, prefix) {
        const node = key => $(prefix + key);
        const ui = node("regions")?.querySelector(".sr-region");
        if (!ui || ui.dataset.ready || !node("regional-config")?.querySelector("textarea")) return;
        ui.dataset.ready = "1";
        const field = key => $(tab + "_" + key)?.querySelector(key==="prompt"?"textarea":"input");
        const readSize = () => ["width","height"].map(k=>Number(field(k)?.value));
        const mode = () => node("mode")?.querySelector("input:checked")?.value;
        const image = key => node(key)?.querySelector("img")?.getAttribute("src") || "";
        const set = (name, text) => {
            const area = node("regional-"+name)?.querySelector("textarea");
            if (area && area.value !== text) { area.value = text; updateInput(area); }
        };
        ui.innerHTML = `
          <div class="rg-head"><label><input type="checkbox" data-toggle> Regional references</label>
            <span class="rg-tag">${tab}</span><small data-summary></small></div>
          <div data-body hidden>
            <div class="rg-line"><span data-source></span><button type="button" data-refresh>Refresh from prompt</button></div>
            <div data-notice role="status"></div>
            <button type="button" data-discard hidden>Discard saved assignments and remap</button>
            <div data-content></div>
            <details class="rg-settings"><summary>Influence &amp; edges</summary>
              <p>These boxes control the output. Portrait masks still filter the input. Style stays global.</p>
              <label><input type="checkbox" data-strict checked> Strict isolation</label>
              ${[["influence","Regional influence",1,.05,1],["outside","Outside influence",1,.05,0],["feather","Edge feather · px",192,4,32]].map(([id,label,max,step,value])=>
                '<label class="rg-control">'+label+'<input type="range" data-setting="'+id+'" min="0" max="'+max+'" step="'+step+'" value="'+value+'"><output>'+value+'</output></label>').join("")}
              <p data-rule></p>
            </details>
          </div>`;
        const find = s => ui.querySelector(s);
        const toggle = find("[data-toggle]"), body = find("[data-body]"), content = find("[data-content]");
        const notice = find("[data-notice]"), summary = find("[data-summary]");
        let serial=0, signature="", timer, timeout, builder=null, confirmed="", current=null;
        let previous=null, assignments={}, active="", stale=false, source="", lastPrompt="";
        let saved=null, origin="";
        const settings = {influence:1, outside:0, feather:32};
        const valid = c => Array.isArray(assignments[c.slot]) ? assignments[c.slot].length>0 :
            ["global","off"].includes(assignments[c.slot]);
        function status(message, warn=true) {
            notice.textContent=message;
            notice.classList.toggle("rg-warn",warn);
            notice.hidden=!message;
        }
        function publish() {
            if (!toggle.checked) { set("config",""); return; }
            if (!current) { set("config", pending); return; }
            const {cards, size, layout_sha256} = current;
            const missing = cards.filter(c=>!valid(c)).length;
            const issue = current.error || (!current.trusted && confirmed!==source ? "Confirm the source canvas before using these boxes." :
                missing ? (stale ? "Mapping changed. Reassign the highlighted portraits." : "Choose a box, Global or Off for each portrait.") :
                settings.influence<1 && cards.some(c=>assignments[c.slot]==="off") ? "Off requires regional influence 1." : "");
            summary.textContent=issue ? "Needs review" : "Ready · "+cards.length+" mapped";
            status(issue);
            const bindings = Object.fromEntries(cards.map(c=>[c.slot,{id:c.id,items:assignments[c.slot]}]));
            set("config",issue ? pending : JSON.stringify({version:1, enabled:true,size,layout_sha256,bindings,space:"abs_centralized/yxyx",strict:find("[data-strict]").checked,...settings}));
        }
        function controls() {
            const strict=find("[data-strict]").checked;
            if (strict) {settings.influence=1;settings.outside=0;}
            for (const el of ui.querySelectorAll("[data-setting]")) {
                const id=el.dataset.setting;
                el.disabled=strict && id!=="feather";
                if (id==="feather") el.max=Math.max(192,settings[id]);
                const step=id==="feather"?4:.05;
                const ticks=settings[id]/step;
                el.step=Math.abs(ticks-Math.round(ticks))>1e-7?"any":step;
                el.value=settings[id];el.nextElementSibling.textContent=el.value;
            }
            find("[data-rule]").textContent="Overlaps share strength. Edges taper inside each box. " +
                (settings.influence===1 && !settings.outside ? "Uncovered areas receive only Global portraits." :
                "Uncovered areas can receive character guidance.");
            publish();
        }
        function paint() {
            if (!current) return;
            const {cards,items,size:[w,h]}=current;
            const available = items.map((it,i)=>({...it,i})).filter(it=>it.label!=="text");
            const overlaps = available.some(({box:a},i)=>available.slice(i+1).some(({box:b})=>
                a[0]<b[2] && a[2]>b[0] && a[1]<b[3] && a[3]>b[1]));
            const confirm = !current.trusted && confirmed!==source ?
                '<button type="button" data-confirm>Use '+w+' × '+h+' as source</button>' : "";
            const title = item => item.caption.replace(/\s+/g," ").trim();
            const label = it => '#'+(it.i+1)+' · '+(it.label==="object"?"Object · ":"")+title(it);
            const rects=available.map(it=>{
                const {box:[x,y,r,b],i}=it;
                const ids=cards.flatMap((c,n)=>Array.isArray(assignments[c.slot]) && assignments[c.slot].includes(i)?[n+1]:[]);
                const chosen=Array.isArray(assignments[active]) && assignments[active].includes(i);
                return `<button type="button" data-box="${i}" title="${esc(label(it))}" aria-pressed="${chosen}"
                    style="--ink:${palette[i%palette.length]};left:${100*x/w}%;top:${100*y/h}%;width:${100*(r-x)/w}%;height:${100*(b-y)/h}%">
                    <b>${i+1}</b>${ids.length?'<span>P'+ids.join(" + P")+'</span>':""}</button>`;
            }).join("");
            const list=cards.map(({slot},n)=>{
                const choice=assignments[slot], selected=Array.isArray(choice)?choice:[];
                const linked=mode()==="Character + Style" && slot===node("link-source")?.querySelector("textarea")?.value;
                const name=linked?"Shared portrait":mode()==="Multiple Characters" && slot==="image"?"Person 1":names[slots.indexOf(slot)];
                const options=[["","Choose a region"],["global","Global"],["off","Off"],...available.map(it=>[it.i,label(it)])];
                const thumb=image(slot);
                return `<div class="rg-person ${slot===active?"rg-active":""} ${!valid({slot})?"rg-missing":""}">
                 <button type="button" data-person="${slot}" aria-pressed="${slot===active}" title="Select portrait ${n+1}">${thumb?'<img alt="" src="'+esc(thumb)+'">':""}<b>P${n+1}</b></button>
                 <div><strong>${name}</strong><select aria-label="Assignment for ${name}" data-map="${slot}">
                  ${options.map(([id,t])=>'<option value="'+id+'" '+(id===(selected[0]??choice)?"selected":"")+'>'+esc(t.slice(0,65))+'</option>').join("")}</select>
                  ${selected.map(i=>'<button type="button" class="rg-chip" data-remove="'+i+'" data-slot="'+slot+'" style="--ink:'+palette[i%palette.length]+'">#'+(i+1)+' ×</button>').join("")}
                 </div></div>`;
            }).join("");
            content.innerHTML=`<div class="rg-line"><b>${w} × ${h} · ${available.length} boxes${overlaps?" · overlap":""}</b>${confirm}
              <button type="button" data-order ${!cards.length?"disabled":""}>Assign in character order</button></div>
              <div class="rg-grid"><div><div class="rg-canvas" style="aspect-ratio:${w}/${h};max-width:${Math.round(310*w/h)}px">${rects}</div>
               ${available.map(it=>'<button type="button" class="rg-caption" data-box="'+it.i+'" title="'+esc(title(it))+'" style="--ink:'+palette[it.i%palette.length]+'">'+esc(label(it))+'</button>').join("")}</div>
               <div>${list}</div></div>
               <p>Choose a portrait, then click boxes to add or remove them. Order follows the prompt. Only characters are assigned automatically.</p>`;
            publish();
        }
        function receive(raw) {
            const data=JSON.parse(raw);
            if (data.serial!==serial || !toggle.checked) return;
            clearTimeout(timeout);
            content.inert=false;
            const {items=[],cards=[]}=data;
            if (saved) {
                const matches = saved.layout_sha256===data.layout_sha256 && String(saved.size)===String(readSize());
                const compatible = !data.error && cards.length===Object.keys(saved.bindings).length &&
                    cards.every(c=>{
                        const entry=saved.bindings[c.slot];
                        return entry?.id===c.id && (!Array.isArray(entry.items) ||
                            entry.items.every(i=>["object","character"].includes(items[i]?.label)));
                    });
                find("[data-source]").textContent=origin+" · "+saved.size.join(" × ");
                if (!matches || !compatible) {
                    content.replaceChildren();
                    summary.textContent="Waiting for match";
                    status(!matches ? "Saved assignments need the original layout and canvas. Send the matching prompt or remap below." :
                        "Check the saved portraits and box numbers before restoring.");
                    find("[data-discard]").hidden=false;
                    return;
                }
            }
            if (!data.items) {
                previous=null; assignments={};
                status(data.error); summary.textContent="Needs layout";content.replaceChildren();return;
            }
            const next={};
            stale=false;
            const identity = it=>[it.label,it.caption];
            const same = previous && JSON.stringify(previous.items.map(identity))===JSON.stringify(items.map(identity));
            const duplicate = new Set(items.map(it=>JSON.stringify(identity(it)))).size!==items.length;
            const safe = previous?.mode===mode() && same && (previous.layout_sha256===data.layout_sha256 ||
                (!duplicate && previous.context===data.context && String(previous.size)===String(readSize())));
            if (previous) {
                for (const c of cards) {
                    const old=previous.cards.filter(v=>v.id===c.id);
                    if (safe && old.length===1 && cards.filter(v=>v.id===c.id).length===1) {
                        next[c.slot]=assignments[old[0].slot];
                    } else stale=true;
                }
            }
            const size=readSize();
            const known=builder?.prompt===field("prompt").value;
            source=JSON.stringify([size,data.layout_sha256]);
            if (known && String(builder.size)!==String(size)) {
                status("Canvas size changed. Restore "+builder.size.join(" × ")+" or resend the layout.");
                summary.textContent="Size mismatch";content.replaceChildren();return;
            }
            current={...data,items,cards,size,trusted:known,mode:mode()};
            if (saved) {
                confirmed=source;
                stale=false;
                for (const c of cards) next[c.slot]=saved.bindings[c.slot].items;
                saved=null;
                find("[data-discard]").hidden=true;
            }
            if (cards.length) {assignments=next;previous=current;}
            active=cards.some(c=>c.slot===active)?active:cards[0]?.slot;
            find("[data-source]").textContent=known?"JSON Builder · "+tab:"Prompt · "+tab;
            paint();
        }
        window.snaprefRegions[prefix]=receive;

        const stamp = () => JSON.stringify([field("prompt")?.value,readSize(),mode(),node("link-source")?.querySelector("textarea")?.value,
            ...slots.flatMap(s=>[image(s),image(s+"-mask"),node(s+"-weight")?.querySelector("input")?.value]),
            ...["strength","style-strength","shared-strength","scale","role-1","role-2","role-3","role-4","background"].map(s=>
                node(s)?.querySelector("input:checked, input[type=number]")?.value)]);
        function refresh() {
            clearTimeout(timer); clearTimeout(timeout);
            const token=++serial;
            current=null;
            const style=mode()==="Style";
            if (style) toggle.checked=false;
            toggle.disabled=style;
            body.hidden=!toggle.checked;
            if (!toggle.checked) {
                summary.textContent=style?"Style stays global":"Off";
                set("config","");return;
            }
            signature=stamp();
            set("config",pending);summary.textContent="Checking…";
            status("Checking the prompt and portraits…",false);
            content.inert=true;
            timer=setTimeout(()=>{
                const prompt=field("prompt").value;
                set("query",JSON.stringify({serial:token,prompt,size:readSize()}));
                timer=setTimeout(()=>node("regional-read").click(),85);
                timeout=setTimeout(()=>{status("No response. Refresh from prompt to retry.");summary.textContent="Retry";},12000);
            },230);
        }
        ui.addEventListener("change",e=>{
            const t=e.target;
            if (t===toggle) {refresh();return;}
            if(t.matches("[data-strict]")) controls();
            if(t.dataset.map) {
                active=t.dataset.map;
                assignments[active]=["global","off",""].includes(t.value)?t.value:[Number(t.value)];
                paint();
            }
        });
        ui.addEventListener("input",e=>{
            if(e.target.dataset.setting){settings[e.target.dataset.setting]=Number(e.target.value);controls();}
        });
        ui.addEventListener("click",e=>{
            const t=e.target.closest("button");
            if(t?.hasAttribute("data-discard")){
                saved=null; t.hidden=true; refresh(); return;
            }
            if (!t) return;
            if(t.hasAttribute("data-refresh")) {refresh();return;}
            if(!current)return;
            if(t.hasAttribute("data-confirm")) confirmed=source;
            else if(t.hasAttribute("data-order")){
                const chars=current.items.flatMap((it,i)=>it.label==="character"?[i]:[]);
                assignments={};stale=false;
                current.cards.forEach((c,n)=>{
                    const i=["Character","Character + Style"].includes(mode())?chars[0]:chars[n];
                    if(i!==undefined)assignments[c.slot]=[i];
                });
            }else if(t.dataset.person)active=t.dataset.person;
            else if(active && (t.dataset.box!==undefined || t.dataset.remove!==undefined)){
                active=t.dataset.slot||active;
                const i=Number(t.dataset.box??t.dataset.remove);
                const old=Array.isArray(assignments[active])?assignments[active]:[];
                assignments[active]=old.includes(i)?old.filter(x=>x!==i):[...old,i];
            }
            paint();
        });
        document.addEventListener("click",e=>{
            const root=e.target.closest?.(".jb-send-prompt")?.closest(".jb-root");
            if(!root)return;
            const size=["width","height"].map(k=>Number(root.querySelector(".jb-"+k).value));
            const sent=e=>{
                if(e.isTrusted)return;
                builder={size,prompt:field("prompt").value};
                if(toggle.checked)refresh();
            };
            const prompt=field("prompt");
            prompt.addEventListener("input",sent,{once:true});
            setTimeout(()=>prompt.removeEventListener("input",sent),2500);
        },true);
        if (prefix==="sr-") window.snaprefLocalRegions={
            read(){
                if(!toggle.checked)return null;
                const raw=node("regional-config").querySelector("textarea").value;
                if(!current || signature!==stamp() || !raw || JSON.parse(raw).pending)
                    throw Error("Finish regional assignments before saving.");
                return JSON.parse(raw);
            },
            restore(record,label){
                saved=record || null;
                origin=label;
                current=previous=null; assignments={}; confirmed=""; stale=false;
                find("[data-discard]").hidden=true;
                toggle.checked=!!saved;
                find("[data-strict]").checked=saved?.strict ?? true;
                Object.assign(settings,{influence:saved?.influence??1,outside:saved?.outside??0,feather:saved?.feather??32});
                controls();
                refresh();
            }
        };
        let lastMode=mode();
        field("prompt")?.addEventListener("input",()=>{ if(toggle.checked) refresh(); });
        const monitor=setInterval(()=>{
            if(!ui.isConnected){clearInterval(monitor);return;}
            const m=mode();
            if(m!==lastMode){lastMode=m;refresh();}
            else if(toggle.checked && signature!==stamp())refresh();
        },300);
        controls();refresh();
    }
    function init(){install("txt2img","sr-");install("img2img","sri-");}
    onUiLoaded(init);
    onUiUpdate(init);
})();
