import React, { useEffect, useState } from "react";
import { AbsoluteFill, Easing, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

// Every picture is a function of the frame alone. Add a template by adding a component to `templates`.
const ARABIC = /[\u0620-\u064a]/;
const num = (v) => Math.round(v).toLocaleString("en-US").replace(/,/g, " ");
const hold = { extrapolateLeft: "clamp", extrapolateRight: "clamp" };
const useTime = () => {
  const frame = useCurrentFrame(), { fps } = useVideoConfig();
  return {
    t: frame / fps,
    pop: (start) => spring({ frame: frame - start * fps, fps, config: { damping: 13, stiffness: 170, mass: 0.7 } }),
    rise: (start, len = 0.45) => interpolate(frame / fps, [start, start + len], [0, 1], { ...hold, easing: Easing.out(Easing.cubic) }),
  };
};
const Label = ({ d, opacity }) => d.label ? (
  <div dir="auto" style={{ fontSize: 60, lineHeight: 1.4, color: d.colors.text, opacity, textShadow: "0 4px 16px rgba(0,0,0,.5)" }}>{d.label}</div>) : null;

const Kinetic = ({ d }) => {                      // words land one after another; one is highlighted
  const { t, pop } = useTime(), words = d.text.split(/\s+/), hot = (d.highlight || "").split(/\s+/);
  const step = Math.min(0.28, (d.duration * 0.5) / words.length);
  return (
    <div dir={ARABIC.test(d.text) ? "rtl" : "ltr"}>
      {words.map((w, i) => {
        const p = pop(i * step), on = hot.includes(w);
        return (
          <React.Fragment key={i}>
            <span dir="auto" style={{
              display: "inline-block", fontSize: 128, lineHeight: 1.3, padding: "0 .14em", margin: "0 .04em", borderRadius: ".2em",
              color: on ? d.colors.on_accent : d.colors.text, background: on ? d.colors.accent : "none",
              textShadow: on ? "none" : "0 6px 24px rgba(0,0,0,.45)",
              opacity: interpolate(t, [i * step, i * step + 0.12], [0, 1], hold),
              transform: `translateY(${70 * (1 - p)}px) scale(${0.7 + 0.3 * p})`,
            }}>{w}</span>{" "}
          </React.Fragment>);
      })}
    </div>);
};

const Counter = ({ d }) => {                      // a number counts to its final value
  const { t, pop, rise } = useTime();
  const p = rise(0.25, Math.min(1.4, d.duration * 0.5));
  return (
    <>
      <Label d={d} opacity={rise(0)} />
      <div dir={ARABIC.test(d.suffix || "") ? "rtl" : "ltr"} style={{
        display: "inline-block", fontSize: 170, lineHeight: 1.25, padding: ".08em .3em 0", borderRadius: ".2em", whiteSpace: "nowrap",
        fontVariantNumeric: "tabular-nums", background: d.colors.accent, color: d.colors.on_accent,
        opacity: interpolate(t, [0.1, 0.25], [0, 1], hold), transform: `scale(${0.6 + 0.4 * pop(0.1)})`,
      }}><bdi>{num(d.from + (d.value - d.from) * p)}</bdi> <bdi>{d.suffix}</bdi></div>
    </>);
};

const Chart = ({ d }) => {                        // bars grow; the largest takes the accent colour
  const { rise } = useTime(), max = Math.max(...d.bars.map((b) => b.value), 1), o = rise(0, 0.3);
  const dir = d.bars.some((b) => ARABIC.test(b.label)) ? "rtl" : "ltr", col = { flex: 1, maxWidth: 190, color: d.colors.text };
  return (
    <>
      <Label d={d} opacity={o} />
      <div dir={dir} style={{ display: "flex", alignItems: "flex-end", justifyContent: "center", gap: 36, height: 620, marginTop: 30,
        padding: "40px 40px 0", borderRadius: 40, background: d.colors.surface, opacity: o }}>
        {d.bars.map((b, i) => {
          const p = rise(0.25 + i * 0.12, 0.8);
          return (
            <div key={i} style={{ ...col, fontSize: 46 }}>{num(b.value * p)}
              <div style={{ height: (490 * b.value * p) / max, marginTop: 8, borderRadius: "20px 20px 0 0",
                background: b.value === max ? d.colors.accent : d.colors.text }} />
            </div>);
        })}
      </div>
      <div dir={dir} style={{ display: "flex", justifyContent: "center", gap: 36, padding: "14px 40px 0", opacity: o }}>
        {d.bars.map((b, i) => <div key={i} dir="auto" style={{ ...col, fontSize: 42 }}>{b.label}</div>)}
      </div>
    </>);
};

const templates = { kinetic: Kinetic, counter: Counter, chart: Chart };

export const Motion = (d) => {
  const [handle] = useState(() => delayRender("font"));
  useEffect(() => {
    const f = new FontFace("Reel", `url(${staticFile("fonts/Tajawal-ExtraBold.ttf")})`);
    f.load().then(() => { document.fonts.add(f); continueRender(handle); });
  }, [handle]);
  const { t } = useTime(), Template = templates[d.template];
  return (
    <AbsoluteFill style={{ background: d.transparent ? "transparent" : d.colors.background, fontFamily: "Reel" }}>
      <div style={{ position: "absolute", left: 90, right: 90, top: `${d.y * 100}%`, transform: "translateY(-50%)", textAlign: "center",
        opacity: d.transparent ? interpolate(t, [d.duration - 0.25, d.duration], [1, 0], hold) : 1 }}>
        <Template d={d} />
      </div>
    </AbsoluteFill>);
};
