/* Small ABC parser for playback: keys and modes, accidentals, ties, slurs, broken rhythm, tuplets, chords, grace notes, repeats with endings.
 * returns {title,bpm,barLen,length,bars:[{start,len}],written:[note],notes:[note with repeats played out]}
 * plus backing/backingWritten: a boom-chuck piano part (channel 1) built from the "D" "A7" chord symbols, empty if there are none
 * note = {beat,dur,midi,dyn,slur,stacc,accent,bar,pos,char}   (beats are quarter notes) */
const LutrinABC=(()=>{
const SEMI={C:0,D:2,E:4,F:5,G:7,A:9,B:11}, SH='FCGDAEB', MODE={maj:0,ion:0,'':0,mix:-1,dor:-2,min:-3,m:-3,aeo:-3,phr:-4,loc:-5,lyd:1};
function key(s){ const m=/^\s*([A-G])([#b]?)\s*([A-Za-z]*)/.exec(s)||[0,'C','','']; let n='FCGDAEB'.indexOf(m[1])-1+(m[2]=='#'?7:m[2]=='b'?-7:0)+(MODE[m[3].toLowerCase()=='m'?'m':m[3].slice(0,3).toLowerCase()]??0);
  const k={}; for(let i=0;i<Math.abs(n)&&i<7;i++)k[n>0?SH[i]:SH[6-i]]=n>0?1:-1; return k; }
const frac=s=>{const[a,b]=s.split('/').map(Number);return a/(b||1)};
function len(s){ if(!s)return 1; const m=/^(\d*)(\/*)(\d*)$/.exec(s); return (m[1]?+m[1]:1)/(m[2]?(m[3]?+m[3]:2**m[2].length):1); }
function parse(text){
  let k={},M=[4,4],L=null,bpm=0,title='',bars=[],bar,acc,slur=0,pend=null,brk=1,tup=null,flags={},grace=[],inBody=false;
  const open=()=>{bar={notes:[],chords:[],len:0,rs:false,re:false,end:0};acc={}}; open();
  const unit=()=>4*(L??(M[0]/M[1]<.75?1/16:1/8));
  const close=()=>{ if(bar.len>0||bar.notes.length){bars.push(bar);const e=bar.end;open();bar.cont=e;} };
  const field=(c,v)=>{ v=v.replace(/%.*/,'').trim(); if(c=='T')title||=v; else if(c=='M')M=v=='C'?[4,4]:v=='C|'?[2,2]:/\d/.test(v)?v.split('/').map(Number):M; else if(c=='L')L=frac(v);
    else if(c=='Q'){const m=/(\d+)\/(\d+)\s*=\s*(\d+)/.exec(v);bpm=m?m[3]*4*m[1]/m[2]:(+v||0)} else if(c=='K'){k=key(v);inBody=true;} };
  const pitch=(a,l,o)=>{ let m=60+SEMI[l.toUpperCase()]+(l>='a'?12:0); for(const c of o)m+=c=="'"?12:-12; const id=l.toUpperCase()+m; if(a)acc[id]=a=='='?0:a[0]=='^'?a.length:-a.length; return m+(acc[id]??k[l.toUpperCase()]??0); };
  let off=0;
  for(const line of text.split('\n')){ const base=off; off+=line.length+1; const h=/^([A-Za-z]):(.*)/.exec(line); if(h){field(h[1],h[2]);continue} if(!inBody||/^\s*%/.test(line))continue;
    const re=/%.*|"[^"]*"|![^!]*!|\[([A-Za-z]):([^\]]*)\]|(:*\|[\]|]?:*|::|\|\]|\[\|)\s*(\[?[12](?![\d\/]))?|\[([12])(?!\d)|\{([^}]*)\}|\((\d)(?::(\d*))?(?::(\d*))?|\(|\)|([<>]+)|([_^=]*)([A-Ga-g])([,']*)([\d\/]*)(-?)|([zx])([\d\/]*)|\[((?:[_^=]*[A-Ga-g][,']*[\d\/]*-?)+)\]([\d\/]*)(-?)|[.~uvTHLM]/g; let m;
    while(m=re.exec(line)){ const c=m[0],at=base+m.index;
      if(m[1]){field(m[1],m[2]);continue}
      if(c[0]=='"'){ const h=/^"([A-G])([#b]?)(m(?!aj)|min|dim)?/.exec(c); if(h)bar.chords.push({at:bar.len,root:(SEMI[h[1]]+(h[2]=='#'?1:h[2]=='b'?11:0))%12,minor:!!h[3],dim:h[3]=='dim',sev:/7/.test(c)&&!/maj/.test(c)}); continue }
      if(m[3]!==undefined){ const b=m[3]; if(/^:/.test(b)){bar.re=true} const had=bar.len>0; close(); if(!had&&/^:/.test(b)&&bars.length)bars.at(-1).re=true; if(/:$/.test(b))bar.rs=true; if(m[4])bar.end=+m[4].replace('[',''); else if(bar.cont&&!/^:|\|[\]|]/.test(b))bar.end=bar.cont; continue }
      if(m[5]){bar.end=+m[5];continue}
      if(m[6]!==undefined){grace=[...m[6].matchAll(/([_^=]*)([A-Ga-g])([,']*)/g)].map(g=>pitch(g[1],g[2],g[3]));continue}
      if(m[7]){const p=+m[7];tup={r:(+m[8]||({2:3,3:2,4:3,6:2,8:3}[p]??2))/p,n:+m[9]||p};continue}
      if(c=='('){slur++;flags.open=true;continue} if(c==')'){slur=Math.max(0,slur-1);continue}
      if(m[10]){ if(pend){ const d=m[10].length,x=2-2**-d,y=2**-d,up=m[10][0]=='>'; const o=pend.u*(up?x:y)-pend.u; pend.set(o); brk=up?y:x; } continue }
      if(c=='.'){flags.stacc=true;continue} if(c=='L'){flags.accent=true;continue}
      const rest=m[16], chord=m[18]; if(!m[12]&&!rest&&!chord)continue;
      let u=len(m[14]||m[17]||m[19]||'')*unit()*brk; brk=1; if(tup){u*=tup.r;if(!--tup.n)tup=null}
      const B=bar,start=B.len,made=[]; if(!rest){ const ps=chord?[...chord.matchAll(/([_^=]*)([A-Ga-g])([,']*)([\d\/]*)(-?)/g)].map(q=>[pitch(q[1],q[2],q[3]),q[5]]):[[pitch(m[11],m[12],m[13]),m[15]]];
        let g=0; if(grace.length){ const d=Math.min(.09,u/(2*grace.length+1)); grace.forEach((p,i)=>B.notes.push({at:start+i*d,dur:d,midi:p,slur:i>0||(slur>0&&!flags.open),dyn:.72,char:at})); g=grace.length*d; }
        ps.forEach(([p,t],i)=>{const n={at:start+g,dur:u-g,midi:p,slur:g>0||(i==0&&slur>0&&!flags.open),dyn:.8,stacc:!!flags.stacc,accent:!!flags.accent,tie:!!(t||m[20]),char:at};B.notes.push(n);made.push(n)}); }
      B.len+=u; pend={u,set(d){made.forEach(n=>n.dur+=d);B.len+=d}}; grace=[]; flags={}; } }
  close(); const barLen=4*M[0]/M[1]; let b=0; for(const x of bars){x.start=b;b+=x.len}
  const flat=seq=>{ const out=[]; let t=0; for(const i of seq){ const x=bars[i],pick=Math.max(0,x.len<barLen-.01&&i==0?barLen-x.len:0);
      for(const n of x.notes){ const beat=t+n.at, q=out.findLast(o=>o.tie&&o.midi==n.midi&&Math.abs(o.beat+o.dur-beat)<.01); if(q){q.dur+=n.dur;q.tie=n.tie;continue} out.push({...n,beat,bar:i,pos:pick+n.at}); } t+=x.len; } return {out,t}; };
  const seq=[]; let s=0,pass=1; for(let i=0;i<bars.length&&seq.length<2000;i++){ const x=bars[i]; if(x.rs&&i!=s){s=i;pass=1} if(x.end&&x.end!=pass)continue; seq.push(i); if(x.re){ if(pass==1){pass=2;i=s-1}else{pass=1;s=i+1} } }
  /* piano: bass on the strong beats, chord on the others */
  const back=seq=>{ if(!bars.some(b=>b.chords.length))return []; const out=[],six=M[1]==8&&M[0]%3==0; let t=0,now=null;
    for(const i of seq){ const x=bars[i],full=x.len>=barLen-.01, hits=six?[...Array(M[0]/3).keys()].flatMap(j=>[[j*1.5,0,j],[j*1.5+1,1,j]]):barLen==3?[[0,0,0],[1,1,0],[2,1,0]]:[...Array(Math.round(barLen)).keys()].map(j=>[j,j%2,j>>1]);
      if(full)for(const [at,up,j] of hits){ for(const c of x.chords)if(c.at<=at+.01)now=c; if(!now)continue; const base={beat:t+at,bar:i,ch:1,pos:at};
        if(!up){ const f=j%2?(now.dim?6:7):0,b=36+(now.root+f)%12; const lo=b<40?b+12:b; out.push({...base,dur:.9,midi:lo-12<33?lo:lo-12,dyn:.55},{...base,dur:.9,midi:lo-12<33?lo+12:lo,dyn:.5}); }
        else for(const s of [0,now.minor?3:4,now.dim?6:7,...(now.sev?[10]:[])]) out.push({...base,dur:.45,midi:55+(now.root+s+5)%12,dyn:.42}); }
      else for(const c of x.chords)now=c; t+=x.len; } return out; };
  const w=flat(bars.map((_,i)=>i)),p=flat(seq);
  return {title,bpm:bpm||100,barLen,length:p.t,bars:bars.map(({start,len})=>({start,len})),written:w.out,notes:p.out,backing:back(seq),backingWritten:back(bars.map((_,i)=>i))}; }
return {parse};
})();
if(typeof module!=='undefined')module.exports=LutrinABC;
