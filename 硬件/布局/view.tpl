<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline' 'wasm-unsafe-eval'">
<title>双键语音遥控器 · 竖握版</title>
<style>
:root{color-scheme:light dark;--bg:#f6f6f2;--paper:#fff;--ink:#172d32;--sub:#496365;--hair:#cfdcd9;--surface:#e8efee;--hi:#006d65;--choice:#fff;--ac:#2d6d9b;--bc:#a54c20;--shadow:#22464214}
@media(prefers-color-scheme:dark){:root{--bg:#10191c;--paper:#172327;--ink:#ecf5f3;--sub:#b3c6cc;--hair:#344d57;--surface:#203237;--hi:#8ae1ce;--choice:#0d231f;--ac:#94ccf2;--bc:#ffc699;--shadow:#0001}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}
main{width:min(1110px,100% - 40px);margin:0 auto;padding:25px 0}
h1,h2,p{margin:0}h1{font-size:clamp(22px,3.1vw,31px);letter-spacing:.02em}h2{font-size:19px}
p,small,.small{color:var(--sub)}small,.small{font-size:14px}
header,nav,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{margin:0 0 16px}
label{display:flex;align-items:center;gap:8px;font-size:14px}
label input{width:16px;height:16px;accent-color:var(--hi)}
nav{justify-content:flex-start;gap:6px}
button{font:inherit;font-size:14px;padding:7px 13px;border:1px solid var(--hair);border-radius:9px;background:transparent;color:var(--ink)}
nav button[aria-pressed=true]{background:var(--hi);border-color:var(--hi);color:var(--choice)}
a{color:var(--hi);text-underline-offset:4px}strong{font-weight:600}
.grid{display:grid;grid-template-columns:minmax(300px,.78fr) minmax(450px,1.22fr);gap:16px}
section{background:var(--paper);border:1px solid var(--hair);padding:20px;border-radius:20px;min-width:0;box-shadow:0 5px 20px var(--shadow)}
#grip-space{min-height:402px;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:5px;margin:8px auto}
#grip{position:relative;width:188px;aspect-ratio:38/65;border-radius:46.05% 46.05% 30.26% 30.26% / 26.92% 26.92% 17.69% 17.69%;background:linear-gradient(110deg,#e9f0ef 5%,#dce4e3 50%,#cbd6d5);box-shadow:inset 3px 3px 6px #fff9,inset -2px -3px 4px #43545c52,0 5px 0 #44575a,0 13px 20px #17313d24;user-select:none;margin:4px 0 10px}
.slot{position:absolute;left:50%;transform:translateX(-50%);border-radius:99px;background:#394d51}
#mic-mark{width:11px;height:5px;top:1px}
#plug-mark{width:46px;height:6px;bottom:-4px;border:1px solid #a1b5b9;background:#16262d}
.key{position:absolute;left:50%;transform:translate(-50%,-50%);padding:0;border:0;aspect-ratio:1;border-radius:50%;background:var(--key);color:#fff;font-size:23px;font-weight:600;box-shadow:0 0 0 2px #32485160,0 3px 0 #28414b,0 7px 9px #35454835,inset 0 2px 3px #ffffff42;touch-action:none;user-select:none;-webkit-user-select:none}
.key[data-down=true]{transform:translate(-50%,calc(-50% + 3px));box-shadow:0 0 0 2px #354648,inset 0 3px 4px #122e4450}
.key[data-live=true]{outline:4px solid #098475;outline-offset:6px}
#A{top:33.076923%;width:34.210526%;--key:#266c9a}
#B{top:62.307692%;width:30.263158%;--key:#b15f30}
#status-wrap{background:var(--surface);padding:12px 14px;border-radius:12px;min-height:82px}
#status{display:block;font-size:16px}#mock{font-size:14px;margin-top:4px;color:var(--sub);overflow-wrap:anywhere}
#mode{font-size:14px;color:var(--hi)}
#trial{font-size:14px;margin-top:10px}
canvas{display:block;width:100%;height:clamp(365px,42vw,424px);margin:14px 0 12px;background:var(--surface);border-radius:14px;touch-action:none;cursor:grab}
canvas:active{cursor:grabbing}
#space{width:clamp(94px,14vw,230px);accent-color:var(--hi)}
.legend{display:flex;gap:6px 15px;flex-wrap:wrap;font-size:14px;padding-top:15px}
.legend span:before{content:"";display:inline-block;background:var(--c);width:12px;height:12px;margin-right:7px;border-radius:4px}
.notes{display:grid;grid-template-columns:repeat(2,1fr);gap:20px;margin:17px 1px}
.notes h2{margin-bottom:4px}.notes h2:first-letter{font-weight:700}.notes div:first-child h2{color:var(--ac)}.notes div:last-child h2{color:var(--bc)}
footer{border-top:1px solid var(--hair);padding-top:14px}
@media(max-width:875px){.grid{grid-template-columns:1fr}main{width:min(620px,100% - 26px);padding:14px 0}section{padding:15px}header,.row{gap:6px}.notes{grid-template-columns:1fr;gap:10px}#grip{width:162px}#grip-space{min-height:335px}canvas{height:385px}button{padding:8px 10px}}
@media(max-width:415px){.key{font-size:19px}nav{gap:5px}button{padding:7px 9px}#grip-space{min-height:340px}section{padding:12px}#trial{font-size:13px}.row{row-gap:10px}}
</style>
</head>
<body><main>
<header><div><h1>双键语音遥控器</h1><p>竖握版 · 上端拾音，下端充电与升级</p></div><strong>65 × 38 × 20 mm</strong></header>
<div class="grid">
<section aria-label="按键模拟">
<div class="row"><h2>试按 A / B</h2><span id="mode">Skydive 未开</span></div>
<div id="grip-space">
<small>麦克风</small>
<div id="grip"><i id="mic-mark" class="slot"></i>
<button type="button" class="key" aria-label="A 听写或对话" id="A">A</button>
<button type="button" class="key" aria-label="B Skydive" id="B">B</button>
<i id="plug-mark" class="slot"></i></div>
<small>USB-C</small></div>
<div id="status-wrap" aria-live="polite"><strong id="status">正在加载按键逻辑…</strong><div id="mock">仅模拟，不开麦、不输入、不发送。</div></div>
<div class="row" id="trial"><label><input type="checkbox" id="chat">ChatGPT 已接通</label><button id="clear">重置演示</button></div>
</section>
<section aria-label="可旋转三维模型">
<div class="row"><h2>内部装配</h2><nav aria-label="视角"><button id="iso" aria-pressed="true">拆开看</button><button id="top" aria-pressed="false">合盖</button><button id="side" aria-pressed="false">侧视</button><button id="rear" aria-pressed="false">背面</button></nav></div>
<canvas aria-label="手持端三维占位模型，可拖动旋转或用按钮切换视角"></canvas>
<div class="row"><label>分层<input type="range" id="space" min="0" max="100" value="36"><output id="percent">36%</output></label>
<label><input id="keys" type="checkbox" checked>支架和按键</label>
<label><input id="shell" type="checkbox">外壳</label></div>
<div class="legend"><span style="--c:#347fa8">A · 听写和对话</span><span style="--c:#db8654">B · Skydive</span><span style="--c:#abbcc8">电池</span><span style="--c:#869e9e">支架</span><span style="--c:#1a615c">圆形麦板</span><span style="--c:#195e50">S3 主板</span></div>
<p class="small" style="margin-top:10px">拖动可旋转。滑到 0% 查看实际排位。两键在同一条中心线上，中心间距 19 mm。</p>
</section></div>
<div class="notes">
<div><h2>A　上键</h2><p>按住说，松开出字。出字后再单击发送。双击连续收音，再双击结束。已接通语音时直接说话。</p></div>
<div><h2>B　下键</h2><p>三击开，再三击关。按住说，松开停。双击连续收音，再双击结束。B 优先，打断后 A 不会自行恢复。</p></div>
</div>
<footer><p class="small">可以用鼠标、触屏或键盘 A / B 试按。连击每下要短于 0.2 秒，间隔不超过 0.3 秒。演示中的文字是示例，和真实应用没有连接。</p>
<p class="small">模型为装配占位。未定紧固件、走线和工艺公差，暂不用于直接打印外壳。接收器单独插电脑。</p>
<div class="row" style="margin-top:10px"><span><a href="../接线图.svg">接线图</a>　<a href="PTT60-layout.step" download>STEP 模型</a></span><a href="按键试握_原大.svg">1∶1 按键试握纸样</a></div></footer></main>
<script>
const shapes=/*SCENE*/;
const $=id=>document.getElementById(id), c=document.querySelector('canvas');
const gl=c.getContext('webgl',{antialias:true,alpha:true}),ctx=gl?null:c.getContext('2d');
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],minus=(a,b)=>a.map((v,i)=>v-b[i]),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>a.map(v=>v/Math.hypot(...a));
let yaw=1.06,elev=.69,drag=null;
const tris=[];
for(const [n,color,layer,verts,faces] of shapes){
 const base=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255);
 for (const [a,b,d] of faces){
  const v=[verts[a],verts[b],verts[d]],q=cross(minus(v[1],v[0]),minus(v[2],v[0]));
  if(Math.hypot(...q)<1e-8)continue;
  const normal=unit(q),shine=.66+.32*Math.max(0,dot(normal,unit([-.6,-.55,1.0])))+.14*normal[2];
  const col=base.map(k=>Math.min(1,k*shine+.06));
  tris.push([layer,v,col,normal]);
 }
}
if(gl){
 const prog=gl.createProgram();
 for(const [kind,source] of [[gl.VERTEX_SHADER,'attribute vec3 p;attribute vec3 rgb;varying lowp vec3 shade;void main(){gl_Position=vec4(p,1.0);shade=rgb;}'],[gl.FRAGMENT_SHADER,'varying lowp vec3 shade;void main(){gl_FragColor=vec4(shade,1.0);}']]){
 const s=gl.createShader(kind);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));gl.attachShader(prog,s)}
 gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));
 gl.useProgram(prog);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
 for(const [n,f] of [['p',0],['rgb',12]]){let loc=gl.getAttribLocation(prog,n);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,3,gl.FLOAT,false,24,f)}
 gl.enable(gl.DEPTH_TEST);gl.clearColor(0,0,0,0);
}
function draw(){
 const d=Math.min(2,window.devicePixelRatio||1),w=Math.round(c.clientWidth*d),h=Math.round(c.clientHeight*d);
 if(w!==c.width||h!==c.height){c.width=w;c.height=h}
 const show=$('keys').checked,cover=$('shell').checked,space=Number($('space').value)*.11;
 $('percent').textContent=$('space').value+'%';
 const a=Math.cos(yaw),b=Math.sin(yaw),q=Math.sin(elev),r=Math.cos(elev);
 const right=[a,b,0],up=[-b*q,a*q,r],eye=[b*r,-a*r,q];
 const center=[32.5,19,show?10+space:9];
 const project=(v,z)=>{const p=minus(v,center);p[2]+=z;return [dot(p,right),dot(p,up),dot(p,eye)]};
 let boundX=0,boundY=0;
 const faces=[];
 for(const [layer,v,col,normal] of tris){
  if((layer===1||layer===2)&&!show)continue;
  if((layer===3||layer===-1)&&!cover)continue;
  if(!gl&&dot(normal,eye)<0)continue;
  const ps=v.map(p=>project(p,space*layer));
  for(const [x,y] of ps){boundX=Math.max(boundX,Math.abs(x));boundY=Math.max(boundY,Math.abs(y))}
  faces.push([ps,col,(ps[0][2]+ps[1][2]+ps[2][2])/3]);
 }
 const scale=Math.min(w*.44/boundX,h*.43/boundY);
 if(gl){
  gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const data=new Float32Array(faces.length*18);let j=0;
  for(const [ps,col] of faces)for(const [x,y,z] of ps){data[j++]=2*x*scale/w;data[j++]=2*y*scale/h;data[j++]=-z/90;data.set(col,j);j+=3}
  gl.bufferData(gl.ARRAY_BUFFER,data,gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,faces.length*3);
 }else{
  const buf=ctx.createImageData(w,h),pixels=buf.data,depth=new Float32Array(w*h).fill(-Infinity);
  for(const [ps,col] of faces){
   const [[x1,y1,z1],[x2,y2,z2],[x3,y3,z3]]=ps.map(([x,y,z])=>[w/2+x*scale,h/2-y*scale,z]);
   const den=(y2-y3)*(x1-x3)+(x3-x2)*(y1-y3);
   if(Math.abs(den)<1e-8) continue;
   const left=Math.max(0,Math.floor(Math.min(x1,x2,x3))), right=Math.min(w-1,Math.ceil(Math.max(x1,x2,x3)));
   const top=Math.max(0,Math.floor(Math.min(y1,y2,y3))),bottom=Math.min(h-1,Math.ceil(Math.max(y1,y2,y3)));
   const [red,green,blue]=col.map(v=>Math.round(v*255));
   for(let y=top;y<=bottom;y++)for(let x=left;x<=right;x++){
    const a=((y2-y3)*(x+.5-x3)+(x3-x2)*(y+.5-y3))/den;
    if(a<0 || a>1)continue;
    const b=((y3-y1)*(x+.5-x3)+(x1-x3)*(y+.5-y3))/den;
    if(b<0 || a+b>1)continue;
    const ix=y*w+x,z=a*z1+b*z2+(1-a-b)*z3;
    if(z<=depth[ix])continue;
    depth[ix]=z;const k=ix*4;pixels[k]=red;pixels[k+1]=green;pixels[k+2]=blue;pixels[k+3]=255;
   }
  }
  ctx.putImageData(buf,0,0);
 }
}
function active(id){for(const b of document.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.id===id))}
for(const [id,az,el,shell,space] of [['iso',1.06,.69,false,36],['top',Math.PI/2,1.24,true,0],['side',0,.06,false,0],['rear',1.45,-1.10,false,12]]){
  $(id).onclick=()=>{yaw=az;elev=el;$('shell').checked=shell;$('space').value=space;$('keys').checked=true;active(id);draw()}
}
c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,yaw,elev]};
c.onpointermove=e=>{if(!drag)return;yaw=drag[2]+(e.clientX-drag[0])*.01;elev=Math.max(-1.5,Math.min(1.57,drag[3]+(e.clientY-drag[1])*.01));active('');draw()};
c.onpointercancel=c.onpointerup=c.onlostpointercapture=()=>drag=null;
$('space').oninput=$('keys').onchange=$('shell').onchange=()=>{active('');draw()};
new ResizeObserver(draw).observe(c);draw();

// Handheld gesture recognizer compiled from the same C header as the firmware.
(function(){
 const status=$('status'),note=$('mock'),a=$('A'),b=$('B');
 let core,live=0,on=false,ready=false,pressed=[false,false],since=0,voice=false,lastBits=-1,lastPending=0;
 let activePointers=new Map(),keysDown=new Set(),downAt=[0,0],clockMs=0,waitRelease=false;
 const say=(s,t)=>{status.textContent=s;note.textContent=t};
 const paint=()=>{a.dataset.live=String(live===1);b.dataset.live=String(live===2);$('mode').textContent=on?'Skydive 已开':'Skydive 未开'};
 const clear=()=>{core.reset();on=ready=voice=waitRelease=false;lastBits=-1;live=lastPending=0;activePointers.clear();keysDown.clear();pressed=[false,false];a.dataset.down=b.dataset.down='false';paint();say('按住 A 试说一句','仅模拟，不开麦、不输入、不发送。')};
 function pulse(when=performance.now()){
  if(!core)return;
  if(waitRelease){if(!pressed.some(Boolean))waitRelease=false;return}
  const ms=clockMs=Math.max(clockMs,Math.floor(when));
  const x=core.tick(+pressed[0],+pressed[1],ms);
  const touch=(x>>12)&3,start=(x>>3)&3,stop=(x>>5)&3,drop=x&128,act=(x>>8)&15,count=(x>>14)&3;
  const latch=!!(x&4),key=x&3;
  if(key===2 && !on && !start && ms-since>1800){
   core.reset();waitRelease=pressed.some(Boolean);live=lastPending=0;paint();say('B 未接通，已停采','三击 B，模拟打开 Skydive。');return;
  }
  if(x===lastBits&&!touch&&!stop&&!act&&!start)return;
  lastBits=x;
  if(touch===2)ready=false;
  if(stop){
   if(drop){ready=false;say('本句已取消','B 抢占或按住超时，A 不会自动恢复。')}
   else if(stop===1&&!voice){ready=true;say('已模拟出字 · 再单击 A 发送','今天下午三点开会。')}
   else {ready=false;say(stop===1?'A 已停止收音':'B 已停止收音','没有继续向应用传送声音。')}
  }
  if(start){
   ready=false;since=ms;voice=$('chat').checked;
   let route=start===1?(voice?'ChatGPT 语音':'光标听写'):(on?'Skydive':'B 还没有接通');
   say((start===1?'A':'B')+(latch?' · 连续收音':' · 按住收音'),route+(latch?'，再双击停止。':'，松手停止。'));
  }
  if(act===6){
   if(ready&&!$('chat').checked)say('已模拟发送','同一句只发一次。');
   else say('没有可发送的听写','先按住 A 说话，等松开出字。');
   ready=false;
  }
  if(act===7){on=!on;ready=false;say(on?'已模拟开启 Skydive':'已模拟关闭 Skydive',on?'可以按住 B 或双击 B 说话。':'B 已停采。')}
  if(!start&&!stop&&!act&&!key && count===2 && lastPending===1)say('正在判断第 3 下','不再按键就开始连续收音。');
  live=key;lastPending=count;paint();
 }
 function sync(){
  const held=[...activePointers.values()],next=[0,1].map(i=>keysDown.has(i)||held.includes(i));
  // Browsers can report an entire tap in a single frame. Map this to a
  // 32 ms key contact for the simulator. The physical firmware is unchanged.
  let at=Math.max(clockMs,Math.floor(performance.now()));
  for(let i=0;i<2;i++)if(pressed[i]&&!next[i])at=Math.max(at,downAt[i]+32);
  if(pressed.some((down,i)=>down&&!next[i]))pulse(at);
  for(let i=0;i<2;i++){
   if(!pressed[i]&&next[i])downAt[i]=at;
   pressed[i]=next[i];
   (i?b:a).dataset.down=String(pressed[i]);
  }
  pulse(at);
 }
 try{
  const src=Uint8Array.from(atob('WASM_PAYLOAD'),k=>k.charCodeAt(0));
  core=new WebAssembly.Instance(new WebAssembly.Module(src),{}).exports;
  clear();
 }catch(err){say('浏览器未启用 WebAssembly','仍可查看右侧三维模型。');console.error(err);return}
 for(const [id,btn] of [[0,a],[1,b]]){
  btn.onpointerdown=e=>{if(e.button!==0)return;e.preventDefault();btn.setPointerCapture(e.pointerId);activePointers.set(e.pointerId,id);sync()};
  btn.onpointerup=btn.onpointercancel=btn.onlostpointercapture=e=>{activePointers.delete(e.pointerId);sync()};
  btn.oncontextmenu=e=>e.preventDefault();
  btn.onkeydown=e=>{if(['Space','Enter'].includes(e.code)){e.preventDefault();if(!e.repeat){keysDown.add(id);sync()}}};
  btn.onkeyup=e=>{if(['Space','Enter'].includes(e.code)){e.preventDefault();keysDown.delete(id);sync()}};
 }
 for(const name of ['keydown','keyup'])window.addEventListener(name,e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.repeat||!['KeyA','KeyB'].includes(e.code))return;
  e.preventDefault();const i=e.code==='KeyA'?0:1;if(name==='keydown')keysDown.add(i);else keysDown.delete(i);sync();
 });
 window.addEventListener('blur',()=>{clear();say('演示已暂停','回到本页后可继续试按。')});
 $('clear').onclick=()=>{$('chat').checked=false;clear()};
 $('chat').onchange=()=>{ready=false;if(live===1){clear();say('已切换输入通道','当前收音已取消，请重新按 A。')}};
 setInterval(pulse,6);
})();
</script></body></html>
