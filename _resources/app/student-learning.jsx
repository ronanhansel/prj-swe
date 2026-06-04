/* ============================================================
   AI LECTURER — Student: Learning Screen (Layout 3)
   slide stage · Lumen narration dock · Q&A chat rail
   ============================================================ */
function LearningScreen({course,chapter,go,onComplete}){
  const toast=useToast();
  const slides=chapter.slides;
  const [idx,setIdx]=useState(0);
  const [playing,setPlaying]=useState(true);
  const [typed,setTyped]=useState("");
  const [speed,setSpeed]=useState(1);
  const [tab,setTab]=useState("ask");
  const [msgs,setMsgs]=useState([]);
  const [thinking,setThinking]=useState(false);
  const [draft,setDraft]=useState("");
  const [done,setDone]=useState(false);
  const [visited,setVisited]=useState(()=>new Set([0]));
  const typer=useRef(null), advTimer=useRef(null), railBody=useRef(null);
  const slide=slides[idx];

  // typewriter narration
  useEffect(()=>{
    clearInterval(typer.current); clearTimeout(advTimer.current);
    if(!playing){ return; }
    const full=slide.script; let i=typed.length>=full.length?0:typed.length;
    if(i===0) setTyped("");
    typer.current=setInterval(()=>{
      i+=2;
      setTyped(full.slice(0,i));
      if(i>=full.length){
        clearInterval(typer.current);
        advTimer.current=setTimeout(()=>{
          if(idx<slides.length-1){ setIdx(n=>n+1); }
          else { setPlaying(false); setDone(true); }
        },1200/speed);
      }
    },22/speed);
    return ()=>{ clearInterval(typer.current); clearTimeout(advTimer.current); };
  // eslint-disable-next-line
  },[idx,playing,speed]);

  useEffect(()=>{ setVisited(v=>new Set(v).add(idx)); },[idx]);
  useEffect(()=>{ if(railBody.current) railBody.current.scrollTop=railBody.current.scrollHeight; },[msgs,thinking]);

  const goSlide=(n)=>{ if(n<0||n>=slides.length) return; if(n<idx) toast("Replaying slide "+(n+1)); setIdx(n); setTyped(""); };
  const togglePlay=()=>{ if(done){ setIdx(0); setTyped(""); setDone(false); setPlaying(true); return; } setPlaying(p=>!p); };

  const ask=(q)=>{
    const text=(q||draft).trim(); if(!text) return;
    setPlaying(false);                       // pause lecture to ask (IR-UI-07)
    setMsgs(m=>[...m,{role:"me",text}]); setDraft(""); setThinking(true);
    setTimeout(()=>{
      const a=window.LX.answer(text);
      setThinking(false);
      setMsgs(m=>[...m,{role:"ai",text:a.text,source:a.source}]);
    },1300);
  };

  const cycleSpeed=()=>{ const s=[0.75,1,1.25,1.5]; setSpeed(s[(s.indexOf(speed)+1)%s.length]); };
  const pct=Math.round(((idx+ (typed.length/Math.max(1,slide.script.length)))/slides.length)*100);

  return (
    <div className="learn">
      {/* ---- slide stage ---- */}
      <div className="learn-stage">
        <div className="learn-top">
          <div className="row" style={{gap:12}}>
            <button className="btn btn-ghost btn-sm" onClick={()=>go("student-course",{courseId:course.id})}><Icon name="back" size={15}/>Exit</button>
            <div className="ttl">{chapter.title}</div>
          </div>
          <div className="row" style={{gap:14}}>
            <span className="ch">{course.title}</span>
            <span className="badge b-accent mono">Slide {idx+1}/{slides.length}</span>
          </div>
        </div>

        <div className="slide-frame">
          <div className="slide-canvas" key={idx}>
            <div className="slide-kicker">{slide.kicker}</div>
            <h2 className="fin">{slide.title}</h2>
            <ul className="slide-bullets">
              {slide.bullets.map((b,i)=><li key={i} className="fin" style={{animationDelay:(i*0.08)+"s"}}>{b}</li>)}
            </ul>
            <div className="slide-num mono">{idx+1} / {slides.length}</div>
          </div>
          <div className="slide-progress" style={{width:Math.min(100,(idx/slides.length*100)+(typed.length/Math.max(1,slide.script.length))*(100/slides.length))+"%"}}></div>
          <div className="slide-dots">
            {slides.map((_,i)=><i key={i} className={i===idx?"on":visited.has(i)?"done":""} onClick={()=>goSlide(i)}></i>)}
          </div>
        </div>
      </div>

      {/* ---- narration dock ---- */}
      <div className="dock">
        <Lumen size={46} state={playing?"speaking":thinking?"thinking":"idle"}/>
        <div className="transcript">
          <div className="row" style={{gap:10,marginBottom:3}}>
            <span className="who">Lumen · narrating</span>
            <div className={`eq ${playing?"on":""}`}><i></i><i></i><i></i><i></i><i></i></div>
          </div>
          <p>{playing?typed:slide.script}{playing && typed.length<slide.script.length && <span className="cursor"></span>}</p>
        </div>
        <div className="dock-ctrls">
          <button className="speed" onClick={cycleSpeed}>{speed}×</button>
          <button className="cbtn" onClick={()=>goSlide(idx-1)} disabled={idx===0}><Icon name="prev" size={16}/></button>
          <button className="pp" onClick={togglePlay}><Icon name={playing?"pause":"play"} size={20}/></button>
          <button className="cbtn" onClick={()=>goSlide(idx+1)} disabled={idx===slides.length-1}><Icon name="next" size={16}/></button>
        </div>
      </div>

      {/* ---- chat / notes rail ---- */}
      <div className="rail">
        <div className="rail-tabs">
          <button className={`rail-tab ${tab==="ask"?"on":""}`} onClick={()=>setTab("ask")}><Icon name="chat" size={15}/>Ask AI</button>
          <button className={`rail-tab ${tab==="notes"?"on":""}`} onClick={()=>setTab("notes")}><Icon name="sparkle" size={15}/>Takeaways</button>
          <button className={`rail-tab ${tab==="read"?"on":""}`} onClick={()=>setTab("read")}><Icon name="book" size={15}/>Reading</button>
        </div>

        {tab==="ask" && (
          <>
            <div className="rail-body" ref={railBody}>
              {!msgs.length && !thinking && (
                <div className="welcome">
                  <Lumen size={56}/>
                  <div className="serif">Ask me anything</div>
                  <div style={{fontSize:12.5}}>I’ll answer from this chapter’s materials. The lecture pauses while we talk.</div>
                  <div className="suggest">
                    <button onClick={()=>ask("What was the software crisis?")}>What was the software crisis?</button>
                    <button onClick={()=>ask("How is Agile different from Waterfall?")}>How is Agile different from Waterfall?</button>
                    <button onClick={()=>ask("Why doesn't software wear out?")}>Why doesn’t software wear out?</button>
                  </div>
                </div>
              )}
              {msgs.map((m,i)=>(
                <div key={i} className={`msg ${m.role}`}>
                  {m.role==="ai" && <div className="ava"><Lumen size={26}/></div>}
                  <div>
                    <div className="bub">{m.text}</div>
                    {m.source && <div className="src"><span className="badge b-approved">{m.source}</span>grounded in materials</div>}
                  </div>
                </div>
              ))}
              {thinking && (
                <div className="msg ai">
                  <div className="ava"><Lumen size={26} state="thinking"/></div>
                  <div className="bub"><span className="dim">Lumen is thinking</span><span className="cursor"></span></div>
                </div>
              )}
            </div>
            <div className="rail-foot">
              {!playing && msgs.length>0 && <div className="paused-note"><Icon name="pause" size={12}/>Lecture paused — press play to resume</div>}
              <div className="askbox">
                <textarea rows={1} placeholder="Ask about this slide…" value={draft}
                  onChange={e=>setDraft(e.target.value)} onFocus={()=>setPlaying(false)}
                  onKeyDown={e=>{ if(e.key==="Enter"&&!e.shiftKey){ e.preventDefault(); ask(); } }}/>
                <button className="send" disabled={!draft.trim()} onClick={()=>ask()}><Icon name="send" size={16}/></button>
              </div>
            </div>
          </>
        )}

        {tab==="notes" && (
          <div className="rail-body">
            <div className="takeaway">
              <div className="h"><Icon name="sparkle" size={12}/>Key takeaways · slide {idx+1}</div>
              <ul>{slide.takeaways.map((t,i)=><li key={i}>{t}</li>)}</ul>
            </div>
            <div className="dim" style={{fontSize:12,padding:"4px 2px"}}>Takeaways update as the lecture advances.</div>
            <div className="divider"></div>
            <div className="sb-section" style={{padding:"0 2px 8px"}}>All slides</div>
            {slides.map((s,i)=>(
              <button key={i} className="lrow click" style={{marginBottom:8,width:"100%",textAlign:"left",border:i===idx?"1px solid var(--accent)":"1px solid var(--line)"}} onClick={()=>goSlide(i)}>
                <div className="idx">{i+1}</div><div className="gro"><b style={{fontSize:13}}>{s.title}</b></div>
                {visited.has(i)&&<Icon name="check" size={14} style={{color:"var(--good)"}}/>}
              </button>
            ))}
          </div>
        )}

        {tab==="read" && (
          <div className="rail-body">
            <div className="sb-section" style={{padding:"0 2px 8px"}}>Chapter materials</div>
            {chapter.materials.length?chapter.materials.map(m=>(
              <div key={m.id} className="file-row" style={{marginBottom:10}}>
                <div className={`file-ico ${m.type}`}>{m.type.toUpperCase()}</div>
                <div className="gro" style={{flex:1}}><b style={{fontSize:13}}>{m.name}</b><small>{m.size}</small></div>
                <button className="cbtn" style={{width:30,height:30}} onClick={()=>toast("Opening embedded viewer…")}><Icon name="eye" size={14}/></button>
              </div>
            )):<div className="dim" style={{fontSize:13}}>No materials for this chapter.</div>}
            <div className="card" style={{marginTop:8,height:150,background:"repeating-linear-gradient(135deg,var(--surface),var(--surface) 9px,var(--surface-2) 9px,var(--surface-2) 18px)",display:"flex",alignItems:"center",justifyContent:"center"}}>
              <span className="mono dim" style={{fontSize:11}}>[ embedded PDF / PPT viewer ]</span>
            </div>
          </div>
        )}
      </div>

      {/* ---- completion overlay ---- */}
      {done && (
        <div className="scrim">
          <div className="modal" style={{maxWidth:420,textAlign:"center"}}>
            <Lumen size={76} state="idle"/>
            <h3 style={{marginTop:16}}>Chapter complete</h3>
            <p>You finished <b>{chapter.title}</b> — 100% of slides viewed. Nice work.</p>
            <div className="col" style={{gap:10}}>
              {chapter.quiz && <button className="btn btn-primary btn-lg" style={{justifyContent:"center"}} onClick={()=>{onComplete&&onComplete(chapter.id);go("student-quiz",{courseId:course.id,chapterId:chapter.id});}}><Icon name="list" size={16}/>Take the quiz</button>}
              <div className="row" style={{gap:10}}>
                <button className="btn btn-ghost" style={{flex:1,justifyContent:"center"}} onClick={()=>{setIdx(0);setTyped("");setDone(false);setPlaying(true);}}><Icon name="refresh" size={15}/>Replay</button>
                <button className="btn btn-ghost" style={{flex:1,justifyContent:"center"}} onClick={()=>go("student-course",{courseId:course.id})}>Back to course</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
Object.assign(window,{ LearningScreen });
