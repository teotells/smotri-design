// Optional integration check. Requires Playwright. No external traffic or user files.
const {chromium}=require('playwright')
const {mkdtempSync,rmSync,readFileSync}=require('node:fs')
const {join}=require('node:path')
const {tmpdir}=require('node:os')
const {execFileSync}=require('node:child_process')
const assert=require('node:assert/strict')
const dir=mkdtempSync(join(tmpdir(),'smotri-exhibit-'))
function run(name,...args) {
  return execFileSync(process.env.PYTHON || 'python3',
    ['-B',join(__dirname,'skills/smotri-design/scripts',name+'.py'),...args],{encoding:'utf8',cwd:dir})
}
async function test(){
  const browser=await chromium.launch({executablePath:process.env.SMOTRI_CHROMIUM || chromium.executablePath()})
  try {
    const errors=[]
    async function load(script,width,...args){
      const file=join(dir,script+'-'+width+'.html')
      run(script,...args,file)
      const page=await browser.newPage({viewport:{width,height:930}})
      page.setDefaultTimeout(7000)
      page.on('pageerror',e=>errors.push(e.message))
      page.on('request',r=>errors.push(r.url().slice(0,60)))
      await page.route('**/*',r=>r.abort())
      await page.setContent(readFileSync(file,'utf8'))
      return page
    }
    const p=await load('studio',1440,'exhibit')
    const works=JSON.parse(run('studio','cases')), pairs=JSON.parse(run('studio','contrasts'))
    for(const width of [390,1440]){
      await p.setViewportSize({width,height:930})
      await p.click('#cases')
      for (const id of Object.keys(works)){
        await p.selectOption('#pick',id)
        assert.equal(await p.innerText('#title'),works[id])
        const drafts=new Set()
        for (const btn of await p.locator('#ideas button').all()){
          await btn.focus()
          await p.keyboard.press('Enter')
          assert.equal(await btn.getAttribute('aria-pressed'),'true')
          drafts.add(await p.innerText('aside h2'))
          await p.uncheck('#changed')
          const before=await p.innerText('#stage')
          await p.focus('#changed')
          await p.keyboard.press('Space')
          assert.notEqual(await p.innerText('#stage'),before)
          assert.match(await p.innerText('#event'),/Исправление/)
          const clipped=await p.evaluate(()=>[document.documentElement,...document.querySelectorAll('.sheet,.poster,.poster strong, .sheet .center>div')].filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>x.className))
          assert.deepEqual(clipped,[],id+' '+width+' '+clipped)
        }
        assert.equal(drafts.size,3)
        await p.click('#compare')
        assert.equal(await p.locator('#triptych>article').count(),3)
        await p.check('#mono')
        assert.equal(await p.locator('#triptych.mono .sheet').count(),3)
        await p.click('#stress')
        assert.equal(await p.isChecked('#changed'),false)
        assert.ok(await p.evaluate(()=>[...document.querySelectorAll('#triptych .sheet')].every(e=>e.scrollWidth<=e.clientWidth+1)))
        await p.click('#back')
        await p.click('aside button')
        assert.equal(await p.inputValue('#pick'),JSON.parse(run('studio','cases',id)).pair)
        await p.click('#cases')
      }
      await p.click('#pairs')
      for(const id of Object.keys(pairs)){
        await p.selectOption('#pick',id)
        assert.equal(await p.innerText('#title'),pairs[id])
        assert.equal(await p.locator('.sample').count(),2)
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),id)
      }
      const gallery=await load('gallery',width)
      await gallery.locator('#grid button').first().click()
      const form=gallery.locator('figure.extra details.pinform').first()
      await form.locator('summary').click()
      await form.locator('select').selectOption('граница')
      await form.locator('input').fill('Слева')
      await form.locator('textarea').fill('Сохранить контур')
      await gallery.keyboard.press('ArrowLeft')
      await form.locator('button').click()
      await gallery.keyboard.press('Escape')
      const pending=gallery.waitForEvent('download')
      await gallery.click('#board>button')
      const file=join(dir,'board.json')
      await (await pending).saveAs(file)
      const plan=JSON.parse(run('design','plan','сайт мастерской','--json','--art-only','--board',file))
      assert.equal(plan.board[0].frame,1)
      assert.equal(plan.ideas[2].pins[0].role,'граница')
      await gallery.locator('#board>div button').first().click()
      assert.equal(await gallery.locator('figure.extra textarea').first().inputValue(),'Сохранить контур')
      await gallery.keyboard.press('Escape')
      await gallery.getByRole('button',{name:/Убрать /}).first().click()
      assert.equal(await gallery.isVisible('#board'),false)
      await gallery.close()
      console.log(width,'· 18 эскизов × 2 состояния, 12 пар, подборка и импорт')
    }
    assert.deepEqual(errors,[])
  } finally {await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>rmSync(dir,{recursive:true,force:true}))
