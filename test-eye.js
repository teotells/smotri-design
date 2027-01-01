const {chromium}=require('playwright'),assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const capture=require('./skills/smotri-design/scripts/capture.js')
const root=path.join(__dirname,'skills/smotri-design')
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'smotri7-'))
const errors=[]
async function check(){
 const browser=await chromium.launch({executablePath:process.env.SMOTRI_CHROMIUM||chromium.executablePath()})
 try{
  const page=await browser.newPage()
  page.on('pageerror',e=>errors.push(e.message))
  await page.setContent(fs.readFileSync(path.join(root,'references/practice7.html'),'utf8'))
  for(const width of [320,390,768,1440]){
   await page.setViewportSize({width,height:844})
   const stats=await page.evaluate(()=>{
    const same=deck.filter(r=>r.same),rev=deck.filter(r=>r.repeated)
    const failed=[]
    for(pos=0;pos<deck.length;pos++){
      show()
      if(document.documentElement.scrollWidth>innerWidth)failed.push('width '+pos)
      const o=deck[pos],nodes=document.querySelectorAll('.card')
      if(o.same&&nodes[0].innerHTML!==nodes[1].innerHTML)failed.push('different')
      if(o.open||o.same)continue
      const bad=document.querySelector('.bad'),good=document.querySelector('.card:not(.bad)')
      const target=rules[o.f][2]
      const fault=card=>{
        const el=card.querySelector(target)
        const s=getComputedStyle(el),r=el.getBoundingClientRect(),parent=card.getBoundingClientRect()
        switch(o.f){
        case 0:return s.display==='block'
        case 1:return s.color===getComputedStyle(card).backgroundColor
        case 2:return el.scrollHeight < 3*parseFloat(getComputedStyle(el.firstChild).fontSize)
        case 3:return r.right>parent.right+1
        case 4:return r.width<.7*card.querySelector('.tile').getBoundingClientRect().width
        case 5:case 6:return r.top>parent.bottom
        case 7:case 9:return s.visibility==='hidden'
        case 8:return r.right>el.parentElement.getBoundingClientRect().right+1
        }
      }
      if(!fault(bad)||fault(good))failed.push([o.i,fault(bad),fault(good)])
    }
    pos=0;show()
    return [base.length,base.filter(o=>o.open).length,same.length,rev.length,failed]
   })
   assert.deepEqual(stats,[120,60,12,12,[]])
  }
  await page.evaluate(()=>{for(let i=0;i<144;i++){document.querySelector('[data-choice=skip]').click();$('next').click();$('next').click()}})
  assert.equal(await page.evaluate(()=>summary().skipped),144)
  const test={settle:5,reset:p=>p.setContent('<style>body{color:#000;background:white}</style><button id="go">Показать</button><h1>Шрифт</h1><div style="height:1800px"></div>'),
       critical:{offer:'h1'},actions:{action:async p=>p.evaluate(()=>{document.querySelector('h1').style.color='#ddd'}),interrupt:async ()=>false,return:async p=>p.evaluate(()=>{document.querySelector('h1').style.color='#000'})}}
  const data=await capture(page,test);assert.equal(data.items.length,48)
  assert.equal(data.items.filter(r=>r.issues.some(i=>i.code==='contrast')).length,16)
  assert.equal(data.items.filter(r=>r.issues.some(i=>i.code==='path')).length,8)
  const file=path.join(tmp,'run.json')
  fs.writeFileSync(file,JSON.stringify(data))
  const report=JSON.parse(require('child_process').execFileSync('python3',['-B',path.join(root,'scripts/review.py'),file,'--before',file]))
  assert.equal(report.rollback,false);assert.equal(report.missing.length,0)
  assert.ok(report.critical.length>=24)
  assert.deepEqual(errors,[])
  console.log('120 pairs and 24 controls at 4 widths, 48 browser states, OK')
 }finally{await browser.close();fs.rmSync(tmp,{recursive:true,force:true})}
}
check().catch(e=>{console.error(e);process.exitCode=1})
