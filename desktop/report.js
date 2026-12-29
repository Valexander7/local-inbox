"use strict";
const model=@@INPUTS@@;
const pick=id=>document.getElementById(id);
const money=n=>"₱"+n.toLocaleString("en-PH",{maximumFractionDigits:0});
function calc(){
 const rate=pick("hourly").valueAsNumber,months=pick("months").valueAsNumber;
 const target=pick("out");
 target.replaceChildren();
 if(!Number.isFinite(rate)||!Number.isInteger(months)||rate<0||rate>100000||months<0||months>60){
   target.textContent="Enter an hourly rate from 0 to 100,000 and 0 to 60 whole months.";
   return;
 }
 for (const option of model.options) {
   const values=[0,1].map(i=>option.build.reduce((n,row)=>n+row[i],0)+months*option.monthly[i]);
   const row=document.createElement("div"),label=document.createElement("strong"),sum=document.createElement("span");
   label.textContent=option.name;
   sum.textContent=money(values[0]*rate)+" to "+money(values[1]*rate);
   row.append(label,sum);
   target.append(row);
 }
}
function chapter(move) {
 const pages=[...document.querySelectorAll("article")];
 const current=pages.find(el=>el.id===location.hash.slice(1))||pages[0];
 for(const el of pages) el.hidden=el!==current;
 for(const link of document.querySelectorAll("nav a")) link.setAttribute("aria-current",link.hash==="#"+current.id?"page":"false");
 pick("menu").value=current.id;
 const h=current.querySelector("h1");
 document.title=h.textContent+" • Local Inbox";
 if(move){
   h.tabIndex=-1;
   h.focus({preventScroll:true});
   window.scrollTo(0,0);
 }
}
for (const table of document.querySelectorAll("table")) {
 const headings=Array.from(table.querySelectorAll("thead th"),el=>el.textContent);
 for (const row of table.querySelectorAll("tbody tr")) Array.from(row.cells).forEach((cell,i)=>cell.dataset.label=headings[i]);
}
pick("menu").addEventListener("change",e=>{location.hash=e.target.value;});
for(const id of ["hourly","months"])pick(id).addEventListener("input",calc);
window.addEventListener("hashchange",()=>chapter(true));
calc();
chapter(false);
