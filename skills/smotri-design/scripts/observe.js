// Evaluate with page.evaluate(require('./observe.js'), {critical:{...}}).
// Read-only. No uploads, cookies, field values, text strings or DOM snapshots.
function observe({critical={},groups={},state="initial"}={}) {
  const width=innerWidth, height=innerHeight, issues=[], sections=[], counts={}
  const list=s=>Array.from(document.querySelectorAll(s))
  const shown=el=>!!el.getClientRects().length && !el.closest('[hidden],[aria-hidden=true],dialog:not([open])') &&
    (el.checkVisibility ? el.checkVisibility({opacityProperty:true,visibilityProperty:true}):getComputedStyle(el).visibility!=='hidden')
  const mark=(code,at,data={})=>issues.push({code,at,...data})
  function pixels(el) {
    const range=document.createRange();range.selectNodeContents(el)
    const r=range.getBoundingClientRect()
    const visible=r.width && r.height ? r : el.getBoundingClientRect()
    return Object.fromEntries(['top','left','right','bottom'].map(k=>[k,Math.round(visible[k])]))
  }
  const measured={}
  for (const [key,sel] of Object.entries(critical)) {
    const elements=list(sel).filter(shown)
    measured[key]=elements.map(pixels)
    if(!elements.length)mark('missing',key)
    measured[key].forEach((r,i)=>{
      if(r.bottom>height||r.top<0||r.left<0||r.right>width)mark('fold',key+'['+i+']',r)
      else {
        const node=document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2)
        if(node && !elements[i].contains(node) && !node.contains(elements[i]))mark('covered',key+'['+i+']')
      }
    })
  }
  for(const [key,sel] of Object.entries(groups)){
    const boxes=list(sel).filter(shown).map(pixels)
    for(let i=1;i<boxes.length;i++){
      const delta=Math.abs(boxes[i].left-boxes[0].left)
      if(delta>2 && delta<14)mark('axis',key+'['+i+']',{delta})
    }
  }
  const seen=new Map()
  for(const el of list('main section,main article,main > div,main aside,main figure').filter(shown).slice(0,120)) {
    const s=getComputedStyle(el), r=el.getBoundingClientRect()
    const row={top:Math.round(r.top),height:Math.round(r.height),count:el.childElementCount,
      pictures:el.querySelectorAll('img,video').length,radius:parseFloat(s.borderTopLeftRadius)}
    if (el.tagName==='SECTION')sections.push(row)
    if(row.radius>=16)counts.round=(counts.round||0)+1
    if(s.backgroundImage.includes('gradient('))counts.gradient=(counts.gradient||0)+1
    if(s.animationName!=='none')seen.set(s.animationName,(seen.get(s.animationName)||0)+1)
    if(s.transform!=='none'&&s.transform.includes('matrix3d'))counts.spatial=(counts.spatial||0)+1
  }
  for (const [key,val] of Object.entries(counts))if(val>=4)mark('repeat-'+key,'page',{count:val})
  for(const [name,n] of seen)if(n>=4)mark('repeat-motion','page',{count:n})
  const equal=(a,b)=>a.count===b.count&&a.pictures===b.pictures&&Math.abs(a.height-b.height)<.1*Math.max(a.height,b.height)
  sections.forEach((s,i)=>{if(i>=2&&equal(s,sections[i-1])&&equal(s,sections[i-2]))mark('rhythm','section'+(i-1))})
  const candidates=list('h1,h2,h3,p,summary,button,th,td,[data-total]').filter(shown)
  for(const [i,el] of candidates.slice(0,500).entries()){
    const at=el.tagName.toLowerCase()+'-'+i
    const text=el.textContent.trim(),s=getComputedStyle(el)
    if(el.scrollWidth>el.clientWidth+2&&el.clientWidth&&['hidden','clip'].includes(s.overflowX))mark('clip',at)
    if(el.tagName==='P'&&el.clientWidth/parseFloat(s.fontSize)>43&&text.length>130)mark('measure',at)
    if(/^H[1-3]$/.test(el.tagName)&&/ваш надежный партнер|лучшее решение|выходим на новый уровень|открыва(й|ем|йте) мир|будущее уже здесь/i.test(text.replace(/ё/g,'е')))mark('generic',at)
    if(el.querySelector('input,textarea,[contenteditable]')||text.length>700)continue
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT)
    let piece
    while((piece=walker.nextNode())){
      if(!piece.textContent.trim())continue
      const range=document.createRange(), lines={}
      for(const m of piece.textContent.matchAll(/\S+/gu)){
        range.setStart(piece,m.index);range.setEnd(piece,m.index+m[0].length)
        const r=range.getClientRects()[0]
        if(r)(lines[Math.round(r.top)]??=[]).push(m[0])
      }
      const rows=Object.values(lines)
      rows.slice(1).forEach((words,j)=>{
        const t=rows[j][rows[j].length-1]
        if(/^(?:и|или|не|за|во?|из|со?|на|для|по|к|от|у)$/i.test(t))mark('orphan',at)
        if(/\d$/.test(t)&&/^(?:₽|€|\$|usd|usdt|руб|[%])/i.test(words[0]))mark('currency',at)
      })
    }
  }
  return {schema:'smotri-observation-1',state,width,height,measured,sections,counts,issues}
}
if(typeof module!=='undefined')module.exports=observe
