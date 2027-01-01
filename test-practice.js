// Offline integration test. No uploads, downloads of dependencies or real user profiles.
const {chromium}=require('playwright')
const {mkdtempSync,rmSync,readFileSync,writeFileSync,mkdirSync}=require('node:fs')
const {join}=require('node:path')
const {tmpdir}=require('node:os')
const {execFileSync}=require('node:child_process')
const assert=require('node:assert/strict')
const dir=mkdtempSync(join(tmpdir(),'smotri-practice-'))
const root=join(__dirname,'skills/smotri-design')
const observe=require('./skills/smotri-design/scripts/observe.js')
function run(name,...args) {
  return execFileSync(process.env.PYTHON || 'python3',
    ['-B',join(root,'scripts',name+'.py'),...args],{encoding:'utf8',cwd:dir})
}
async function collect(page){
 const event=page.waitForEvent('download')
 await page.locator('#save').click()
 return readFileSync(await (await event).path(),'utf8')
}
async function test(){
 const browser=await chromium.launch({executablePath:process.env.SMOTRI_CHROMIUM || chromium.executablePath()})
 try{
 const errors=[]
 const cases=JSON.parse(readFileSync(join(root,'references','benchmarks.json')))
 for(const side of ['old','new']){
   mkdirSync(join(dir,side))
   for(const [id] of cases){
     const proposal={title:side,scene:'</script>',mobile:'mobile',continuation:'next',risk:'risk'}
     writeFileSync(join(dir,side,id+'.json'),JSON.stringify({proposals:[proposal]}))
   }
 }
 run('blind','plans','old','new','table')
 run('lab','album','exercise.html')
 for(const width of [390,1280]){
   const p=await browser.newPage({viewport:{width,height:844}})
   p.setDefaultTimeout(6000)
   p.on('pageerror',e=>errors.push(e.message))
   p.on('request',r=>{if(!r.url().startsWith('blob:'))errors.push(r.url().slice(0,80))})
   await p.route('**/*',r=>r.abort())
   await p.setContent(readFileSync(join(dir,'exercise.html'),'utf8'))
   assert.equal(await p.locator('#guide article').count(),70)
   assert.equal(await p.locator('#review').isVisible(),false)
   await p.locator('#note').fill('пояснение')
   await p.locator('.card').first().press('Enter')
   assert.equal(await p.locator('#review').isVisible(),true)
   assert.equal(JSON.parse(await collect(p)).answers.P001.reason,'пояснение')
   for(const preference of ['reduce','no-preference']){
     await p.emulateMedia({reducedMotion:preference})
     const issues=await p.evaluate(()=>{
       const problems=[]
       for(let i=0;i<100;i++){
         step(i)
         if(document.documentElement.scrollWidth>innerWidth+1)problems.push([i,'page'])
         for(const box of document.querySelectorAll('.scene')){
           const r=box.getBoundingClientRect()
           const cs=Array.from(box.children).filter(x=>x.textContent)
           for(const [j,child] of cs.entries()){
             const c=child.getBoundingClientRect()
             if(c.x<r.x||c.right>r.right+2||c.bottom>r.bottom+1)problems.push([i,'overflow',child.textContent])
             for(const t of cs.slice(j+1)){
               const z=t.getBoundingClientRect()
               if(Math.min(z.right,c.right)-Math.max(c.left,z.left)>2&&Math.min(z.bottom,c.bottom)-Math.max(c.top,z.top)>2)problems.push([i,'overlap'])
             }
           }
         }
         votes[0].click()
         if(get('review').hidden)throw Error(i)
       }
       return problems
     })
     assert.deepEqual(issues,[])
   }
   await p.locator('summary').click()
   await p.locator('#searchGuide').fill('LE278')
   assert.equal(await p.locator('#guide article').count(),1)
   await p.goto('about:blank')
   await p.setContent(readFileSync(join(dir,'table','review.html'),'utf8'))
   assert.equal(await p.locator('#ballot button').count(),24)
   await p.locator('#ballot button').first().press('Space')
   await p.locator('#next').click()
   const path=join(dir,'answer.json')
   writeFileSync(path,await collect(p))
   const score=JSON.parse(run('blind','score','table/private-key.json',path))
   assert.equal(score.counts.beauty.skipped,11)
   assert.equal(score.ballots,1)
   await p.goto("about:blank")
   await p.setContent('<style>body{margin:0}p{margin:0;height:100px}main{display:block}section{min-height:20px}</style><main><p>1</p><div style="height:765px"></div><p>2</p><section></section><section></section><section></section></main>')
   const before=await p.evaluate(observe,{critical:{price:'p'}})
   assert.ok(before.issues.some(r=>r.code==='fold'&&r.at==='price[1]'))
   assert.ok(before.issues.some(r=>r.code==='rhythm'))
   await p.addStyleTag({content:'main div {height:400px !important}'})
   const after=await p.evaluate(observe,{critical:{price:'p'}})
   for(const [name,obs] of Object.entries({before,after}))writeFileSync(join(dir,name+'.json'),JSON.stringify(obs))
   assert.ok(JSON.parse(run('review','after.json','--before','before.json')).cleared.includes('fold/price[1]'))
   await p.close()
   console.log('OK',width,'100 × 2, библиотека, клавиатура, экспорт, слепая проверка и повтор')
 }
 assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>rmSync(dir,{recursive:true,force:true}))
