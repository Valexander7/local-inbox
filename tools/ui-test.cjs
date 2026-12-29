// Only the local sample is loaded. No logged-in browser profile or network access.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const playwright = require("playwright-core");
const file = pathToFileURL(path.resolve(__dirname,"../docs/try.html")).href;
const output = process.env.INBOX_SCREENSHOTS;
const sizes=[[1280,830],[768,1024],[375,812],[700,720],[701,720],[320,600],[640,390],[1024,540]];
async function run(type) {
 const browser = await playwright[type].launch({headless:true});
 try {
  for (const [width,height] of sizes) {
   const issues=[];
   const page=await browser.newPage({viewport:{width,height}, colorScheme:width===1024?"dark":"light",
                                     serviceWorkers:"block",timezoneId:"Asia/Manila"});
   page.on("console",msg=>{if(msg.type()==="error") issues.push(msg.text());});
   page.on("pageerror",e=>issues.push(e.message));
   await page.route("**/*",route=>{
      if(route.request().url()===file) return route.continue();
      issues.push("External request blocked");
      return route.abort();
   });
   page.setDefaultTimeout(4000);
   await page.goto(file);
   assert.deepEqual(issues,[],"page load");

   await page.locator("html[data-ready=yes]").waitFor();
   await page.evaluate(()=>{window.shifts=0;if(globalThis.PerformanceObserver?.supportedEntryTypes?.includes("layout-shift")){
     new PerformanceObserver(ls=>ls.getEntries().forEach(e=>{if(!e.hadRecentInput)window.shifts+=e.value;})).observe({type:"layout-shift",buffered:true});
   }});
   const get=selector=>page.locator(selector);
   const check=async()=>{
     const bad=await page.evaluate(()=>[document.documentElement,...document.querySelectorAll("aside,main,#context,#thread,#composer,#list,footer,dialog")].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.tagName));
     assert.deepEqual(bad,[],type+" overflow at "+width);
   };
   const capture=async(label)=>{
     if(output && type==="chromium" && [375,768,1280,1024].includes(width)) await page.screenshot({caret:"initial",path:path.join(output,type+"-"+width+"-"+label+".png")});
   };
   await check();
   assert.equal(await get(".chat").count(),9);
   await capture("opening");
   assert.deepEqual(issues,[],"screenshot");
   await page.keyboard.press("Tab");
   assert.ok(await page.evaluate(()=>document.activeElement.id==="search" && getComputedStyle(document.querySelector(".find")).boxShadow!=="none"),"keyboard focus");
   await get("#search").fill("blue notebooks");
   assert.equal(await get(".chat").count(),1);
   await get("#search").fill("No such result");
   assert.equal(await get(".chat").count(),0);
   await get("#search").fill("");
   assert.deepEqual(issues,[],"search");
   await get("#coverage").click();
   await check();
   await get("#more").evaluate(el=>{el.scrollTop=el.scrollHeight;});
   await page.keyboard.press("Escape");
   assert.deepEqual(issues,[],"dialog");
   assert.equal(await get("#panel").isVisible(),false);
   await get(".chat").first().click();
   await check();
   if(width<=700) await capture("thread");
   await get("#details").click();
   assert.ok((await get(".identity").textContent()).includes("!room0:fixture.invalid"));
   await get("#dismiss").click();
   const body='Demo message <b>text only</b>';
   await get("#body").fill(body);
   await page.keyboard.press("Tab");
   assert.equal(await page.evaluate(()=>document.activeElement.id),"save");
   const box=await get("#save").boundingBox();
   assert.ok(box.y+box.height<=height+1,"save button visible");
   await page.keyboard.press("Enter");
   assert.equal(await get("#count").textContent(),"1");
   await check();
   if(width<=700) await get("#return").click();
   await get(".chat").nth(1).click();
   assert.equal(await get("#body").inputValue(),"");
   if(width<=700) await get("#return").click();
   await get("#saved").click();
   assert.equal(await get(".chat").count(),1);
   await get(".chat").first().click();
   assert.equal(await get("#body").inputValue(),body);
   assert.equal(await get("b").count(),0);
   if(width<=700) await get("#return").click();
   await get("#all").click();
   await get("#list").evaluate(el=>{el.scrollTop=el.scrollHeight;});
   await get(".chat").last().click();
   await check();
   if(width<=700) await get("#return").click();
   await get("#search").fill("sign-in codes");
   await get(".chat").first().click();
   assert.equal(await get("#body").isDisabled(),true);
   assert.ok(!(await page.locator("body").textContent()).includes("123456"));
   assert.equal(await get('button:text-is("Send")').count(),0);
   assert.deepEqual(issues,[]);
   const shifts=await page.evaluate(()=>window.shifts);
   assert.ok(shifts<=0.1,"layout shifts "+shifts);
   await page.close();
   console.log(type,width,height,"ok",shifts);
  }
 } finally {await browser.close();}
}
(async()=>{if(output)fs.mkdirSync(output,{recursive:true}); for(const type of process.env.INBOX_BROWSER?[process.env.INBOX_BROWSER]:["chromium","webkit"])await run(type);})()
 .catch(e=>{console.error(e);process.exitCode=1;});
