// A Playwright Page supplied by the caller, on an isolated test fixture.
// No built-in navigation, guessing buttons, network requests or writing to disk.
const observe=require('./observe.js')
async function capture(page,{reset,actions={},critical={},groups={},shots,widths=[320,390,768,1440],modes=['no-preference','reduce'],settle=100}={}){
  if(typeof reset!=='function')throw new Error('Provide reset(page) for an isolated fixture')
  const items=[],missing=[]
  for(const width of widths)for(const motion of modes){
    const height=width<600?844:900
    await page.setViewportSize({width,height})
    await page.emulateMedia({reducedMotion:motion})
    await reset(page)
    for(const state of ['initial','scroll','focus','action','interrupt','return']){
      let meta
      if(state==='initial')await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
      else if(state==='scroll')await page.evaluate(()=>scrollBy({top:innerHeight*.82,behavior:'instant'}))
      else if(state==='focus'){
        await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}))
        await page.keyboard.press('Tab')
      }else if(typeof actions[state]==='function')meta=await actions[state](page)
      else {missing.push({width,height,motion,state});continue}
      if(state!=='action')await page.waitForTimeout(settle)
      const selectors=typeof critical==='function'?critical(state,width):critical
      const item=await page.evaluate(observe,{state,critical:selectors,groups})
      item.motion=motion
      if(meta===false)item.issues.push({code:'path',at:state})
      if(shots)await shots(page,{width,height,motion,state})
      items.push(item)
    }
  }
  return {schema:'smotri-run-7',items,missing}
}
module.exports=capture
