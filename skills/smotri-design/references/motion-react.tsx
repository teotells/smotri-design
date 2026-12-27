"use client";

// Два независимых примера для React 19. Только диафрагме нужен Motion.
// Стили ограничены .optics. Встроить можно по одному компоненту.
import { useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import type { ReactNode } from "react";
import { animate, motion, useMotionValue, useTransform } from "motion/react";
import type { MotionValue } from "motion/react";
import "./motion-react.css";

const preference = "(prefers-reduced-motion: reduce)";

function subscribe(notify: () => void) {
  const query = window.matchMedia?.(preference);
  query?.addEventListener("change", notify);
  return () => query?.removeEventListener("change", notify);
}

function useStill() {
  return useSyncExternalStore(subscribe, () => window.matchMedia?.(preference).matches ?? true, () => true);
}

const stops = [2, 2.8, 4, 5.6, 8] as const;
const count = 9;
const sector = 2 * Math.PI / count;
const rim = 152;

function polar(radius: number, radians: number) {
  return (radius * Math.cos(radians)).toFixed(3) + " " + (radius * Math.sin(radians)).toFixed(3);
}

// Неподвижный штифт на ободе. Режущая кромка касается круга радиуса r.
// Соседние касательные образуют девятиугольник. Изменяется только его просвет.
function bladePath(radius: number) {
  const r = radius / Math.cos(sector / 2);
  const a = Math.acos(radius / rim) - sector / 2;
  return "M " + rim + " 0 A " + rim + " " + rim + " 0 0 1 " + polar(rim, sector) +
    " L " + polar(r, a + sector) + " L " + polar(r, a) + " Z";
}

function Blade({ i, radius, paint }: { i: number; radius: MotionValue<number>; paint: string }) {
  const d = useTransform(radius, bladePath);
  return <motion.path transform={"rotate(" + (360 * i / count) + ")"} d={d}
    fill={paint} stroke="#101215" strokeWidth="1.2" strokeLinejoin="round" />;
}

export function Aperture({ still = false }: { still?: boolean }) {
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const paint = (name: string) => "url(#" + id + name + ")";
  const [index, choose] = useState(2);
  const stop = stops[index] ?? stops[2];
  const system = useStill();
  const instant = still || system;
  const radius = useMotionValue(52);
  const angle = useTransform(radius, r => Math.log2(52 / r) * -32);
  const area = Math.round(100 * (stops[0] / stop) ** 2);

  useLayoutEffect(() => {
    const next = 208 / stop;
    if (instant || radius.get() === next) {
      radius.jump(next);
      return;
    }
    // Прерванная смена начинает следующий ход из видимого положения.
    const motor = animate(radius, next, { duration: 0.36, ease: [0.24, 0.76, 0.18, 1] });
    return () => motor.stop();
  }, [radius, stop, instant]);

  return <section className="optics aperture" aria-labelledby={id + "title"}>
    <div className="optic-body">
      <p className="optic-index">01 &nbsp; Управление светом</p>
      <h2 id={id + "title"}>Диафрагма</h2>
      <p className="optic-lead">Меняйте число под объективом. Чем оно больше, тем меньше отверстие между лепестками.</p>
      <p className="optic-reading" role="status" aria-atomic="true"><strong>{area}%</strong> от площади отверстия при f/2</p>
    </div>
    <div className="optic-stage">
      <svg className="optic-lens" viewBox="-248 -248 496 496" aria-hidden="true" focusable="false">
        <defs>
          <linearGradient id={id+"case"} x1="0" y1="0" x2=".8" y2="1">
            <stop stopColor="#686662"/><stop offset=".24" stopColor="#25272a"/>
            <stop offset=".5" stopColor="#14171a"/><stop offset=".82" stopColor="#08090b"/><stop offset="1" stopColor="#484846"/>
          </linearGradient>
          <linearGradient id={id+"blade"} x1=".12" y1=".25" x2=".85" y2=".65">
            <stop stopColor="#45494d"/><stop offset=".55" stopColor="#2b3033"/><stop offset="1" stopColor="#1b1d21"/>
          </linearGradient>
          <radialGradient id={id+"glass"} cx=".38" cy=".27" r=".8">
            <stop stopColor="#feefc0"/><stop offset=".11" stopColor="#b4e7d3"/>
            <stop offset=".32" stopColor="#297b7b"/><stop offset=".6" stopColor="#19333e"/>
            <stop offset=".78" stopColor="#171b2d"/><stop offset=".93" stopColor="#352030"/>
            <stop offset="1" stopColor="#0e1016"/>
          </radialGradient>
          <path id={id+"name"} d="M -188 0 A 188 188 0 0 1 188 0"/>
          <path id={id+"number"} d="M -199 0 A 199 199 0 0 0 199 0"/>
        </defs>
        <circle r="230" fill={paint("case")} stroke="#111112" strokeWidth="2" />
        <circle r="223" fill="none" stroke="#0e0f12" strokeWidth="12" strokeDasharray="1.9 3.7"/>
        <circle r="213" fill="#151718" stroke="#7f7b73" strokeWidth="1"/>
        <circle r="209" fill={paint("case")} stroke="#050508" strokeWidth="3"/>
        <circle r="205" fill="#1d2021" stroke="#343537"/>
        <g fontSize="14" letterSpacing="3.4" fill="#eee9dd" textAnchor="middle" fontFamily="Helvetica Neue, Arial, sans-serif">
          <text><textPath href={"#"+id+"name"} startOffset="50%">SMOTRI &nbsp; OPTICS</textPath></text>
          <text><textPath href={"#"+id+"number"} startOffset="50%">50 mm &nbsp; 1:2 &nbsp; N° 0001</textPath></text>
        </g>
        <circle cx="-193" cy="0" r="5" fill="#ff5c39"/>
        <circle cx="193" cy="0" r="3" fill="#eee9dd"/>
        <circle r="179" fill="#0c0d0e" stroke="#414447" strokeWidth="1.6"/>
        <motion.g style={{ rotate: angle, transformOrigin: "50% 50%", transformBox: "fill-box" }}>
          {Array.from({length: 180}, (_, i) =>
            <line key={i} transform={"rotate("+i*2+")"} x1="0" x2="0" y1="-174"
              y2={i%8 ? -169 : -163} stroke={i===0?"#ff6840":i%8?"#575654":"#cdc5b5"} strokeWidth={i===0?3:1.2} />
          )}
        </motion.g>
        <circle r="159" fill="#08090a" stroke="#292b2e" strokeWidth="4"/>
        <circle r="145" fill="#16181d"/>
        <circle r="118" fill={paint("glass")}/>
        <ellipse cx="-25" cy="-42" rx="68" ry="25" transform="rotate(-25)" fill="#f8fff2" opacity=".13"/>
        <ellipse cx="31" cy="48" rx="51" ry="14" transform="rotate(-34)" fill="#69a6c8" opacity=".28"/>
        <circle r="83" fill="none" stroke="#9be0f9" opacity=".18"/>
        <ellipse cx="-11" cy="-9" rx="6" ry="3.5" transform="rotate(-25)" fill="#fffef0" opacity=".8"/>
        {Array.from({length: count}, (_, i) => <Blade key={i} i={i} radius={radius} paint={paint("blade")} />)}
        <circle r="154" fill="none" stroke="#101113" strokeWidth="7"/>
      </svg>
      <fieldset>
        <legend>Диафрагменное число</legend>
        <div className="optic-stops">
          {stops.map((n,i) => <label key={n}>
            <input type="radio" name={id+"stop"} value={n} checked={i===index} onChange={() => choose(i)} />
            <span>f/{String(n).replace(".",",")}</span>
          </label>)}
        </div>
      </fieldset>
    </div>
  </section>;
}

// Раскрытие на нативном Web Animations API. Данные не зависят от завершения эффекта.
export function Disclosure({ title, children, still = false }: {
  title: string; children: ReactNode; still?: boolean;
}) {
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const system = useStill();
  const instant = still || system;
  const playing = useRef<Animation | null>(null);

  useLayoutEffect(() => {
    const box = panel.current!;
    const inner = content.current!;
    let last = inner.getBoundingClientRect().height;
    function render() {
      const start = box.getBoundingClientRect().height;
      const end = open ? inner.getBoundingClientRect().height : 0;
      playing.current?.cancel();
      playing.current = null;
      // Установи окончательное значение до старта. При отмене активного эффекта
      // обычная раскладка не зависит от таймера или разрешения Promise.
      box.style.height = open ? "auto" : "0px";
      if (instant || !box.animate || Math.abs(end - start) < 1) return;
      const animation = box.animate([{height:start+"px"}, {height:end+"px"}],
        { duration: 200, easing:"cubic-bezier(.24,.7,.2,1)" });
      playing.current = animation;
      animation.onfinish = () => {
        if (playing.current === animation) playing.current = null;
      };
    }
    render();
    if (!open || instant || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => {
      const next = inner.getBoundingClientRect().height;
      if (Math.abs(next - last) >= 1 && playing.current) render();
      last = next;
    });
    observer.observe(inner);
    return () => observer.disconnect();
  }, [open, instant]);

  useEffect(() => () => { playing.current?.cancel(); playing.current = null; }, []);

  return <div className="optics optic-fold" onKeyDown={event => {
    if (open && event.key === "Escape" && !event.defaultPrevented) {
      event.stopPropagation();
      button.current?.focus();
      setOpen(false);
    }
  }}>
    <h3><button type="button" ref={button} aria-expanded={open} aria-controls={id}
      onClick={() => {
        if (open && panel.current?.contains(document.activeElement)) button.current?.focus();
        setOpen(x => !x);
      }}>{title}
      <span aria-hidden="true">{open ? "Закрыть" : "Открыть"}</span>
    </button></h3>
    <div ref={panel} id={id} className="optic-panel" inert={!open}>
      <div ref={content} className="optic-copy">{children}</div>
    </div>
  </div>;
}
