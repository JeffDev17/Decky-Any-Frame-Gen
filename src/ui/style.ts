// Colours and sizes from the approved mock, for Steam's 854 x 534 screen. Doubled class names win over Steam's own.
// Button colours are !important: Steam paints a button grey after a touch and leaves it so until something else is touched.
export const css = `
.afg{color:#eef7f1;font-size:13px;line-height:1.3}
.afg *{box-sizing:border-box}
.afg h1,.afg h2{margin:0;line-height:1.15}.afg h1{font-size:20px}.afg h2{font-size:15px}
.afg .afg-dim{color:#a3b8ac;font-size:12px}
.afg .afg-beta{display:inline-block;margin-left:4px;padding:0 7px;border-radius:9px;background:#4a350f;color:#ffd58a;font-size:11px;font-weight:700;line-height:17px;vertical-align:1px}
.afg .afg-steps{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:4px}
.afg .afg-card{background:linear-gradient(150deg,#15251d,#101c16);border:1px solid #274034;border-radius:10px;padding:10px 12px}
.afg .afg-col{display:flex;flex-direction:column;gap:8px}
.afg .afg-line{display:flex;align-items:center;gap:8px}.afg .afg-grow{flex:1;min-width:0}
.afg .afg-row{display:flex;gap:8px;align-items:flex-start}.afg .afg-row svg{margin-top:1px}
.afg .afg-cut{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.afg .afg-btn.afg-btn{display:flex;align-items:center;justify-content:center;gap:7px;width:100%;min-width:0;height:auto;min-height:38px;margin:0;
  padding:6px 12px;border:1px solid #37805a;border-radius:9px;background:linear-gradient(135deg,#123424,#1a5236)!important;color:#eafff2!important;
  font-size:13px;font-weight:700;line-height:1.2;text-align:center;transition:none}
.afg .afg-btn.afg-go.afg-go{background:linear-gradient(135deg,#7af0a6,#35bd6d)!important;border-color:#a4f7c3!important;color:#04200f!important}
.afg .afg-btn.afg-card.afg-card{background:linear-gradient(150deg,#15251d,#101c16)!important;border-color:#274034!important;justify-content:flex-start;text-align:left;padding:6px 10px;font-weight:500}
.afg .afg-btn.afg-seg.afg-seg{width:auto;min-height:32px;padding:4px 10px;background:#14231b!important;border-color:#2f4b3d!important;color:#dcebe2!important}
.afg .afg-btn.afg-seg.afg-on{background:linear-gradient(135deg,#7af0a6,#35bd6d)!important;border-color:#a4f7c3!important;color:#04200f!important}
.afg .afg-btn.afg-card.afg-on{background:linear-gradient(135deg,#143f29,#1b5a39)!important;border-color:#5be08f!important}
.afg .afg-btn.afg-btn:disabled,.afg .afg-btn.afg-btn.Disabled{background:#17211c!important;border-color:#2a3a32!important;color:#93a69b!important;opacity:1}
.afg .afg-btn.afg-square.afg-square{width:36px;flex:none;padding:0}
.afg .afg-btn.afg-fit.afg-fit{width:auto;flex:none}
.afg .afg-segs{display:flex;flex-wrap:wrap;gap:5px}
.afg .afg-tabs{position:relative;overflow:hidden;padding:3px;margin:-3px}
.afg .afg-ruler{position:absolute;visibility:hidden;display:flex;gap:4px;white-space:nowrap;pointer-events:none;left:0;right:0}
.afg .afg-ruler .afg-tab{flex:none;padding:0 10px;display:flex;gap:6px;border:1px solid;font-size:13px;font-weight:700}
.afg .afg-tablist{display:flex;gap:4px}
.afg .afg-btn.afg-seg.afg-tab{flex:1 1 auto;white-space:nowrap;padding:4px 8px;background:transparent!important;border-color:transparent!important;color:#a3b8ac!important}
.afg .afg-btn.afg-seg.afg-tab.afg-on{background:linear-gradient(180deg,transparent,#143424)!important;color:#7df0a8!important;box-shadow:inset 0 -3px 0 #5be08f;border-radius:9px 9px 0 0}
.afg .afg-big .afg-btn.afg-seg.afg-tab{flex:0 0 auto;padding:6px 13px;min-height:44px}
.afg .afg-plain .afg-btn.afg-seg.afg-tab{background:#14231b!important;border-color:#2f4b3d!important;color:#dcebe2!important;border-radius:9px;box-shadow:none}
.afg .afg-plain .afg-btn.afg-seg.afg-tab.afg-on{background:linear-gradient(135deg,#7af0a6,#35bd6d)!important;border-color:#a4f7c3!important;color:#04200f!important}
.afg .afg-tabicon{position:relative;display:flex}.afg [data-names=true] .afg-tabicon:has(i){margin-right:6px}.afg .afg-tabicon i{position:absolute;right:-9px;top:-5px;display:flex;border-radius:9px;background:#0a120e}
.afg .afg-art{position:relative;flex:none;border-radius:5px;overflow:hidden;display:flex;align-items:flex-end;padding:3px;font-size:10px;font-weight:800;color:#fff;text-shadow:0 0 3px #000}
.afg .afg-art img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.afg .afg-bar{height:7px;border-radius:4px;background:#24392f;margin-top:6px;overflow:hidden}
.afg .afg-bar i{display:block;height:100%;border-radius:4px;background:#5be08f}
.afg .afg-bar i.afg-idle{width:35%;animation:afg-idle 1.2s ease-in-out infinite alternate}
@keyframes afg-idle{to{margin-left:65%}}
@media (prefers-reduced-motion:reduce){.afg .afg-bar i.afg-idle{animation:none}}
.afg .afg-note{padding:8px 10px;border-radius:8px}.afg .afg-good{background:#12402a;color:#d6ffe4}.afg .afg-bad{background:#46320f;color:#ffdc9f}
.afg-panel{padding:0 12px 16px;display:flex;flex-direction:column;gap:10px}
.afg-full{position:absolute;inset:40px 0 40px 0;background:#0a120e;display:flex;flex-direction:column}
.afg-full .afg-head{display:flex;align-items:center;gap:8px;padding:0 16px;background:#060c09;border-bottom:1px solid #1d3026}
.afg-full .afg-body{flex:1;min-height:0;overflow-y:auto;padding:14px 20px 20px}
.afg .afg-key{padding:2px 7px;border-radius:5px;background:#22352b;font-weight:700;font-size:11px}
.afg .afg-gamegrid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) 230px;gap:14px;align-items:start}
.afg .afg-gamegrid.afg-one{grid-template-columns:minmax(0,1fr) 300px}
.afg .afg-toolgrid{display:grid;grid-template-columns:34px minmax(0,1fr) 210px 130px;gap:14px;align-items:center}
.afg .afg-setting{display:flex;gap:14px;align-items:center}.afg-panel .afg-setting{flex-direction:column;align-items:stretch;gap:8px}
.afg-full .afg-setting .afg-segs{justify-content:flex-end;max-width:60%}
/* Where the D-pad is. Steam takes outlines away, and its own sign is the white button that our fixed colours cover, so this is a shadow. It stays within the 3 px the tab row leaves. */
.afg .afg-btn:is(.gpfocus,:focus-visible):is(.afg-btn,#afg){border-color:#fff!important;box-shadow:0 0 0 2px #fff,inset 0 0 0 2px #06140d,0 0 12px 3px #7df0a8b0!important;position:relative;z-index:1}
.afg .afg-btn{scroll-margin-block:48px}
`;
