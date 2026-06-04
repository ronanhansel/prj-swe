/* ============================================================
   AI LECTURER — Student: home, enrollment, course view, progress
   ============================================================ */

function StudentHome({courses,enrollments,go,onEnroll}){
  const toast=useToast();
  const [code,setCode]=useState("");
  const cur=enrollments.find(e=>e.current)||enrollments[0];
  const curCourse=cur && courses.find(c=>c.id===cur.courseId);
  const others=enrollments.filter(e=>e!==cur);
  const sugg=window.LX.suggestions;

  const join=()=>{
    const c=courses.find(x=>x.code.toLowerCase()===code.trim().toLowerCase() && x.status==="published");
    if(!code.trim()) return;
    if(!c){ toast("Invalid course code."); return; }
    if(enrollments.find(e=>e.courseId===c.id)){ toast("You’re already enrolled."); setCode(""); return; }
    onEnroll(c.id); toast(`You’ve joined ${c.title}.`,"good"); setCode("");
  };

  return (
    <div className="page page-wide fin">
      <div className="phead">
        <div><div className="eyebrow">Welcome back</div><h1>Your learning</h1>
          <div className="sub">Pick up where you left off, or join a new class with a code.</div></div>
        <span className="chip" style={{padding:"9px 15px"}}><Icon name="flame" size={16} style={{color:"var(--accent)"}}/><b className="tnum" style={{fontSize:15}}>{window.LX.student.streak}</b>&nbsp;day streak</span>
      </div>

      {/* continue learning */}
      {curCourse && (
        <div className="card" style={{padding:0,overflow:"hidden",marginBottom:22,display:"grid",gridTemplateColumns:"1fr 300px"}}>
          <div style={{padding:"28px 30px"}}>
            <Badge kind="accent">Continue learning</Badge>
            <h2 className="serif" style={{fontSize:27,fontWeight:500,letterSpacing:"-.01em",margin:"12px 0 6px",lineHeight:1.1}}>{curCourse.title}</h2>
            <div className="dim" style={{fontSize:13,marginBottom:20}}>Chapter {curCourse.chapters.find(c=>c.id===cur.lastChapter)?.n||4} · {cur.time} spent · {cur.done}/{cur.total} chapters done</div>
            <div className="row" style={{gap:18,maxWidth:420,marginBottom:22}}>
              <div style={{flex:1}}><div className="bar"><i style={{width:cur.completion+"%"}}></i></div></div>
              <span className="tnum" style={{fontWeight:600,fontSize:14}}>{cur.completion}%</span>
            </div>
            <button className="btn btn-primary" onClick={()=>go("student-learning",{courseId:curCourse.id,chapterId:cur.lastChapter})}>
              <Icon name="play" size={15}/>Resume lecture
            </button>
            <button className="btn btn-ghost" style={{marginLeft:10}} onClick={()=>go("student-course",{courseId:curCourse.id})}>View chapters</button>
          </div>
          <div style={{background:"radial-gradient(120% 100% at 70% 20%,var(--slate-stage-2),var(--slate-stage))",display:"flex",alignItems:"center",justifyContent:"center"}}>
            <Lumen size={92} state="speaking"/>
          </div>
        </div>
      )}

      <div className="grid" style={{gridTemplateColumns:"1.5fr 1fr"}}>
        {/* enrolled courses + join */}
        <div>
          <h3 className="serif" style={{fontSize:19,fontWeight:500,marginBottom:14}}>Enrolled courses</h3>
          <div className="grid g2 stagger" style={{marginBottom:16}}>
            {enrollments.map(e=>{ const c=courses.find(x=>x.id===e.courseId); return (
              <div key={e.courseId} className="card card-hover card-pad" onClick={()=>go("student-course",{courseId:c.id})}>
                <div className="row between" style={{marginBottom:12}}>
                  <span className="chip mono" style={{fontSize:11}}><Icon name="key" size={12}/>{c.code}</span>
                  {e.current && <Badge kind="accent">Current</Badge>}
                </div>
                <b className="serif" style={{fontSize:18,fontWeight:500,lineHeight:1.15,display:"block",minHeight:42}}>{c.title}</b>
                <div className="dim" style={{fontSize:12,margin:"6px 0 14px"}}>{e.done}/{e.total} chapters</div>
                <div className="row" style={{gap:12}}><div style={{flex:1}}><div className="bar"><i style={{width:e.completion+"%"}}></i></div></div><span className="tnum dim" style={{fontSize:12}}>{e.completion}%</span></div>
              </div>
            );})}
          </div>
          <div className="card card-pad" style={{borderStyle:"dashed",background:"var(--surface-2)"}}>
            <div className="row" style={{gap:12,alignItems:"flex-end"}}>
              <div className="field" style={{margin:0,flex:1}}>
                <label>Join a new class</label>
                <input className="input code-input" placeholder="SE204X" value={code} maxLength={8}
                  onChange={e=>setCode(e.target.value.toUpperCase())} onKeyDown={e=>e.key==="Enter"&&join()}/>
              </div>
              <button className="btn btn-primary" onClick={join}><Icon name="plus" size={16}/>Join</button>
            </div>
            <span className="hint" style={{marginTop:8,display:"block"}}>Try <b className="mono">DSA118</b> or <b className="mono">SE204X</b> — your teacher shares the code.</span>
          </div>
        </div>

        {/* AI suggestions */}
        <div>
          <h3 className="serif" style={{fontSize:19,fontWeight:500,marginBottom:14}}>AI study suggestions</h3>
          <div className="card ai-sugg card-pad">
            <div className="row" style={{gap:10,marginBottom:14}}><Lumen size={30}/><b style={{fontWeight:600}}>Tailored to your progress</b></div>
            <div className="col" style={{gap:12}}>
              {sugg.map((s,i)=>(
                <div key={i} className="row" style={{gap:11,alignItems:"flex-start",padding:"12px 0",borderTop:i?"1px solid var(--accent-line)":"none"}}>
                  <span className="badge b-accent" style={{flex:"none"}}>{s.kind}</span>
                  <span style={{fontSize:13,lineHeight:1.5,color:"var(--ink)"}}>{s.text}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ---------- Student Course view (chapter list) ---------- */
function StudentCourse({course,enrollment,go}){
  const done=enrollment?.done||0;
  return (
    <div className="page fin">
      <div className="crumbs"><button onClick={()=>go("student-home")}>My Learning</button><span className="sep">/</span>{course.title}</div>
      <div className="phead">
        <div><div className="row" style={{gap:10,marginBottom:10}}><span className="chip mono" style={{fontSize:11}}><Icon name="key" size={12}/>{course.code}</span></div>
          <h1 style={{maxWidth:"20ch"}}>{course.title}</h1>
          <div className="sub">{course.chapters.length} chapters · taught by the {course.avatar.name} avatar</div></div>
        <div className="col" style={{alignItems:"center",gap:6}}>
          <div style={{position:"relative",width:54,height:54}}><Ring value={enrollment?.completion||0}/>
            <span className="tnum" style={{position:"absolute",inset:0,display:"flex",alignItems:"center",justifyContent:"center",fontSize:13,fontWeight:600}}>{enrollment?.completion||0}%</span></div>
          <span className="dim" style={{fontSize:11}}>complete</span>
        </div>
      </div>

      {course.chapters.map((ch,i)=>{
        const state = i<done?"completed":i===done?"current":"locked";
        const playable = ch.scriptStatus==="approved";
        return (
          <div key={ch.id} className="lrow click" style={{padding:"16px 18px"}} onClick={()=>playable&&go("student-learning",{courseId:course.id,chapterId:ch.id})}>
            <div className="idx" style={{background:state==="completed"?"var(--good-wash)":state==="current"?"var(--accent-wash)":"var(--paper-2)",color:state==="completed"?"var(--good)":state==="current"?"var(--accent)":"var(--ink-4)"}}>
              {state==="completed"?<Icon name="check" size={15}/>:ch.n}
            </div>
            <div className="gro">
              <b style={{fontSize:15}}>{ch.title}</b>
              <small>{ch.slides.length} slides{ch.quiz?` · ${ch.quiz.questions.length}-question quiz`:""}{!playable?" · lecture not ready":""}</small>
            </div>
            {state==="completed" && <Badge kind="approved">Completed</Badge>}
            {state==="current" && <Badge kind="accent">In progress</Badge>}
            <div className="row" style={{gap:7}}>
              {playable && <button className="btn btn-soft btn-sm" onClick={e=>{e.stopPropagation();go("student-learning",{courseId:course.id,chapterId:ch.id});}}><Icon name="play" size={13}/>Lecture</button>}
              {ch.quiz && <button className="btn btn-ghost btn-sm" onClick={e=>{e.stopPropagation();go("student-quiz",{courseId:course.id,chapterId:ch.id});}}>Quiz</button>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* ---------- Student Progress dashboard ---------- */
function StudentProgress({courses,enrollments,go}){
  const hist=window.LX.quizHistory;
  const totalDone=enrollments.reduce((a,e)=>a+e.done,0);
  const totalCh=enrollments.reduce((a,e)=>a+e.total,0);
  const grades=hist.filter(h=>h.state==="done");
  const avg=Math.round(grades.reduce((a,h)=>a+h.score,0)/Math.max(1,grades.length));
  return (
    <div className="page page-wide fin">
      <div className="phead"><div><div className="eyebrow">My progress</div><h1>How you’re doing</h1>
        <div className="sub">Your completion, quiz history and streak across every class.</div></div></div>

      <div className="grid g4 stagger" style={{marginBottom:26}}>
        <KPI icon="layers" label="Chapters completed" value={`${totalDone}/${totalCh}`}/>
        <KPI icon="award" label="Average quiz score" value={avg+"%"}/>
        <KPI icon="flame" label="Learning streak" value={window.LX.student.streak+" d"}/>
        <KPI icon="book" label="Active courses" value={enrollments.length}/>
      </div>

      <div className="grid" style={{gridTemplateColumns:"1fr 1.3fr"}}>
        <div>
          <h3 className="serif" style={{fontSize:19,fontWeight:500,marginBottom:14}}>Course progress</h3>
          {enrollments.map(e=>{ const c=courses.find(x=>x.id===e.courseId); return (
            <div key={e.courseId} className="card card-pad" style={{marginBottom:12}}>
              <div className="row between" style={{marginBottom:12}}>
                <b className="serif" style={{fontSize:16,fontWeight:500}}>{c.title}</b>
                <span className="tnum" style={{fontWeight:600}}>{e.completion}%</span>
              </div>
              <div className="bar" style={{marginBottom:10}}><i style={{width:e.completion+"%"}}></i></div>
              <div className="row" style={{gap:18}}>
                <span className="dim" style={{fontSize:12}}><Icon name="layers" size={12} style={{verticalAlign:-2}}/> {e.done}/{e.total} chapters</span>
                <span className="dim" style={{fontSize:12}}><Icon name="clock" size={12} style={{verticalAlign:-2}}/> {e.time}</span>
              </div>
            </div>
          );})}
        </div>
        <div>
          <h3 className="serif" style={{fontSize:19,fontWeight:500,marginBottom:14}}>Quiz history</h3>
          <div className="card card-pad">
            {hist.map((h,i)=>(
              <div key={i} className="row between" style={{padding:"13px 0",borderTop:i?"1px solid var(--line-2)":"none"}}>
                <div style={{minWidth:0}}>
                  <b style={{fontSize:13.5,fontWeight:600,display:"block"}}>{h.chapter}</b>
                  <small className="dim" style={{fontSize:12}}>{h.course} · {h.date}</small>
                </div>
                {h.state==="done"
                  ? <span className="badge" style={{background:h.score>=80?"var(--good-wash)":"var(--warn-wash)",color:h.score>=80?"var(--good)":"var(--warn)"}}>{h.score}%</span>
                  : <Badge kind="bad">Missed</Badge>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

Object.assign(window,{ StudentHome, StudentCourse, StudentProgress });
