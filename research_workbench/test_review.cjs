const fs = require("node:fs");
const assert = require("node:assert/strict");
const path = require("node:path");
const {JSDOM,VirtualConsole} = require("jsdom");
const errors=[];
const v=new VirtualConsole();v.on("jsdomError",e=>errors.push(e.message));
const dom=new JSDOM(fs.readFileSync(path.join(__dirname,"review.html"),"utf8"),{runScripts:"dangerously",virtualConsole:v,url:"https://example.org/"});
const w=dom.window,$=id=>w.document.getElementById(id),count=()=>w.document.querySelectorAll("#list .item").length;
const trigger=(id,type)=>$(id).dispatchEvent(new w.Event(type,{bubbles:true}));
const delay=()=>new Promise(r=>setTimeout(r,40));
async function upload(name,content){
  Object.defineProperty($("import"),"files",{configurable:true,value:[{name,size:Buffer.byteLength(content),text:async()=>content}]});
  trigger("import","change"); await delay();
}
const report={source:"https://example.org/filing.xml",sha256:"a".repeat(64),status:"provisional",filer_ein:"123456789",filer_name:"Fixture",tax_period_end:"2024-12-31",omitted_rows:0,rows:[{recipient_ein:"987654321",recipient_name:"<img src=x onerror=alert(1)>",locator:"Schedule I / 1",cash_usd:100,noncash_usd:null}]};
(async()=>{
 $("demo").click(); assert.equal(count(),3);assert.equal($("cash").textContent,"$170,000");
 $("query").value="literacy";trigger("query","input");assert.equal(count(),1);
 $("query").value="";trigger("query","input");$("kind").value="unknown";trigger("kind","change");assert.equal(count(),1);
 $("kind").value="all";trigger("kind","change");
 $("clear").click();assert($("filing").classList.contains("hidden"));
 await upload("fixture.json",JSON.stringify(report));assert.equal(count(),1);assert.equal($("cash").textContent,"$100");assert.equal($("noncash").textContent,"Unknown");assert.equal($("list").querySelectorAll("img").length,0);
 await upload("duplicate.json",JSON.stringify(report));assert.equal($("selected").options.length,1);
 await upload("invalid.json",'{"rows":[]}');assert($("status").textContent.includes("Invalid"));assert.equal(count(),1);
 await upload("invalid-url.json",JSON.stringify({...report,source:"javascript:alert(1)"}));assert($("status").textContent.includes("HTTPS"));
 $("demo").click();assert.equal(count(),3);assert.equal($("selected").options.length,2);
 assert.equal(errors.length,0);console.log("Review DOM checks passed");
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>dom.window.close());
