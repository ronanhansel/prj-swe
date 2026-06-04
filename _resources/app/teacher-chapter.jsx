/* ============================================================
   AI LECTURER — Teacher: chapter detail, script editor, pipeline
   ============================================================ */

/* ---------- Chapter Detail ---------- */
function ChapterDetail({course,chapter,go,mutate}){
  const toast=useToast();
  const [drag,setDrag]=useState(false);
  const [quizOpen,setQuizOpen]=useState(false);
  const fileInput=useRef();

  const patchCh=(fn)=>mutate(course.id,c=>({...c,chapters:c.chapters.map(ch=>ch.id===chapter.id?fn(ch):ch)}));

  const addFiles=(names)=>{
    const ext=n=>{const e=n.split(".").pop().toLowerCase();return e.includes("pdf")?"pdf":e.includes("ppt")?"ppt":"doc";};
    const newOnes=names.map((n,i)=>({id:"u"+Date.now()+i,name:n,type:ext(n),size:(Math.random()*4+0.5).toFixed(1)+" MB",embed:"processing"}));
    patchCh(ch=>({...ch,materials:[...ch.materials,...newOnes]}));
    newOnes.forEach(f=>setTimeout(()=>patchCh(ch=>({...ch,materials:ch.materials.map(m=>m.id===f.id?{...m,embed:"embedded"}:m)})),1500+Math.random()*900));
    toast(`Uploading ${names.length} file${names.length>1?"s":""}…`);
  };
  const del=(id)=>patchCh(ch=>({...ch,materials:ch.materials.filter(m=>m.id!==id)}));

  return (
    <div className="page fin">
      <div className="crumbs">
        <button onClick={()=>go("teacher-home")}>Courses</button><span className="sep">/</span>
        <button onClick={()=>go("teacher-course",{courseId:course.id})}>{course.title}</button><span className="sep">/</span>
        Ch.{chapter.n}
      </div>
      <div className="phead">
        <div><div className="eyebrow">Chapter {chapter.n}</div><h1>{chapter.title||"Untitled chapter"}</h1>
          <div className="sub">Upload materials, author the lecture script, then generate the AI lecture.</div></div>
        <StatusBadge status={chapter.scriptStatus}/>
      </div>

      {/* materials */}
      <SectionHead n="01" title="Lecture materials" hint="PDF, DOC/DOCX, PPT/PPTX — chunked &amp; embedded for AI Q&A"/>
      <input ref={fileInput} type="file" multiple style={{display:"none"}}
        onChange={e=>{const f=[...e.target.files].map(x=>x.name); if(f.length)addFiles(f); e.target.value="";}}/>
      <div className={`dropzone ${drag?"drag":""}`} style={{marginBottom:18}}
        onClick={()=>fileInput.current.click()}
        onDragOver={e=>{e.preventDefault();setDrag(true);}} onDragLeave={()=>setDrag(false)}
        onDrop={e=>{e.preventDefault();setDrag(false);const f=[...e.dataTransfer.files].map(x=>x.name);addFiles(f.length?f:["Lecture upload.pptx"]);}}>
        <div className="ico"><Icon name="upload" size={20}/></div>
        <b className="serif" style={{fontSize:17,fontWeight:500}}>Drop files here or click to browse</b>
        <div className="dim" style={{fontSize:12.5,marginTop:5}}>Slides power the lecture · documents enrich the AI’s answers</div>
      </div>
      {chapter.materials.map(m=>(
        <div key={m.id} className="file-row">
          <div className={`file-ico ${m.type}`}>{m.type.toUpperCase()}</div>
          <div className="gro" style={{flex:1}}><b>{m.name}</b><small>{m.size}</small></div>
          {m.embed==="processing"
            ? <span className="badge b-info"><span className="pip" style={{background:"currentColor",animation:"blink 1s infinite"}}></span>Embedding…</span>
            : <span className="badge b-approved"><Icon name="check" size={11}/>Embedded</span>}
          <button className="cbtn" style={{width:32,height:32}} onClick={()=>toast("Replacing file…")} title="Replace"><Icon name="refresh" size={15}/></button>
          <button className="cbtn" style={{width:32,height:32}} onClick={()=>del(m.id)} title="Delete"><Icon name="trash" size={15}/></button>
        </div>
      ))}
      {!chapter.materials.length && <div className="dim" style={{fontSize:13,padding:"4px 2px"}}>No materials yet.</div>}

      {/* script */}
      <SectionHead n="02" title="AI lecture script" hint="One script per slide · the AI narrates exactly what you approve" top/>
      <div className="card card-pad row between">
        <div className="row" style={{gap:14}}>
          <div className="kpi" style={{padding:0}}><div className="ico"><Icon name="layers" size={18}/></div></div>
          <div>
            <b style={{fontWeight:600,fontSize:15}}>{chapter.slides.length}-slide lecture</b>
            <div className="dim" style={{fontSize:12.5,marginTop:2}}>
              {chapter.scriptStatus==="approved"?"Generated & approved — ready for students":"Scripts written, awaiting generation"}
            </div>
          </div>
        </div>
        <div className="row" style={{gap:10}}>
          <StatusBadge status={chapter.scriptStatus}/>
          <button className="btn btn-primary" onClick={()=>go("teacher-script",{courseId:course.id,chapterId:chapter.id})}>
            <Icon name="edit" size={15}/>{chapter.scriptStatus==="approved"?"Review script":"Edit & generate"}
          </button>
        </div>
      </div>

      {/* quiz */}
      <SectionHead n="03" title="Chapter quiz" hint="Auto-graded multiple-choice, plus text & file questions" top/>
      {chapter.quiz ? (
        <div className="card card-pad row between">
          <div className="row" style={{gap:14}}>
            <div className="kpi" style={{padding:0}}><div className="ico"><Icon name="list" size={18}/></div></div>
            <div><b style={{fontWeight:600,fontSize:15}}>{chapter.quiz.title}</b>
              <div className="dim" style={{fontSize:12.5,marginTop:2}}>{chapter.quiz.questions.length} questions · {chapter.quiz.questions.filter(q=>q.type==="mc").length} auto-graded</div></div>
          </div>
          <button className="btn btn-ghost" onClick={()=>setQuizOpen(true)}><Icon name="edit" size={15}/>Edit quiz</button>
        </div>
      ):(
        <div className="card card-pad row between">
          <div className="dim" style={{fontSize:13.5}}>No quiz yet for this chapter.</div>
          <button className="btn btn-soft" onClick={()=>setQuizOpen(true)}><Icon name="plus" size={15}/>Create quiz</button>
        </div>
      )}

      <QuizBuilder open={quizOpen} onClose={()=>setQuizOpen(false)} chapter={chapter}
        onSave={(quiz)=>{patchCh(ch=>({...ch,quiz}));toast("Quiz saved.","good");setQuizOpen(false);}}/>
    </div>
  );
}

function SectionHead({n,title,hint,top}){
  return <div className="row" style={{gap:12,alignItems:"baseline",margin:top?"34px 0 14px":"0 0 14px",paddingTop:top?24:0,borderTop:top?"1px solid var(--line)":"none"}}>
    <span className="mono" style={{fontSize:12,color:"var(--accent)",fontWeight:500}}>{n}</span>
    <h3 className="serif" style={{fontSize:20,fontWeight:500,whiteSpace:"nowrap"}}>{title}</h3>
    <span className="dim" style={{fontSize:12,marginLeft:"auto"}}>{hint}</span>
  </div>;
}

/* ---------- Quiz builder ---------- */
function QuizBuilder({open,onClose,chapter,onSave}){
  const [title,setTitle]=useState(chapter.quiz?.title||`Chapter ${chapter.n} Quiz`);
  const [qs,setQs]=useState(chapter.quiz?.questions||[{id:"n1",type:"mc",text:"",options:["",""],correct:0}]);
  useEffect(()=>{ if(open){ setTitle(chapter.quiz?.title||`Chapter ${chapter.n} Quiz`); setQs(chapter.quiz?.questions?JSON.parse(JSON.stringify(chapter.quiz.questions)):[{id:"n1",type:"mc",text:"",options:["",""],correct:0}]); } },[open]);
  const upd=(i,p)=>setQs(qs.map((q,k)=>k===i?{...q,...p}:q));
  const addQ=(type)=>setQs([...qs,{id:"n"+Date.now(),type,text:"",options:type==="mc"?["",""]:undefined,correct:0}]);
  return (
    <Modal open={open} onClose={onClose}>
      <div style={{maxHeight:"72vh",overflowY:"auto",margin:"-30px",padding:"30px"}}>
        <h3>{chapter.quiz?"Edit quiz":"Create quiz"}</h3>
        <p>Build the assessment students take after this chapter.</p>
        <div className="field"><label>Quiz title</label><input className="input" value={title} onChange={e=>setTitle(e.target.value)}/></div>
        {qs.map((q,i)=>(
          <div key={q.id} className="card card-pad" style={{marginBottom:12}}>
            <div className="row between" style={{marginBottom:10}}>
              <span className="badge b-accent">{q.type==="mc"?"Multiple choice":q.type==="text"?"Text answer":"File upload"} · Q{i+1}</span>
              {qs.length>1 && <button className="cbtn" style={{width:28,height:28}} onClick={()=>setQs(qs.filter((_,k)=>k!==i))}><Icon name="trash" size={14}/></button>}
            </div>
            <input className="input" style={{marginBottom:10}} placeholder="Question text" value={q.text} onChange={e=>upd(i,{text:e.target.value})}/>
            {q.type==="mc" && (
              <div className="col" style={{gap:7}}>
                {q.options.map((o,oi)=>(
                  <div key={oi} className="row" style={{gap:8}}>
                    <button className="quiz-opt mk" style={{margin:0}} onClick={()=>upd(i,{correct:oi})}
                      title="Mark correct">{q.correct===oi?<Icon name="check" size={12}/>:String.fromCharCode(65+oi)}</button>
                    <input className="input" style={{padding:"8px 11px"}} placeholder={`Option ${oi+1}`} value={o}
                      onChange={e=>upd(i,{options:q.options.map((x,k)=>k===oi?e.target.value:x)})}/>
                  </div>
                ))}
                <button className="sb-link" style={{width:"auto",color:"var(--accent)",fontSize:12.5,padding:"4px 0"}} onClick={()=>upd(i,{options:[...q.options,""]})}><Icon name="plus" size={13}/>Add option</button>
              </div>
            )}
            {q.type!=="mc" && <div className="dim" style={{fontSize:12}}>{q.type==="text"?"Students type a free-text answer (manual review).":"Students upload a file (manual review)."}</div>}
          </div>
        ))}
        <div className="row" style={{gap:8,marginBottom:8}}>
          <button className="btn btn-ghost btn-sm" onClick={()=>addQ("mc")}><Icon name="plus" size={14}/>Multiple choice</button>
          <button className="btn btn-ghost btn-sm" onClick={()=>addQ("text")}><Icon name="plus" size={14}/>Text</button>
          <button className="btn btn-ghost btn-sm" onClick={()=>addQ("file")}><Icon name="plus" size={14}/>File</button>
        </div>
        <div className="divider"></div>
        <div className="row between">
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={()=>onSave({id:chapter.quiz?.id||"q"+Date.now(),title,questions:qs})}>Save quiz</button>
        </div>
      </div>
    </Modal>
  );
}

/* ---------- Script Editor (full screen) ---------- */
function ScriptEditor({course,chapter,go,mutate}){
  const toast=useToast();
  const [sel,setSel]=useState(0);
  const [slides,setSlides]=useState(()=>chapter.slides.map(s=>({...s})));
  const [gen,setGen]=useState(null); // null | {stage, pct}
  const slide=slides[sel];

  const setScript=(v)=>setSlides(slides.map((s,i)=>i===sel?{...s,script:v}:s));
  const missing=slides.filter(s=>!s.script.trim()).length;

  const generate=()=>{
    if(missing){ toast(`${missing} slide${missing>1?"s":""} still need a script.`); return; }
    const stages=[["Queued",0],["Synthesising audio",0],["Rendering avatar",0],["Finalising",0]];
    let si=0,pct=0;
    setGen({stage:0,pct:0});
    const tick=setInterval(()=>{
      pct+=Math.random()*16+8;
      if(pct>=100){ pct=0; si++; if(si>=4){ clearInterval(tick); setGen({stage:4,pct:100});
        setTimeout(()=>{ mutate(course.id,c=>({...c,chapters:c.chapters.map(ch=>ch.id===chapter.id?{...ch,scriptStatus:"approved"}:ch)})); setGen(null); toast("Lecture generated & approved.","good"); go("teacher-chapter",{courseId:course.id,chapterId:chapter.id}); },900);
        return; } }
      setGen({stage:si,pct:Math.min(99,Math.round(pct))});
    },420);
  };

  return (
    <div style={{height:"100vh",display:"flex",flexDirection:"column",background:"var(--surface)"}}>
      {/* top bar */}
      <div className="row between" style={{padding:"12px 18px",borderBottom:"1px solid var(--line)",flex:"none"}}>
        <div className="row" style={{gap:12}}>
          <button className="btn btn-ghost btn-sm" onClick={()=>go("teacher-chapter",{courseId:course.id,chapterId:chapter.id})}><Icon name="back" size={15}/>Back</button>
          <div><b className="serif" style={{fontSize:16,fontWeight:600}}>Script editor</b>
            <span className="dim" style={{fontSize:12,marginLeft:10}}>{course.title} · Ch.{chapter.n}</span></div>
        </div>
        <div className="row" style={{gap:10}}>
          <span className="badge b-pending"><span className="pip" style={{background:"currentColor"}}></span>Pending generation</span>
          <button className="btn btn-ghost btn-sm" onClick={()=>toast("Marked approved (override).","good")}><Icon name="check" size={14}/>Approve manually</button>
          <button className="btn btn-primary btn-sm" onClick={generate}><Icon name="sparkle" size={15}/>Generate lecture</button>
        </div>
      </div>

      <div className="script" style={{flex:1,minHeight:0,height:"auto"}}>
        {/* thumbnails */}
        <div className="thumbs">
          {slides.map((s,i)=>(
            <div key={i} className={`thumb ${i===sel?"on":""}`} onClick={()=>setSel(i)}>
              <span className="tn">{i+1}</span>
              <div className="tt">{s.title}</div>
              <span className="dotp" style={{background:s.script.trim()?"var(--good)":"var(--warn)"}}></span>
            </div>
          ))}
        </div>
        {/* slide preview */}
        <div className="script-mid">
          <div className="script-hd"><b className="mono" style={{fontSize:11,color:"var(--ink-3)",letterSpacing:".1em",textTransform:"uppercase"}}>Slide preview</b>
            <span className="dim mono" style={{fontSize:11,marginLeft:"auto"}}>{sel+1} / {slides.length}</span></div>
          <div className="mini-slide">
            <div className="k">{slide.kicker}</div>
            <h3>{slide.title}</h3>
            <ul>{slide.bullets.map((b,i)=><li key={i}>{b}</li>)}</ul>
          </div>
        </div>
        {/* script */}
        <div className="script-right">
          <div className="script-hd"><b className="mono" style={{fontSize:11,color:"var(--ink-3)",letterSpacing:".1em",textTransform:"uppercase"}}>Spoken script</b>
            <span className="dim mono" style={{fontSize:11,marginLeft:"auto"}}>{slide.script.trim().split(/\s+/).filter(Boolean).length} words</span></div>
          <div style={{flex:1,padding:18,display:"flex",flexDirection:"column",minHeight:0}}>
            <textarea className="textarea" style={{flex:1,fontFamily:"var(--serif)",fontSize:16,lineHeight:1.6}}
              value={slide.script} onChange={e=>setScript(e.target.value)} placeholder="Write exactly what the avatar should say on this slide…"/>
            <div className="row between" style={{marginTop:12}}>
              <span className="dim" style={{fontSize:12}}>Autosaved · {missing?`${missing} slide(s) need a script`:"all slides scripted"}</span>
              <div className="row" style={{gap:8}}>
                <button className="cbtn" onClick={()=>setSel(Math.max(0,sel-1))} disabled={sel===0}><Icon name="prev" size={15}/></button>
                <button className="cbtn" onClick={()=>setSel(Math.min(slides.length-1,sel+1))} disabled={sel===slides.length-1}><Icon name="next" size={15}/></button>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* generation overlay */}
      {gen && (
        <div className="scrim">
          <div className="modal" style={{maxWidth:440,textAlign:"center"}}>
            <Lumen size={70} state="thinking"/>
            <h3 style={{marginTop:18}}>Generating the lecture</h3>
            <p>Turning your scripts into a narrated lecture with the Lumen avatar.</p>
            <div className="pipe" style={{textAlign:"left",margin:"4px 12px 0"}}>
              {["Queued","Synthesising audio","Rendering avatar","Finalising"].map((s,i)=>(
                <div key={i} className={`pipe-step ${gen.stage>i?"done":gen.stage===i?"active":""}`}>
                  <div className="pi">{gen.stage>i?<Icon name="check" size={13}/>:i+1}</div>
                  <b>{s}</b>
                  {gen.stage===i && <span className="pct">{gen.pct}%</span>}
                  {gen.stage>i && <span className="pct" style={{color:"var(--good)"}}>done</span>}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

Object.assign(window,{ ChapterDetail, ScriptEditor });
