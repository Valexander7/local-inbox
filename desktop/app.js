"use strict";
// Only this generated, fixed synthetic snapshot can be loaded without the Mac host.
const seed = @@SNAPSHOT@@;
const bridge = window.webkit?.messageHandlers?.localInbox;
const $ = (id) => document.getElementById(id);
const narrow = matchMedia("(max-width:700px)");
const profile = {
  "business-sms": ["Business SMS", "Test number ending 0100", "The test reader checks a date window on a business number. Delivery status and older history are unverified."],
  phone: ["Android SMS","Test SIM 1", "Incoming previews only. Text can be cut short. Outgoing messages and full history are unavailable."],
  rooms: ["Matrix","Studio account","Only selected rooms and a recent window are included. Encrypted messages and media files are unavailable."],
  orders: ["WhatsApp Business","Shop account","One signed sample notification. This view cannot confirm earlier messages or personal chats."],
  workshop: ["Messenger Page","Workshop page","One signed sample notification for a Page. Personal Messenger chats are outside this source."]
};
const aliases = { "bsuid:ZZ.100010001":"Rae Molina","200020002":"Robin Tan",
  "+12025550111":"East desk", "+12025550112":"Sign-in codes" };
const names = {"@min:fixture.invalid":"Min Park","@noa:fixture.invalid":"Noa Cruz",
  "@avery:fixture.invalid":"Avery Lim","@sol:fixture.invalid":"Sol Yu","@mika:fixture.invalid":"Mika Flores"};
const labels = {withheld:"Sensitive message hidden",encrypted:"Encrypted message unavailable",
  unsupported:"Message type unavailable",media:"File details only",preview:"Partial preview", deleted:"Message removed"};
const byId = new Map(), pending = new Map(), persisted = new Map();
let current = null, draftsOnly = false, saving = false;
const fmt = new Intl.DateTimeFormat("en-US",{hour:"numeric",minute:"2-digit",timeZone:"Asia/Manila"});
const day = new Intl.DateTimeFormat("en-US",{weekday:"long",month:"short",day:"numeric",year:"numeric",timeZone:"Asia/Manila"});
function make(tag,cls,txt) {
  const node=document.createElement(tag);
  if (cls) node.className=cls;
  if (txt!==undefined) node.textContent=txt;
  return node;
}
function initials(name) {
  const words=name.split(/\s+/).slice(0,2).map(w=>w[0]).join("");
  const color=Array.from(name).reduce((n,x)=>n+x.codePointAt(0),0)%5;
  const el=make("span","initial tone"+color,words.toUpperCase());
  el.setAttribute("aria-hidden","true");
  return el;
}
const title = c=>aliases[c.title] || c.title;
const timeEl = date=>{const el=make("time","",fmt.format(new Date(date)));el.dateTime=new Date(date).toISOString();return el;};
function summary(m) {return m.body || labels[m.form] || "No text";}
function renderList() {
  const q=$("search").value.trim().toLocaleLowerCase();
  const list=$("list");
  list.replaceChildren();
  $("total").textContent=byId.size;
  $("count").textContent=persisted.size;
  $("all").setAttribute("aria-pressed",String(!draftsOnly));
  $("saved").setAttribute("aria-pressed",String(draftsOnly));
  for (const c of byId.values()) {
    const draft=persisted.get(c.chat);
    if (draftsOnly && !draft) continue;
    const match=c.rows.find(m=>summary(m).toLocaleLowerCase().includes(q));
    const desc=[title(c),profile[c.source][0],draft?.body||""].join(" ").toLocaleLowerCase();
    if(q && !match && !desc.includes(q)) continue;
    const el=make("button","chat");
    el.dataset.id=c.chat;
    el.setAttribute("aria-current",String(c.chat===current));
    const text=make("span","summary"),top=make("span","top");
    top.append(make("strong","",title(c)),timeEl(c.latest));
    const preview=draft && (!q || draft.body.toLocaleLowerCase().includes(q)) ?
      "Draft · "+draft.body:summary(match||c.rows[0]);
    text.append(top,make("span","source",profile[c.source][0]),make("span","excerpt",preview));
    el.append(initials(title(c)),text);
    el.addEventListener("click",()=>select(c.chat,true));
    list.append(el);
  }
  if (!list.children.length) list.append(make("p","empty",q?"No matches. Try a shorter phrase.":"Saved drafts will appear here."));
}
function state() {
  const c=byId.get(current);
  const previous=persisted.get(current);
  const latest=c.rows[0];
  const blocked=latest.form!=="text";
  $("body").disabled=blocked;
  $("body").placeholder=blocked?"Full text is needed to draft a reply.":"Write a local draft…";
  $("save").disabled=saving||blocked||!$("body").value.trim()||previous?.body===$("body").value;
  $("mode").textContent=bridge?"On this Mac. Sending is off.":"In this tab only. Sending is off.";
  $("savedNote").hidden=!previous;
  $("savedNote").textContent=previous ?
    (previous.body===$("body").value ? "Draft saved" : "Editing a saved draft"):"";
}
function select(id,move) {
  current=id;
  const c=byId.get(id);
  if(move) $("app").classList.add("inside");
  const [network,account]=profile[c.source];
  $("title").textContent=title(c);
  $("route").textContent=network+" / "+account;
  $("notice").textContent="";
  const thread=$("thread");
  thread.replaceChildren();
  let last="";
  for(const m of [...c.rows].reverse()){
    const d=day.format(new Date(m.timestamp));
    if(last!==d){thread.append(make("p","day",d));last=d;}
    const outgoing=m.direction==="out";
    const sender=outgoing?"You":(names[m.sender]||title(c));
    const article=make("article",outgoing?"out":"in");
    if(!outgoing) article.append(initials(sender));
    const msg=make("div","msg"),by=make("div","by");
    by.append(make("strong","",sender),timeEl(m.timestamp));
    msg.append(by,make("p","",summary(m)));
    if (m.form!=="text" && m.body) msg.append(make("div","marker",labels[m.form]));
    article.append(msg);
    thread.append(article);
  }
  $("body").value=pending.get(id)??persisted.get(id)?.body??"";
  state();
  renderList();
  if(move) $("title").focus({preventScroll:true});
  thread.scrollTop=thread.scrollHeight;
}
function detail(all) {
  const c=byId.get(current);
  $("panelTitle").textContent=all?"What’s included":title(c);
  const more=$("more");
  more.replaceChildren(make("p","explain","These are synthetic examples. No real accounts are linked."));
  if(!all) more.append(make("p","identity","Conversation ID\n"+c.room));
  const relevant=all?Object.keys(profile):[c.source];
  for(const id of relevant){
    const [network,account,note]=profile[id];
    more.append(make("h3","",network+" / "+account),make("p","explain",note));
  }
  $("panel").showModal();
  more.scrollTop=0;
}
async function call(obj) {
  const response=await bridge.postMessage({v:1,...obj});
  if(!response.ok || !response.synthetic) throw new Error(response.error||"no_demo");
  return response.result;
}
async function save() {
  if(saving||$("save").disabled) return;
  const id=current,c=byId.get(id),body=$("body").value;
  saving=true;
  state();
  try {
    if(/[\x00-\x08\x0b-\x1f\u202a-\u202e\u2066-\u2069]/.test(body)) throw new Error("unsafe_draft_text");
    const draft=bridge?await call({op:"draft",chat:id,revision:c.revision,body,request:Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,"0")).join("")}):{chat:id,body};
    persisted.set(id,draft);
    if(current===id) $("notice").textContent=bridge?"Saved locally. Nothing was sent.":"Saved until you close or reload this tab.";
    renderList();
  } catch(e) {
    if(current===id) $("notice").textContent=({
      stale_context:"The chat changed. Reopen the demo to review it.",
      refresh_required:"Reopen the demo to refresh the sample messages.",
      sensitive_draft:"The sample agent withholds sensitive text. Use fictional, non-sensitive wording.",
      duplicate_draft:"This wording is already saved for this conversation.",
      unsafe_draft_text:"Remove hidden control characters before saving."
    })[e.message]||"The draft could not be saved. Your text is still here.";
  } finally { saving=false;state(); }
}
function back() {
  $("app").classList.remove("inside");
  ($("list").querySelector('[aria-current="true"]')||$("search")).focus();
}
async function init() {
  const chats=bridge?(await call({op:"chats"})).items:seed;
  for(const chat of chats){
    if(bridge) chat.rows=(await call({op:"read",chat:chat.chat})).items;
    byId.set(chat.chat,chat);
  }
  if(bridge) for(const draft of (await call({op:"drafts"})).items) {
    if(!persisted.has(draft.chat)&&draft.body) persisted.set(draft.chat,draft);
  }
  $("coverageText").textContent="Coverage limits for 5 sources";
  select(chats[0].chat,false);
  $("search").addEventListener("input",renderList);
  $("body").addEventListener("input",()=>{pending.set(current,$("body").value);$("notice").textContent="";state();});
  $("save").addEventListener("click",save);
  $("all").addEventListener("click",()=>{draftsOnly=false;renderList();});
  $("saved").addEventListener("click",()=>{draftsOnly=true;renderList();});
  $("return").addEventListener("click",back);
  $("details").addEventListener("click",()=>detail(false));
  $("coverage").addEventListener("click",()=>detail(true));
  $("dismiss").addEventListener("click",()=>$("panel").close());
  document.addEventListener("keydown",e=>{
    if($("panel").open) return;
    if((e.metaKey||e.ctrlKey)&&e.key==="k"){
      e.preventDefault(); if(narrow.matches) back(); $("search").focus();
    }
    if(e.key==="Escape"&&narrow.matches&&$("app").classList.contains("inside")) back();
  });
  document.documentElement.dataset.ready="yes";
}
init().catch(()=>{$("title").textContent="Sample inbox unavailable";$("notice").textContent="Close the preview and reopen it to reconnect.";});
