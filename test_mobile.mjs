// Offline regression acceptance. No private catalog, Chrome.app, or network required.
import {mkdtemp,mkdir,writeFile,realpath} from 'node:fs/promises';
import {rmSync,existsSync} from 'node:fs';
import {homedir,tmpdir} from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {pathToFileURL,fileURLToPath} from 'node:url';

if(!process.env.PLAYWRIGHT_MODULE)throw Error('Set PLAYWRIGHT_MODULE');
const {chromium,webkit}=await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE));
const executablePath=process.env.CHROMIUM_EXECUTABLE||process.env.CHROME_HEADLESS_SHELL||path.join(homedir(),'.local/bin/chrome-headless-shell');
const chromiumOptions={executablePath};
let webkitPath='';try{webkitPath=webkit.executablePath()}catch{}
const webkitInstalled=Boolean(webkitPath)&&existsSync(webkitPath);
if(!webkitInstalled&&process.env.REQUIRE_WEBKIT==='1')throw Error(`WEBKIT NOT INSTALLED - NOT RUN (REQUIRE_WEBKIT=1): ${webkitPath||'no executable path'}`);

const project=path.dirname(fileURLToPath(import.meta.url));
const fixtureBase=await realpath(tmpdir());
const dir=await realpath(await mkdtemp(path.join(fixtureBase,'html-lib-mobile-')));
let cleaned=false;process.on('exit',()=>{if(!cleaned)rmSync(dir,{recursive:true,force:true})});
const source=path.join(dir,'source');await mkdir(source);
await writeFile(path.join(source,'one.html'),'<title>ＦＴＳ 手机资料</title><p>正文独有词 __FALLBACK__ __SNAPSHOT__ &lt;/script&gt;</p>');
await writeFile(path.join(source,'two.html'),'<title>普通资料</title>');
const output=path.join(dir,'catalog.html');
const child=spawn('python3',['-B','manager.py','export','--root',source,'--state-dir',path.join(dir,'state'),'--out',output],{cwd:project,stdio:'ignore'});
await new Promise((resolve,reject)=>{child.once('error',reject);child.once('exit',c=>c===0?resolve():reject(Error('Export failed '+c)))});

const results=[];
for(const type of [chromium,webkit]){
  if(type===webkit&&!webkitInstalled){console.log(`!!! WEBKIT NOT INSTALLED - NOT RUN: ${webkitPath||'no executable path'} (npx playwright install webkit, then rerun; REQUIRE_WEBKIT=1 makes this a failure)`);results.push('webkit NOT RUN (unverified)');continue}
  const b=await type.launch(type===chromium?chromiumOptions:{});
  try{
    const p=await b.newPage({viewport:{width:390,height:844},userAgent:'iPhone'});
    const pageErrors=[];p.on('pageerror',e=>pageErrors.push(e.message));
    const consoleErrors=[];p.on('console',m=>{if(m.type()==='error')consoleErrors.push(m.text())});
    await p.goto(pathToFileURL(output).href);
    await p.waitForFunction(()=>document.querySelector('#count').textContent==='2');
    for(const width of [320,390,768,1440]){
      await p.setViewportSize({width,height:844});
      await p.waitForTimeout(60);
      assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,`Mobile overflow at ${width}`);
    }
    await p.setViewportSize({width:390,height:844});
    await p.locator('#query').fill('fts');await p.waitForFunction(()=>current.total===1);
    await p.locator('#query').fill('正文独有词');await p.waitForFunction(()=>current.total===1);
    await p.locator('#searchMode').selectOption('meta');await p.waitForFunction(()=>current.total===0);
    await p.locator('#searchMode').selectOption('full');await p.waitForFunction(()=>current.total===1);
    await p.locator('#query').fill('__FALLBACK__');await p.waitForFunction(()=>current.total===1);
    await p.locator('#resetQuery').click();await p.waitForFunction(()=>current.total===2);
    await p.locator('#query').dispatchEvent('compositionstart');
    await p.locator('#query').fill('fts');
    await p.waitForTimeout(150);
    assert.equal(await p.evaluate(()=>current.total),2);
    await p.locator('#query').dispatchEvent('compositionend');
    await p.waitForFunction(()=>current.total===1);
    assert.deepEqual(pageErrors,[],pageErrors.join('\n'));
    assert.deepEqual(consoleErrors,[],consoleErrors.join('\n'));

    const blocked=await b.newPage({viewport:{width:320,height:844},userAgent:'iPhone'});
    await blocked.addInitScript(()=>{const W=Worker;window.Worker=class extends W{postMessage(m){if(!m.init){this.dispatchEvent(new MessageEvent('message',{data:{id:m.id,error:'fixture failure'}}));return}super.postMessage(m)}};Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})});
    await blocked.goto(pathToFileURL(output).href);
    await blocked.waitForFunction(()=>document.querySelector('#count').textContent==='2');
    assert.match(await blocked.evaluate(()=>engineBackend),/分片/);
    await blocked.locator('.favorite').first().click();
    await blocked.waitForFunction(()=>document.querySelector('#favCount').textContent==='1');
    assert.match(await blocked.locator('#notice').innerText(),/仅本次有效/);
    await blocked.locator('.open').first().click();
    assert.equal(await blocked.locator('.mobile-help').isVisible(),true);
    assert.equal(await blocked.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'Blocked mobile overflow at 320');

    const nojs=await b.newContext({javaScriptEnabled:false});
    const q=await nojs.newPage();
    await q.goto(pathToFileURL(output).href);
    assert.equal(await q.locator('#fallback').isVisible(),true);
    assert.match(await q.locator('.fallback-text').innerText(),/one.html[\s\S]*two.html|two.html[\s\S]*one.html/);
    await nojs.close();

    console.log(`PASS ${type.name()}: 320/390/768/1440 zero overflow, portable markers, fullwidth/meta/body search, IME, worker fault fallback, blocked storage, visible open hint, no-JS catalog, 0 console/page errors`);
    results.push(`${type.name()} PASS`);
  }finally{await b.close()}
}

const trashSwift='import Foundation; try FileManager.default.trashItem(at:URL(fileURLWithPath:CommandLine.arguments[1]),resultingItemURL:nil)';
const trashCall={command:'/usr/bin/swift',args:['-e',trashSwift,dir]};
assert.equal(path.dirname(trashCall.args[2]),fixtureBase);assert.match(path.basename(trashCall.args[2]),/^html-lib-mobile-/);assert.equal(trashCall.args[2],dir);assert.match(trashCall.args[1],/trashItem\(at:URL\(fileURLWithPath:CommandLine\.arguments\[1\]\)/);
if(process.env.TEST_MOBILE_REAL_TRASH==='1'){
  const trash=spawn(trashCall.command,trashCall.args,{stdio:'inherit'});await new Promise((resolve,reject)=>{trash.once('error',reject);trash.once('exit',c=>c===0?resolve():reject(Error('Fixture cleanup failed '+c)))});cleaned=true;console.log('Fixture moved to Trash');
}else console.log('Fixture trash call stubbed (arguments verified); fixture removed locally, real Trash untouched');
console.log(`SUMMARY: ${results.join('; ')}${webkitInstalled?'':' -- WEBKIT UNVERIFIED'}`);
