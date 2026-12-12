'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createServer } = require('./preview');
const { packageH5 } = require('./package-h5');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const OUT = path.resolve(process.env.LINEAGE_QA_OUTPUT || 'output/character-lineages-2026-11-02/qa');

async function main() {
  fs.mkdirSync(OUT,{recursive:true});
  const release=packageH5();
  const server=createServer(); await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser; const results=[]; let reference; let lastPage; let lastLabel;
  try {
    browser=await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE});
    for(const [label,prefix] of [['source','/'],['package','/dist/h5/xiuxian-idle-h5/']]) {
      const context=await browser.newContext({viewport:{width:1440,height:1100},deviceScaleFactor:1});
      await context.addInitScript(()=>{
        const nativeNow=Date.now.bind(Date);
        window.__qaTimeOffset=Number(sessionStorage.getItem('__qaTimeOffset')||0);
        Date.now=()=>nativeNow()+window.__qaTimeOffset;
      });
      const page=await context.newPage();const errors=[],missing=[];
      lastPage=page;lastLabel=label;
      page.on('pageerror',e=>{errors.push(e.message);console.error(label+' browser error: '+e.message);});
      page.on('console',message=>{if(message.type()==='error'&&!errors.includes(message.text()))errors.push(message.text());});
      page.on('response',r=>{if(r.status()>=400)missing.push(r.url());});
      await page.goto('http://127.0.0.1:'+server.address().port+prefix);
      await page.waitForFunction(()=>window.GameAPI&&!GameAPI.queries.persistence().locked);
      await page.evaluate(()=>{
        const grid=document.createElement('div');grid.id='lineage-qa';
        grid.style.cssText='position:absolute;inset:0 auto auto 0;z-index:99999;display:grid;grid-template-columns:repeat(5,200px);gap:8px;padding:12px;background:#eee8f5;';
        window.__lineageQa=[];
        for(const gender of ['g','b'])for(const demonic of [false,true])for(const species of GameAPI.queries.lineages().species){
          const catalog=NIE_MANIFEST[gender];
          const style=catalog.hairSets.find(x=>x.id===(gender==='g'?'girl-qingyin-02':'boy-qingyin-02'));
          const appearance={gender,speciesId:species.id,demonic,parts:{hair_hou:style.hou,hair_qian:style.qian,
            cloth:style.cloth,body:0,mouth:0,nose:0,eyes:0,deco:gender==='g'?2:0}};
          const card=document.createElement('div');card.style.cssText='padding:8px;background:white;border-radius:10px;text-align:center;color:#4a4063;font:14px sans-serif';
          const canvas=document.createElement('canvas');canvas.style.cssText='width:180px;height:180px';card.appendChild(canvas);
          const text=document.createElement('div');text.textContent=species.name+' · '+(gender==='g'?'女':'男')+(demonic?' · 入魔':'');card.appendChild(text);grid.appendChild(card);
          __lineageQa.push({id:species.id+'-'+gender+'-'+demonic,canvas,appearance});
        }
        document.body.appendChild(grid);
      });
      await page.waitForFunction(()=>__lineageQa.map(x=>GameAPI.render.drawCharacterAppearance(x.canvas,x.appearance,{cssWidth:180,cssHeight:180})).every(x=>x===true));
      await page.locator('#lineage-qa').screenshot({path:path.join(OUT,label+'-all-species-states.png')});
      const renders=await page.evaluate(()=>__lineageQa.map(x=>({id:x.id,png:x.canvas.toDataURL()})));
      const hashes=renders.map(x=>({id:x.id,sha256:crypto.createHash('sha256').update(Buffer.from(x.png.split(',')[1],'base64')).digest('hex')}));
      if(reference)assert.deepStrictEqual(hashes,reference);else reference=hashes;
      await page.evaluate(()=>{document.getElementById('lineage-qa').remove();delete window.__lineageQa;});
      await page.getByRole('button',{name:'确认创建 · 开始修行'}).click();
      await page.waitForFunction(()=>GameAPI.queries.app().phase==='game'&&XiuxianUi.__pagesReady);
      await page.locator('.nav-item').getByText('关系',{exact:true}).click();
      const visitors=[];
      for(const choice of ['寻访人族','寻访狐族','寻访鲛人','寻访龙族','寻访草木精','追查魔气']) {
        await page.getByRole('button',{name:'寻访同道',exact:true}).click();
        const before=await page.evaluate(()=>GameAPI.queries.relationships().people.map(x=>x.npcId));
        await page.getByRole('button',{name:choice+' · 10灵石',exact:true}).click();
        await page.locator('.person-species-pill').waitFor();
        const after=await page.evaluate(()=>GameAPI.queries.relationships().people.map(x=>x.npcId));
        const npcId=after.find(x=>!before.includes(x));assert(npcId);
        visitors.push(npcId);
        if(choice==='追查魔气') {
          await page.getByRole('button',{name:/清心化魔/}).waitFor();
          await page.waitForTimeout(150);
          await page.waitForFunction(()=>!document.querySelector('.toast.show'));
          await page.screenshot({path:path.join(OUT,label+'-demonic-detail.png')});
          const initial=await page.evaluate(id=>GameAPI.queries.relationship({npcId:id}),npcId);
          assert(initial.lineage.demonic);
          const beforePortrait=await page.locator('.person-modal-canvas').evaluate(c=>c.toDataURL());
          await page.getByRole('button',{name:/清心化魔/}).click();
          await page.locator('.social-detail-modal').getByRole('button',{name:'开始',exact:true}).click();
          await page.evaluate(()=>{window.__qaTimeOffset+=125000;sessionStorage.setItem('__qaTimeOffset',String(window.__qaTimeOffset));});
          await page.waitForFunction(id=>!GameAPI.queries.persistence().locked&&
            !GameAPI.queries.relationship({npcId:id}).lineage.demonic,npcId,{timeout:30000});
          await page.waitForTimeout(250);
          await page.locator('.person-card[data-npc-id="'+npcId+'"]').click();
          await page.locator('.person-modal-canvas').waitFor();
          await page.waitForTimeout(150);
          const healed=await page.evaluate(id=>GameAPI.queries.relationship({npcId:id}),npcId);
          assert.deepStrictEqual(healed.appearance,initial.appearance);
          assert.strictEqual(healed.lineage.speciesId,initial.lineage.speciesId);
          assert.notStrictEqual(await page.locator('.person-modal-canvas').evaluate(c=>c.toDataURL()),beforePortrait,
            'portrait cache refreshes after purification');
          await page.waitForFunction(()=>!document.querySelector('.toast.show'));
          await page.screenshot({path:path.join(OUT,label+'-purified-detail.png')});
        }
        await page.locator('.modal-close:visible').last().click();
      }
      await page.reload();
      await page.waitForFunction(()=>window.GameAPI&&GameAPI.queries.app().phase==='game'&&!GameAPI.queries.persistence().locked);
      const saved=await page.evaluate(ids=>ids.map(npcId=>GameAPI.queries.relationship({npcId}).lineage),visitors);
      assert(saved.every(x=>!x.demonic));assert.strictEqual(new Set(saved.slice(0,5).map(x=>x.speciesId)).size,5);
      await page.waitForFunction(()=>XiuxianUi.__pagesReady);
      await page.locator('.nav-item').getByText('关系',{exact:true}).click();
      await page.setViewportSize({width:390,height:844});
      await page.locator('.relationship-search').fill('狐族');
      await page.waitForFunction(()=>Array.from(document.querySelectorAll('.person-card-meta')).every(x=>x.textContent.includes('狐族')));
      await page.screenshot({path:path.join(OUT,label+'-species-search-mobile.png')});
      await page.locator('.nav-item').getByText('设置',{exact:true}).click();
      for(const [width,height] of [[390,844],[320,568]]) {
        await page.setViewportSize({width,height});
        await page.getByRole('button',{name:'男性预览',exact:true}).click();
        await page.getByRole('combobox',{name:'种族预览'}).selectOption('dragon');
        if(await page.getByRole('button',{name:'入魔预览'}).getAttribute('aria-pressed')!=='true')await page.getByRole('button',{name:'入魔预览'}).click();
        await page.waitForTimeout(150);
        assert(await page.locator('.creator-card').evaluate(c=>c.scrollWidth<=c.clientWidth));
        assert.deepStrictEqual(await page.locator('.preview-wrap').evaluate(c=>[c.clientWidth,c.clientHeight]),[178,178]);
        await page.screenshot({path:path.join(OUT,label+'-editor-'+width+'.png')});
      }
      assert.deepStrictEqual(errors,[]);assert.deepStrictEqual(missing,[]);
      results.push({label,portraits:hashes,visitors:6,purification:true,reload:true,mobile:true,errors,missing});
      await context.close();
    }
    fs.writeFileSync(path.join(OUT,'browser-verification.json'),JSON.stringify({results,zip:release.zipFile},null,2));
    console.log('Lineage browser QA passed: source/package20 portraits, all five real encounters, purification/reload and mobile editor.');
  }catch(error){
    if(lastPage&&!lastPage.isClosed()){
      await lastPage.screenshot({path:path.join(OUT,lastLabel+'-failure.png')});
      console.error(await lastPage.evaluate(()=>({phase:GameAPI.queries.app().phase,body:document.body.innerText.slice(0,1400)})));
    }
    throw error;
  }finally{if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
