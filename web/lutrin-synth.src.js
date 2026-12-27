/* lutrin-synth: plays any .ltm instrument model (WASM engine inside). No dependencies.
 *   const s = await LutrinSynth.load(audioCtx.sampleRate)
 *   s.addModel('cello', arrayBuffer);  s.channel(0, {instrument:'cello'})
 *   s.render([{t:0,dur:.5,midi:50,dyn:.8}])                      -> {left,right}   (offline)
 *   const p = new LutrinSynth.Player(audioCtx, s); p.load(LutrinABC.parse(text)); p.play()   (live) */
const LutrinSynth=(()=>{
const WASM="@@WASM@@", BLOCK=128, GLOBAL={room:0,a4:1,gain:2}, CH={gain:1,pan:2,vibrato:3,noise:4,cents:5};
let mod; const bytes=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0));
async function load(sampleRate=44100){
  mod??=await WebAssembly.compile(bytes(WASM)); const e=(await WebAssembly.instantiate(mod)).exports, ins={}; e.ltr_init(sampleRate);
  return {
    sampleRate, instruments:ins, get time(){return e.ltr_time()}, clear(){e.ltr_clear()}, set(k,x){e.ltr_set(GLOBAL[k],x)},
    /* data: ArrayBuffer, Uint8Array or base64 text of a .ltm file */
    addModel(name,data){ if(name in ins)return ins[name]; const u=typeof data=='string'?bytes(data):new Uint8Array(data), p=e.ltr_alloc(u.length); if(!p)throw Error('Model memory is full'); new Uint8Array(e.memory.buffer).set(u,p); const i=e.ltr_load(p,u.length); if(i<0)throw Error(name+' is not a Lutrin model'); return ins[name]={id:i,low:e.ltr_low(i),high:e.ltr_high(i)}; },
    channel(c,o){ if(o.instrument){ if(!ins[o.instrument])throw Error(o.instrument+' is not loaded'); e.ltr_channel(c,0,ins[o.instrument].id); } for(const k in CH)if(k in o)e.ltr_channel(c,CH[k],o[k]); },
    add(n){ e.ltr_add(n.t,n.dur,n.midi,n.dyn??.8,(n.slur?1:0)|(n.stacc?2:0)|(n.accent?4:0),n.ch||0); },
    /* fill two equal Float32Arrays (length a multiple of 128); false once everything has rung out */
    fill(L,R){ let on=0; for(let i=0;i<L.length;i+=BLOCK){ on=e.ltr_render(); L.set(new Float32Array(e.memory.buffer,e.ltr_left(),BLOCK),i); R.set(new Float32Array(e.memory.buffer,e.ltr_right(),BLOCK),i); } return !!on; },
    render(notes){ e.ltr_clear(); notes.forEach(this.add); const l=[],r=[]; let on=true; while(on){ const a=new Float32Array(4096),b=new Float32Array(4096); on=this.fill(a,b); l.push(a); r.push(b); }
      const cat=x=>{const o=new Float32Array(x.length*4096); x.forEach((a,i)=>o.set(a,i*4096)); return o}; return {left:cat(l),right:cat(r)}; } };
}
/* whole octaves to move a tune so it fits an instrument, near the middle of its range, preferring the written octave */
function fitOctave(notes,{low,high}){ const mean=notes.reduce((a,n)=>a+n.midi,0)/notes.length; let best=[1e9,0]; for(let o=-4;o<=3;o++){ let c=Math.abs(mean+12*o-(low+high)/2)+6*Math.abs(o); for(const n of notes){const m=n.midi+12*o; c+=(m<low?low-m:m>high?m-high:0)*2} if(c<best[0])best=[c,o]; } return best[1]; }
class Player{
  constructor(ctx,synth){ Object.assign(this,{ctx,v:synth,bpm:100,swing:0,click:0,countIn:false,loop:null,score:null,octave:0,accompany:false,playing:false,onend:null,src:new Set}); this.out=ctx.createGain(); this.out.connect(ctx.destination); }
  load(score){ this.stop(); this.score=score; }
  /* beats are quarter notes. swing 0..1 delays the off-beat eighth towards a triplet */
  warp(b){ const q=Math.floor(b+1e-6),f=b-q,m=.5+this.swing/6; return q+(f<.5?f*2*m:m+(f-.5)*2*(1-m)); }
  play(from=0){
    this.stop(); const s=this.score; if(!s?.notes.length)return; const inl=n=>n.bar>=this.loop[0]&&n.bar<=this.loop[1];
    let list=this.loop?s.written.filter(inl):s.notes.slice(); if(!list.length)return; if(this.accompany)list=list.concat((this.loop?s.backingWritten.filter(inl):s.backing)).sort((a,b)=>a.beat-b.beat||(a.ch||0)-(b.ch||0));
    const b0=this.loop?s.bars[this.loop[0]].start:from, b1=this.loop?s.bars[this.loop[1]].start+s.bars[this.loop[1]].len:s.length, spb=60/this.bpm;
    this.lead=this.countIn?s.barLen:0; this.list=list.filter(n=>n.beat>=b0-1e-6); this.b0=b0; this.span=b1-b0; this.pass=0; this.spb=spb;
    this.v.clear(); this.map=[]; this.t0=this.ctx.currentTime+.12; this.next=this.t0; this.clicked=-1; this.playing=true; this.queue(); this.tick(); this.timer=setInterval(()=>this.tick(),60); }
  time(b){ return (this.lead+this.pass*this.span+this.warp(b)-this.warp(this.b0))*this.spb; }
  queue(){ let lb=-1,j=0; for(const n of this.list){ if(n.beat!==lb){lb=n.beat;j=Math.random()*.005} const t=this.time(n.beat)+j, e=this.time(n.beat+n.dur), on=n.ch?0:(n.pos%2<.01)?.08:(n.pos%1<.01)?.03:-.03;
      this.v.add({t,dur:e-t,midi:n.midi+(n.ch?0:12*this.octave),dyn:Math.min(1,Math.max(0,n.dyn+on)),slur:n.slur,stacc:n.stacc,accent:n.accent,ch:n.ch}); if(!n.ch)this.map.push([this.time(n.beat),n]); } this.pass++; }
  tick(){ if(!this.playing)return; const N=BLOCK*48,sr=this.v.sampleRate,c=this.ctx;
    while(this.next<c.currentTime+.45){
      if(this.loop&&this.v.time>(this.lead+this.pass*this.span)*this.spb-1.2)this.queue();
      const b=c.createBuffer(2,N,sr), on=this.v.fill(b.getChannelData(0),b.getChannelData(1)), s=c.createBufferSource(); s.buffer=b; s.connect(this.out); if(this.next<c.currentTime){const d=c.currentTime+.03-this.next;this.next+=d;this.t0+=d;} s.start(this.next); this.src.add(s); s.onended=()=>this.src.delete(s);
      this.next+=N/sr; if(!on){ this.playing=false; clearInterval(this.timer); this.endT=setTimeout(()=>this.onend?.(),(this.next-c.currentTime)*1000); return; } }
    for(;;){ const step=this.click||1,k=this.clicked+1,t=this.t0+k*step*this.spb; if(!(this.click>0||this.lead)||t>c.currentTime+.4)break; this.clicked=k; if(!this.click&&k*step>=this.lead-.01)break; if(!this.loop&&k*step>this.lead+this.span)break; this.tock(t,Math.abs((k*step)%this.score.barLen)<.01); } }
  tock(t,hi){ const c=this.ctx,o=c.createOscillator(),g=c.createGain(); o.frequency.value=hi?1900:1300; g.gain.setValueAtTime(.16,t); g.gain.exponentialRampToValueAtTime(.0005,t+.045); o.connect(g).connect(this.out); o.start(t); o.stop(t+.05); this.src.add(o); o.onended=()=>this.src.delete(o); }
  stop(){ this.playing=false; clearInterval(this.timer); clearTimeout(this.endT); for(const s of this.src){try{s.stop()}catch{}} this.src.clear(); }
  /* note sounding now, for the score cursor */
  current(){ if(!this.map)return null; const t=this.ctx.currentTime-(this.ctx.outputLatency||0)-this.t0; let r=null; for(let i=this.map.length-1;i>=0;i--)if(this.map[i][0]<=t){r=this.map[i][1];break;} return r; }
}
return {load,Player,fitOctave};
})();
