// Check the offline report without opening any upstream link.
const assert=require("node:assert/strict");
const path=require("node:path");
const fs=require("node:fs");
const {pathToFileURL}=require("node:url");
const playwright=require("playwright-core");
const file=pathToFileURL(path.resolve(__dirname,"../docs/report.html")).href;
const diagram=pathToFileURL(path.resolve(__dirname,"../docs/architecture.svg")).href;
const out=process.env.INBOX_SCREENSHOTS;
async function test(type){
 const browser=await playwright[type].launch({headless:true});
 try{
  for(const width of [1280,960,801,800,768,375,320]){
   const page=await browser.newPage({viewport:{width,height:840},serviceWorkers:"block"});
   const alerts=[];
   page.on("console",msg=>{if(msg.type()==="error")alerts.push(msg.text());});
   page.on("pageerror",e=>alerts.push(e.message));
   page.setDefaultTimeout(5000);
   await page.route("**/*",route=>{
     if([file,diagram].includes(route.request().url()))return route.continue();
     alerts.push("External request");return route.abort();
   });
   await page.goto(file);
   const check=async part=>{
     assert.equal(await page.locator("article:visible").count(),1);
     assert.ok(await page.locator("#"+part).isVisible(),part);
     assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),"overflow "+part+" "+width);
     const bad=await page.evaluate(()=>[...document.querySelectorAll("article:not([hidden]) table")].filter(t=>t.clientWidth>t.parentNode.clientWidth+2).length);
     if(width<=800||width>=1280) assert.equal(bad,0,"table overflow "+part+" "+width);
     await page.locator("#"+part+" footer a").last().scrollIntoViewIfNeeded();
     await page.evaluate(()=>window.scrollTo(0,0));
   };
   const screenshot=async name=>{
     if(!out||type!=="chromium"||![375,1280].includes(width))return;
     fs.mkdirSync(out,{recursive:true});
     await page.screenshot({path:path.join(out,"report-"+name+"-"+width+".png")});
   };
   await check("research");
   await screenshot("opening");
   for(const id of ["networks","architecture","results","budget","api","operations","dependencies","roadmap"]){
     if(width>800) await page.locator('nav [href="#'+id+'"]').click();
     else await page.locator("#menu").selectOption(id);
     await page.locator("#"+id).waitFor();
     await check(id);
     if(id==="architecture"){
      await page.locator("#architecture img").evaluate(image=>image.decode());
      await screenshot("architecture");
     }
     if(id==="budget"){
      assert.equal(await page.locator("#out div").count(),3);
      assert.match(await page.locator("#out").textContent(),/294,000.+618,000/);
      await screenshot("budget");
      await page.fill("#months","0");
      await page.fill("#hourly","1000");
      assert.match(await page.locator("#out").textContent(),/160,000.+316,000/);
      await page.fill("#months","61");
      assert.match(await page.locator("#out").textContent(),/Enter an hourly/);
     }
   }
   const anchors=await page.evaluate(()=>[...document.querySelectorAll('a[href^="#"]')].filter(el=>!document.getElementById(el.hash.slice(1))).length);
   assert.equal(anchors,0);
   assert.deepEqual(alerts,[]);
   if(width===1280&&out&&type==="chromium"){
      await page.goto(diagram);
      await page.screenshot({path:path.join(out,"architecture.png")});
   }
   await page.close();
   console.log(type,width,"report ok");
  }
 } finally {await browser.close();}
}
(async()=>{for(const type of process.env.INBOX_BROWSER?[process.env.INBOX_BROWSER]:["chromium","webkit"]) await test(type);})().catch(e=>{console.error(e);process.exitCode=1;});
