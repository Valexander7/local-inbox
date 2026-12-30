// Build a portable offline edition. All inputs are reviewed project files.
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {marked} = require("marked");
const dir=path.join(__dirname,"../docs");
const read=file=>fs.readFileSync(path.join(dir,file),"utf8");
const pages=[
 ["research","Decision and research"],["networks","Network feasibility"],
 ["architecture","System design"],["results","Measured results"],["budget","Cost comparison"],
 ["api","JohnOS and agents"],["operations","Setup and recovery"],["dependencies","License inventory"],
 ["roadmap","Maintenance roadmap"]
];
const esc=s=>s.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll('"',"&quot;");
const embedded="data:image/svg+xml;base64,"+Buffer.from(read("architecture.svg")).toString("base64");
const inlineHash=body=>createHash("sha256").update(body).digest("base64");
const budget=JSON.parse(read("evidence/estimates.json"));
const calculator='<section class="calculator" aria-labelledby="estimate"><h2 id="estimate">Estimate your engineering cost</h2>'+
  '<p>Set the value of an hour and the number of months to maintain the first release. These figures cover labor only.</p>'+
  '<div class="inputs"><label>Pesos per hour <input id="hourly" type="number" min="0" max="100000" step="50" value="1500"></label>'+
  '<label>Months of upkeep <input id="months" type="number" min="0" max="60" step="1" value="12"></label></div>'+
  '<div id="out" aria-live="polite"></div></section>';
const sections=pages.map(([id,name],index)=>{
 let body=marked.parse(read(id+".md"),{gfm:true,async:false});
 if(/<script\b|javascript:/i.test(body)) throw new Error("Untrusted document content");
 body=body.replaceAll('src="architecture.svg"','src="'+embedded+'"')
  .replace(/href="([\w-]+)\.md"/g,(_,page)=>'href="#'+page+'"')
  .replaceAll('href="report.html"','href="#budget"')
  .replace(/<a href="(https:[^"]+)"/g,'<a href="$1" target="_blank" rel="noopener noreferrer"')
  .replaceAll("<table>",'<div class="scroll" role="region" tabindex="0" aria-label="Scrollable comparison"><table>')
  .replaceAll("</table>","</table></div>");
 if(id==="budget")body=body.replace("<h2>Comparable estimates</h2>",calculator+"<h2>Comparable estimates</h2>");
 if(id==="architecture")body=body.replace(/<p><img ([^>]+)><\/p>/,'<p><a class="diagram" href="architecture.svg"><img $1></a></p>');
 const next=pages[index+1]||pages[0];
 return '<article id="'+id+'" aria-label="'+esc(name)+'">'+body+
  '<footer><a href="#'+next[0]+'">Continue to '+next[1].toLowerCase()+'</a><a href="try.html">Open demo</a></footer></article>';
}).join("\n");
const nav=pages.map(([id,name])=>'<a href="#'+id+'">'+name+'</a>').join("\n");
const menu=pages.map(([id,name])=>'<option value="'+id+'">'+name+'</option>').join("");
const css=read("../desktop/report.css");
const js=read("../desktop/report.js").replace("@@INPUTS@@",JSON.stringify(budget));
const html='<!doctype html><html lang="en"><head><meta charset="utf-8">'+
 '<meta name="viewport" content="width=device-width,initial-scale=1">'+
 '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'sha256-'+inlineHash(css)+'\'; script-src \'sha256-'+inlineHash(js)+'\'; base-uri \'none\'; form-action \'none\'; connect-src \'none\'">'+
 '<title>Local Inbox • Research and build notes</title><style>'+css+'</style></head><body>'+
 '<aside><header><svg width="28" height="28" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 3h16v14H9l-5 4zm4 5h8m-8 4h5" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg><strong>Local Inbox</strong></header>'+
 '<p>Research and build notes<br>29 December 2026</p><nav aria-label="Chapters">'+nav+'</nav>'+
 '<select id="menu" aria-label="Chapter">'+menu+'</select><a class="demo" href="try.html">Open sample inbox</a></aside>'+
 '<main><div class="edition"><span>Local Inbox prototype</span><span>Version 0.1.0</span></div>'+sections+
 '</main><script>'+js+'</script></body></html>\n';
const dest=path.join(dir,"report.html");
if(process.argv.includes("--check")){
 if(fs.readFileSync(dest,"utf8")!==html)throw new Error("Rebuild with npm run report");
} else fs.writeFileSync(dest,html);
