// Снимок текущего DOM. Возвращает только коды, числовые признаки и структурные ориентиры.
(() => {
  'use strict';
  const doc = document, root = doc.documentElement;
  const width = root.clientWidth, height = root.clientHeight;
  const contentWidth = (doc.scrollingElement || root).scrollWidth;
  const findings = [], counts = {}, checked = {elements: 0, contrast: 0};
  const controls = 'a[href],button,input:not([type=hidden]),textarea,select,[role=button],[role=link],[role=checkbox],[role=switch],[role=radio],[role=tab],[role=combobox],[role=textbox]';
  const actions = 'a[href],button,input[type=submit],input[type=reset],input[type=button],[role=button],[role=link]';
  const layers = new WeakMap();
  const css = e => {
    if (!layers.has(e)) layers.set(e, getComputedStyle(e));
    return layers.get(e);
  };
  function report(code, e, data = {}) {
    counts[code] = (counts[code] || 0) + 1;
    if (counts[code] > 6) return;
    // Никогда не выдаём id, классы, адреса и содержимое полей.
    const path = [];
    for (let n = e; n && path.length < 5; n = n.parentElement) {
      if (n === root || n === doc.body) { path.unshift(n.localName); break; }
      const tag = /^(a|img|input|button|select|textarea|div|span|p|svg|label|section|article|main|h[1-6])$/.test(n.localName) ? n.localName : '';
      let i = 1;
      for (let s = n.previousElementSibling; s; s = s.previousElementSibling) i++;
      path.unshift(tag + ':nth-child(' + i + ')');
    }
    findings.push({code, selector: path.join('>'), ...data});
  }
  function named(e) {
    const attr = key => e.getAttribute(key)?.trim();
    if (attr('aria-label') || attr('title')) return true;
    if (attr('aria-labelledby')?.split(/\s+/).some(id => {
      const ref = doc.getElementById(id);
      return ref && (ref.textContent.trim() || ref.getAttribute('aria-label')?.trim());
    })) return true;
    if (e.matches('img,input[type=image]')) return !!attr('alt');
    if (e.matches('svg')) return !!e.querySelector('title')?.textContent.trim();
    if (e.matches('input[type=submit],input[type=reset]') || (e.matches('input[type=button]') && attr('value'))) return true;
    if (e.matches('input,select,textarea')) return [...(e.labels || [])].some(l => l.textContent.trim());
    return !!e.innerText?.trim() || [...e.querySelectorAll('img[alt],svg title,[aria-label]')].some(n =>
      !n.closest('[aria-hidden=true]') && (n.getAttribute('alt')?.trim() || n.getAttribute('aria-label')?.trim() || n.textContent.trim()));
  }
  const arrow = /[\u2190-\u2199\u21aa\u2794\u279c\u279e\u27a1\u27f6\u2b08\u2b67\u203a\u2039\u276f\u276e]/u;
  const arrowName = /(?:^|[^a-z])(?:arrow(?:[-_ ]?(?:up|down|left|right|out|forward)){0,2}|external[-_ ]?link|link[-_ ]?external|open[-_ ]?in[-_ ]?new|north[-_ ]?east|chevron[-_ ]?(?:left|right|forward))(?:[^a-z]|$)/i;
  function decorated(e) {
    const text=(e.matches('input') ? e.value : e.innerText || '').trim().replace(/[\ufe0e\ufe0f]/g,'');
    // Skip icon-only controls and directions between two place names.
    if (!/[\p{L}\p{N}]/u.test(text)) return false;
    if (arrow.test(text[0]) || arrow.test(text.slice(-1)) || /^(?:<-|<\s)|(?:->|\s>)$/.test(text)) return true;
    for (const n of [e,...e.querySelectorAll('span,i,svg,use,img,[data-icon],[data-lucide],[aria-hidden]')]) {
      const s=css(n);
      if (s.visibility!=='visible'||s.display==='none'||s.opacity==='0'||!n.getClientRects().length) continue;
      const icons=['class','data-icon','data-lucide','data-testid'].map(k=>n.getAttribute(k));
      if (n.matches('img,use')) icons.push(n.getAttribute('src'),n.getAttribute('href'),n.getAttribute('xlink:href'));
      if (n.matches('svg')) icons.push(n.querySelector('title')?.textContent);
      if (n.matches('i,span') && /material-(?:icons|symbols)/.test(n.className)) icons.push(n.textContent);
      if (arrowName.test(icons.join(' ')) || arrowName.test(s.backgroundImage+' '+s.maskImage)) return true;
      for (const part of ['::before','::after']) {
        const p=getComputedStyle(n,part);
        if (p.display==='none'||p.visibility!=='visible'||p.opacity==='0'||['none','normal'].includes(p.content)) continue;
        if (arrow.test(p.content) || arrowName.test([p.content,p.backgroundImage,p.maskImage].join(' '))) return true;
      }
    }
    return false;
  }
  const painted = color => color && color !== 'transparent' && !/^(?:rgba\(.*, |.* \/ )0\)$/.test(color);
  const edge = (s, side) => parseFloat(s['border'+side+'Width']) > 0 && painted(s['border'+side+'Color']);
  const surface = s => painted(s.backgroundColor) || s.backgroundImage !== 'none' ||
    parseFloat(s.outlineWidth) > 0 && !['none','auto'].includes(s.outlineStyle) && painted(s.outlineColor) ||
    ['Top','Right','Left'].some(side => edge(s,side)) ||
    s.boxShadow.match(/[a-z]+\([^)]*\)/gi)?.some(painted);
  const visible = n => n.getClientRects().length && css(n).visibility === 'visible' &&
    (!n.checkVisibility || n.checkVisibility({opacityProperty:true}));
  const textLine = s => s.textDecorationLine.includes('underline') &&
    s.textDecorationThickness !== '0px' && painted(s.textDecorationColor);
  function underlined(n) {
    const s = css(n);
    if (!visible(n)) return false;
    if (textLine(s)) return true;
    if (edge(s,'Bottom') && !surface(s)) {
      // Широкая черта между строками списка часто служит разделителем.
      const range = doc.createRange();
      range.selectNodeContents(n);
      if (n.matches('input') || range.getBoundingClientRect().width >= n.getBoundingClientRect().width/2) return true;
    }
    if (n.matches('span,i') && !n.innerText?.trim() && painted(s.backgroundColor)) {
      const box = n.getBoundingClientRect(), host = n.parentElement.getBoundingClientRect();
      if (box.height > 0 && box.height <= 3 && box.width >= host.width/2 && box.top >= host.top + host.height/2) return true;
    }
    if (s.backgroundImage.startsWith('linear-gradient(') && s.backgroundPositionY === '100%' &&
        /^100% [1-3]px$/.test(s.backgroundSize) && s.backgroundRepeat === 'no-repeat') return true;
    const shadow = /^([^)]*\)) 0px -[1-3]px 0px 0px inset$/.exec(s.boxShadow);
    if (shadow && painted(shadow[1]) && !painted(s.backgroundColor)) return true;
    for (const part of ['::after','::before']) {
      const p = getComputedStyle(n,part);
      if (['none','normal'].includes(p.content) || p.visibility !== 'visible' || p.opacity === '0' || p.display === 'none') continue;
      if (p.position === 'absolute' ? p.bottom === 'auto' : part !== '::after' || p.display !== 'block') continue;
      const h = parseFloat(p.height) || 0;
      const {width:w, height} = n.getBoundingClientRect();
      if (p.position === 'absolute' && parseFloat(p.bottom) > height/2) continue;
      const line = p.width.endsWith('%') ? parseFloat(p.width)*w/100 : parseFloat(p.width);
      if (line < w/2 || p.transform.startsWith('matrix(0, 0,') || p.scale === '0') continue;
      if (h <= 3 && (edge(p,'Bottom') || edge(p,'Top') || h > 0 && (painted(p.backgroundColor) || p.backgroundImage !== 'none'))) return true;
    }
    return false;
  }
  function hiddenPeer(e) {
    const s = css(e);
    // У потомка может быть visibility:visible, а display:contents сохраняет текст без собственной рамки.
    return s.display === 'none' || s.opacity === '0' || s.visibility !== 'visible' && !e.innerText?.trim();
  }
  function contentPreview(e) {
    // У карточки или строки каталога есть собственное содержание, а соседние записи не образуют пару команд.
    if (e.childElementCount < 2) return false;
    const box = e.getBoundingClientRect(), line = parseFloat(css(e).lineHeight) || parseFloat(css(e).fontSize)*1.2;
    if (box.height >= 3*line && e.innerText?.trim().split(/\n+/).length >= 3 &&
        [...e.children].some(n => n.innerText?.trim() && visible(n) && n.getBoundingClientRect().height >= 2*line)) return true;
    const media = e.querySelector('img,video,canvas');
    if (!media || !visible(media)) return false;
    const r = media.getBoundingClientRect();
    return r.width >= box.width/2 && r.height >= box.height*.4;
  }
  function linkLikeAction(e) {
    if (!(e.matches('input') ? e.value : e.innerText)?.trim() && !e.matches('input:not([value]):is([type=submit],[type=reset])')) return false;
    if (e.closest('nav,[role=navigation],[role=menu],[role=menubar],[role=menuitem],[role=tablist],[role=tab],[aria-current],[aria-selected],.nav,.navigation,.menu,.tabs,.tab,.breadcrumbs,.pagination')) return false;
    const link = e.matches('a:not([role=button]),[role=link]');
    if (contentPreview(e)) return !link && textLine(css(e));
    let paired = false, links = false;
    const group = e.closest('.actions,.cta,.button-group,[data-actions],[role=group]');
    const choice = 'button:is([aria-pressed=true],[aria-pressed=false])';
    const toggles = group?.matches('[role=group]:is([aria-label],[aria-labelledby])') && e.matches(choice);
    // Учитываем соседние действия в отдельных обёртках, не обходим всю секцию.
    for (let item = e, depth = 0; item && depth < 3; item = item.parentElement, depth++) {
      for (const side of ['previousSibling','nextSibling']) {
        let peer = item[side];
        while (peer && (peer.nodeType === 8 ||
               peer.nodeType === 3 && !/[\p{L}\p{N}]/u.test(peer.nodeValue) ||
               peer.nodeType === 1 && hiddenPeer(peer))) peer = peer[side];
        if (!peer) continue;
        if (peer.nodeType !== 1) {
          if (link && peer.nodeType === 3) return false;
          continue;
        }
        if (peer.matches('span,div,p') && peer.childElementCount === 1 && peer.firstElementChild.matches(actions))
          peer = peer.firstElementChild;
        if (!visible(peer)) continue;
        if (peer.matches(actions)) {
          if (contentPreview(peer)) continue;
          // Равноправный выбор в именованной группе. Подчёркивания проверяем и здесь.
          if (toggles && group.contains(peer) && peer.matches(choice) && !surface(css(peer))) continue;
          if (peer.matches('button,input,[role=button]') || surface(css(peer)) ||
              group && group.contains(peer) && side === 'previousSibling') paired = true;
          else links = true;
        } else if (link && css(peer).display === 'inline' && peer.innerText?.trim()) return false;
      }
      if (paired || !item.parentElement?.matches('div,span,strong,em,b,i,p') || item.parentElement.childElementCount !== 1) break;
    }
    if (link && !paired && !group && (links || e.closest('h1,h2,h3,h4,h5,h6,li,footer') || e.querySelector('h1,h2,h3,h4,h5,h6,p'))) return false;
    if (paired && !surface(css(e))) return true;
    return underlined(e) || [...e.querySelectorAll('span,u,strong,em,b,i,small')].some(underlined);
  }
  function hasLargerLabel(e) {
    if (!e.matches('input,select,button,textarea')) return false;
    return [...(e.labels || [])].some(label => {
      const r = label.getBoundingClientRect();
      return r.width >= 24 && r.height >= 24 && css(label).pointerEvents !== 'none' && css(label).visibility === 'visible';
    });
  }
  function luminance(rgb) {
    const match = /^rgb\((\d+), (\d+), (\d+)\)$/.exec(rgb);
    if (!match) return null;
    const [r,g,b] = match.slice(1).map(t => t / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126*r + .7152*g + .0722*b;
  }
  function contrast(e, s, line) {
    if (!line || line.width < 2 || s.textShadow !== 'none' || s.webkitTextStrokeWidth && parseFloat(s.webkitTextStrokeWidth)) return;
    const x = (line.left + line.right)/2, y = (line.top + line.bottom)/2;
    if (x <= 0 || x >= width || y <= 0 || y >= height) return;
    const fg = luminance(s.webkitTextFillColor || s.color);
    if (fg === null) return;
    let bg = null, base;
    for (let n = e; n; n = n.parentElement) {
      const a = css(n);
      if (a.opacity !== '1' || a.mixBlendMode !== 'normal' || a.filter !== 'none' || a.maskImage && a.maskImage !== 'none') return;
      if (bg !== null) continue;
      if (a.backgroundImage !== 'none' || a.boxShadow.includes('inset')) return;
      if (['::before','::after'].some(p => !['none','normal'].includes(getComputedStyle(n,p).content))) return;
      if (a.backgroundColor === 'rgba(0, 0, 0, 0)') continue;
      bg = luminance(a.backgroundColor);
      if (bg === null) return;
      base = n;
    }
    if (bg === null) return;
    const stack = doc.elementsFromPoint(x,y), end = stack.indexOf(base);
    if (stack[0] !== e || end < 0 || stack.slice(0,end).some(n => !n.contains(e))) return;
    const px = parseFloat(s.fontSize);
    const minimum = px >= 24 || (parseFloat(s.fontWeight) >= 700 && px >= 56/3) ? 3 : 4.5;
    const ratio = (Math.max(fg,bg)+.05)/(Math.min(fg,bg)+.05);
    checked.contrast++;
    if (ratio < minimum) report('contrast',e,{ratio: +ratio.toFixed(3), minimum});
  }
  if (contentWidth > width+1) report('overflow-x',root,{extra: contentWidth-width});
  const walk = doc.createTreeWalker(doc.body || root, NodeFilter.SHOW_ELEMENT);
  let e;
  while ((e = walk.nextNode()) && checked.elements < 12000) {
    checked.elements++;
    if (!(e instanceof HTMLElement || e instanceof SVGSVGElement) || !visible(e)) continue;
    const s = css(e);
    const r = e.getBoundingClientRect();
    if (e.matches(actions)) {
      if (decorated(e)) report('decorative-arrow',e);
      if (linkLikeAction(e)) report('link-like-action',e);
    }
    if (!e.closest('[inert],[aria-hidden=true]')) {
      if (e.matches('img:not([alt]):not([role=none]):not([role=presentation])') && !named(e)) report('missing-alt',e);
      if (e.matches(controls+',svg[role=img]') && !named(e)) report('missing-name',e);
      if (e.matches(controls) && !e.matches(':disabled,[aria-disabled=true],input[type=checkbox],input[type=radio]') &&
          !(s.display === 'inline' && e.matches('a')) && r.width && r.height && Math.min(r.width,r.height) < 23.9 && !hasLargerLabel(e))
        report('small-target',e,{width:Math.round(r.width),height:Math.round(r.height)});
      if (e.matches('a[href^="#"]') && !doc.querySelector('base[href]')) {
        const raw = e.getAttribute('href').slice(1);
        if (raw && !/^[!/?]|[:=]/.test(raw)) {
          let id = raw;
          try { id = decodeURIComponent(raw); } catch {}
          if (id.toLowerCase() !== 'top' && !doc.getElementById(id) && ![...doc.getElementsByName(id)].some(n=>n.matches('a')))
            report('missing-anchor',e);
        }
      }
    }
    if (e.matches('img') && e.complete && !e.naturalWidth && (e.currentSrc || e.getAttribute('src') || e.getAttribute('srcset')))
      report('failed-image',e);
    if (e.matches('svg[viewBox]') && !(e.viewBox.baseVal.width > 0 && e.viewBox.baseVal.height > 0)) report('invalid-viewbox',e);
    if (!(e instanceof HTMLElement) || e.matches('select,option,textarea,script,style,:disabled,[aria-disabled=true]')) continue;
    if (r.width <= 1 && r.height <= 1 && s.position === 'absolute' && s.clipPath === 'inset(50%)') continue;
    const clip = axis => /^(clip|hidden)$/.test(s['overflow'+axis]);
    const cutX = clip('X') && e.scrollWidth > e.clientWidth + 1;
    const cutY = clip('Y') && e.scrollHeight > e.clientHeight + 1;
    const testClip = (cutX || cutY) && s.textOverflow !== 'ellipsis' && !(parseInt(s.webkitLineClamp) > 0) && s.transform === 'none';
    const testColor = checked.contrast < 200 && r.bottom > 0 && r.top < height;
    if (!testClip && !testColor) continue;
    const txt = [...e.childNodes].find(n => n.nodeType === 3 && n.nodeValue.trim());
    if (!txt) continue;
    const range = doc.createRange();
    range.selectNodeContents(txt);
    const box = range.getBoundingClientRect();
    if (testClip && ((cutX && (box.left < r.left-1 || box.right > r.right+1)) ||
        (cutY && (box.top < r.top-1 || box.bottom > r.bottom+1)))) report('clipped-text',e);
    if (testColor) contrast(e,s,range.getClientRects()[0]);
  }
  return {viewport:{width,height,contentWidth},ready:doc.readyState,checked,truncated:!!e,counts,findings,
    limits:['До 12 000 элементов основного DOM и 6 примеров на код. Без iframe и теневого DOM.',
      'Проверка имени приблизительная. Цели меньше 24 CSS px требуют проверки расстояний и доступных альтернатив.',
      'Стрелки у текста проверены по символам, CSS и названиям иконок. Векторные контуры и изображения проверь глазами.',
      'Подчёркивание действий и ссылки рядом с кнопками определены по CSS и соседям в разметке. Назначение ссылки уточни по контексту.',
      'Обрезка проверена по первому прямому фрагменту текста. Ellipsis и ограничение строк пропущены.',
      'Контраст оценён для первых 200 подходящих видимых текстов на явном сплошном фоне. Перекрытия проверь на кадре.',
      'Снимок одного состояния не проверяет клавиатуру, переходы, адаптивность и смысл визуала.']};
})()
