// Запускай в своём тестовом браузере перед действием. Чтение без отправки данных.
// Возвращает Promise. Не вызывает анимаций, не переключает фокус и настройки.
(async () => {
  "use strict";
  const doc = document;
  const query = window.matchMedia("(prefers-reduced-motion: reduce)");
  const start = performance.now();
  const seen = new WeakSet(), rows = [], intervals = [];
  const limit = 80;
  const result = {
    reduced: query.matches, changedPreference: false, hidden: doc.hidden,
    supported: typeof doc.getAnimations === "function",
    focusChanges: 0, focusLosses: 0, viewportChanges: 0,
    frameCallbacks: 0, durationMs: 0, medianGapMs: null, p95GapMs: null, largestGapMs: null,
    observed: 0, truncated: false, incomplete: false, samples: rows
  };
  // Возвращай только известные свойства и номера. В имени CSS-переменной
  // или произвольном атрибуте может оказаться проектная информация.
  const props = new Set(("height minHeight maxHeight width minWidth maxWidth top left right bottom " +
    "margin marginLeft marginTop marginRight marginBottom padding paddingLeft paddingTop paddingRight paddingBottom " +
    "gap gridTemplateRows gridTemplateColumns fontSize letterSpacing lineHeight flexBasis " +
    "transform translate rotate scale opacity filter backdropFilter backgroundColor backgroundPosition " +
    "color borderRadius boxShadow clipPath maskImage visibility display d strokeDashoffset fill offsetDistance").split(" "));
  const layout = /^(height|width|top|left|right|bottom|margin|padding|gap|grid|font|letter|line|flex|min|max)/;
  const spatial = /^(transform|translate|scale|rotate|offsetDistance|d$|clipPath)/;
  function bounds() {
    const v = window.visualViewport;
    return v ? [v.offsetLeft, v.offsetTop, v.offsetLeft + v.width, v.offsetTop + v.height]
      : [0, 0, innerWidth, innerHeight];
  }
  let previous = 0, lastScan = -Infinity, active = doc.activeElement, viewport = bounds();
  function observe() {
    if (!result.supported || result.truncated) return;
    for (const a of doc.getAnimations()) {
      if (seen.has(a) || (a.playState !== "running" && !a.pending)) continue;
      if (rows.length >= limit) { result.truncated = true; break; }
      seen.add(a);
      result.observed++;
      const effect = a.effect;
      if (!effect?.getKeyframes) { result.incomplete = true; continue; }
      const keys = new Set();
      let other = false;
      for (const f of effect.getKeyframes()) for (const k of Object.keys(f)) {
        if (["offset","computedOffset","easing","composite"].includes(k)) continue;
        if (props.has(k)) keys.add(k); else other = true;
      }
      const t = effect.getTiming();
      const ms = Number.isFinite(t.duration) ? Math.round(t.duration) : null;
      const names = Array.from(keys);
      const row = { atMs: Math.round(performance.now() - start), names, other, durationMs: ms,
        loops: t.iterations === Infinity, layoutRisk: names.some(k => layout.test(k)),
        spatial: names.some(k => spatial.test(k)), reduced: query.matches, outside: null };
      const target = effect.target;
      if (target instanceof Element) {
        const rect = target.getBoundingClientRect();
        if (rect.width && rect.height)
          row.outside = rect.bottom <= viewport[1] || rect.right <= viewport[0] ||
            rect.top >= viewport[3] || rect.left >= viewport[2];
      }
      rows.push(row);
    }
  }
  await new Promise(resolve => {
    let raf = 0;
    const visibility = () => { result.hidden ||= doc.hidden; };
    const preference = () => { result.changedPreference = true; };
    doc.addEventListener("visibilitychange", visibility);
    query.addEventListener?.("change", preference);
    const timer = setTimeout(finish, 1900);
    function finish() {
      doc.removeEventListener("visibilitychange", visibility);
      query.removeEventListener?.("change", preference);
      clearTimeout(timer);
      cancelAnimationFrame(raf);
      result.hidden ||= doc.hidden;
      result.durationMs = Math.round(performance.now() - start);
      result.incomplete ||= result.hidden || !result.supported || result.truncated || result.frameCallbacks < 2;
      resolve();
    }
    function sample(t) {
      result.frameCallbacks++;
      if (previous && t > previous) intervals.push(t - previous);
      previous = t;
      const focus = doc.activeElement;
      if (focus !== active) {
        result.focusChanges++;
        if (!focus || focus === doc.body) result.focusLosses++;
        active = focus;
      }
      const box = bounds();
      if (box.some((value,i) => value !== viewport[i])) {
        viewport = box;
        result.viewportChanges++;
      }
      result.changedPreference ||= query.matches !== result.reduced;
      if (t - lastScan >= 44) {
        try { observe(); } catch { result.incomplete = true; }
        lastScan = t;
      }
      if (doc.hidden || performance.now() - start >= 1400) finish();
      else raf = requestAnimationFrame(sample);
    }
    raf = requestAnimationFrame(sample);
  });
  if (intervals.length) {
    intervals.sort((a,b) => a-b);
    const gap = p => Math.round(intervals[Math.ceil(p*intervals.length)-1]*10)/10;
    result.medianGapMs = gap(.5);
    result.p95GapMs = gap(.95);
    result.largestGapMs = gap(1);
  }
  return result;
})()
