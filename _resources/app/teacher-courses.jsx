/* ============================================================
   AI LECTURER — Teacher: courses, chapters, materials
   ============================================================ */

/* ---------- Teacher Home ---------- */
function TeacherHome({courses,go,onCreate}){
  const tot = courses.reduce((a,c)=>({s:a.s+c.enrolled,q:a.q+c.aiQuestions}),{s:0,q:0});
  const avg = Math.round(courses.filter(c=>c.avgScore).reduce((a,c)=>a+c.avgScore,0)/Math.max(1,courses.filter(c=>c.avgScore).length));
  return (
    <div className="page page-wide fin">
      <div className="phead">
        <div>
          <div className="eyebrow">Teacher workspace</div>
          <h1>Your courses</h1>
          <div className="sub">Build AI-led courses, review generated lectures, and watch how your students learn.</div>
        </div>
        <button className="btn btn-primary" onClick={onCreate}><Icon name="plus" size={17}/>Create course</button>
      </div>

      <div className="grid g4 stagger" style={{marginBottom:30}}>
        <KPI icon="book" label="Courses" value={courses.length}/>
        <KPI icon="user" label="Students enrolled" value={tot.s}/>
        <KPI icon="award" label="Average quiz score" value={avg+"%"}/>
        <KPI icon="chat" label="AI questions asked" value={tot.q}/>
      </div>

      <div className="grid g3 stagger">
        {courses.map(c=>(
          <div key={c.id} className="card card-hover card-pad" onClick={()=>go("teacher-course",{courseId:c.id})}>
            <div className="row between" style={{marginBottom:14}}>
              <StatusBadge status={c.status}/>
              <span className="chip mono" style={{fontSize:11}}><Icon name="key" size={13}/>{c.code}</span>
            </div>
            <h3 className="serif" style={{fontSize:22,fontWeight:500,lineHeight:1.12,letterSpacing:"-.01em",marginBottom:6,minHeight:50}}>{c.title}</h3>
            <div className="dim" style={{fontSize:12.5,marginBottom:16}}>{c.chapters.length} chapters · {c.avatar.name} avatar</div>
            <div className="row" style={{gap:22,paddingTop:16,borderTop:"1px solid var(--line)"}}>
              <MiniStat label="Students" value={c.enrolled}/>
              <MiniStat label="Avg score" value={c.avgScore?c.avgScore+"%":"—"}/>
              <MiniStat label="AI Q&A" value={c.aiQuestions}/>
            </div>
          </div>
        ))}
        <div className="card card-hover card-pad" onClick={onCreate}
          style={{display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",gap:12,color:"var(--ink-3)",borderStyle:"dashed",minHeight:200}}>
          <div className="kpi" style={{padding:0}}><div className="ico"><Icon name="plus" size={20}/></div></div>
          <b className="serif" style={{fontSize:18,color:"var(--ink-2)",fontWeight:500}}>New course</b>
          <span style={{fontSize:12.5}}>Name it and set the chapters</span>
        </div>
      </div>
    </div>
  );
}
function KPI({icon,label,value}){
  return <div className="card kpi"><div className="ico"><Icon name={icon} size={18}/></div>
    <div className="stat"><div className="v tnum">{value}</div><div className="l">{label}</div></div></div>;
}
function MiniStat({label,value}){
  return <div className="stat"><div className="v tnum" style={{fontSize:19}}>{value}</div><div className="l" style={{fontSize:11}}>{label}</div></div>;
}

/* ---------- Course Create ---------- */
function CourseCreate({go,onCreate}){
  const [name,setName]=useState("");
  const [chapters,setChapters]=useState(6);
  const ok = name.trim() && chapters>=1;
  return (
    <div className="page fin" style={{maxWidth:620}}>
      <div className="crumbs"><button onClick={()=>go("teacher-home")}>Courses</button><span className="sep">/</span>New course</div>
      <div className="phead"><div><div className="eyebrow">Step 1 of 1</div><h1>Create a course</h1>
        <div className="sub">We’ll generate a join code and a chapter outline you can fill in next.</div></div></div>
      <div className="card card-pad">
        <div className="field">
          <label>Course name</label>
          <input className="input input-lg" autoFocus placeholder="e.g. Introduction to Software Engineering"
            value={name} onChange={e=>setName(e.target.value)} />
          {!name.trim() && <span className="hint">Course name is required.</span>}
        </div>
        <div className="field">
          <label>Number of chapters</label>
          <div className="row" style={{gap:10}}>
            <button className="btn-icon btn btn-ghost" onClick={()=>setChapters(Math.max(1,chapters-1))}><Icon name="x" size={14}/></button>
            <input className="input input-lg tnum" style={{textAlign:"center",width:80}} type="number" min={1} value={chapters}
              onChange={e=>setChapters(Math.max(1,parseInt(e.target.value)||1))}/>
            <button className="btn-icon btn btn-ghost" onClick={()=>setChapters(chapters+1)}><Icon name="plus" size={14}/></button>
            <span className="hint" style={{marginLeft:8}}>You can add or reorder chapters later.</span>
          </div>
        </div>
        <div className="divider"></div>
        <div className="row between">
          <button className="btn btn-ghost" onClick={()=>go("teacher-home")}>Cancel</button>
          <button className="btn btn-primary" disabled={!ok} onClick={()=>onCreate(name.trim(),chapters)}>
            Create course <Icon name="arrow" size={16}/>
          </button>
        </div>
      </div>
    </div>
  );
}

/* ---------- Course Detail (chapters + publish + avatar) ---------- */
function CourseDetail({course,go,mutate}){
  const toast=useToast();
  const [avatarOpen,setAvatarOpen]=useState(false);
  const [pubOpen,setPubOpen]=useState(false);
  const chapters=course.chapters;
  const incomplete=chapters.filter(c=>c.scriptStatus!=="approved");

  const setTitle=(id,title)=>mutate(course.id,c=>({...c,chapters:c.chapters.map(ch=>ch.id===id?{...ch,title}:ch)}));
  const move=(i,dir)=>{
    const j=i+dir; if(j<0||j>=chapters.length) return;
    const arr=[...chapters]; [arr[i],arr[j]]=[arr[j],arr[i]];
    mutate(course.id,c=>({...c,chapters:arr.map((ch,k)=>({...ch,n:k+1}))}));
  };
  const addChapter=()=>mutate(course.id,c=>({...c,chapters:[...c.chapters,
    {id:"new"+Date.now(),n:c.chapters.length+1,title:"",status:"draft",scriptStatus:"pending",slides:c.chapters[0].slides,quiz:null,materials:[],heat:{replay:[0,0,0,0,0],question:[0,0,0,0,0]}}]}));

  const publish=()=>{ if(incomplete.length){ setPubOpen(true);} else { mutate(course.id,c=>({...c,status:"published"})); toast("Course published successfully!","good"); } };

  return (
    <div className="page page-wide fin">
      <div className="crumbs"><button onClick={()=>go("teacher-home")}>Courses</button><span className="sep">/</span>{course.title}</div>
      <div className="phead">
        <div>
          <div className="row" style={{gap:12,marginBottom:10}}><StatusBadge status={course.status}/>
            <span className="chip"><Icon name="key" size={13}/><b className="mono">{course.code}</b></span></div>
          <h1 style={{maxWidth:"20ch"}}>{course.title}</h1>
          <div className="sub">{chapters.length} chapters · {course.enrolled} students · {course.avatar.name} avatar, {course.avatar.voice}</div>
        </div>
        <div className="row" style={{gap:10}}>
          <button className="btn btn-ghost" onClick={()=>setAvatarOpen(true)}><Icon name="sparkle" size={16}/>Configure avatar</button>
          {course.status==="draft"
            ? <button className="btn btn-primary" onClick={publish}><Icon name="flag" size={16}/>Publish course</button>
            : <button className="btn btn-soft" onClick={()=>go("teacher-analytics",{courseId:course.id})}><Icon name="chart" size={16}/>View analytics</button>}
        </div>
      </div>

      <div className="row between" style={{marginBottom:14}}>
        <h3 className="serif" style={{fontSize:20,fontWeight:500}}>Chapters</h3>
        <button className="btn btn-ghost btn-sm" onClick={addChapter}><Icon name="plus" size={15}/>Add chapter</button>
      </div>

      {chapters.map((ch,i)=>(
        <div key={ch.id} className="lrow">
          <div className="col" style={{gap:2}}>
            <button className="cbtn" style={{width:24,height:20,border:"none",background:"none",color:"var(--ink-4)"}} onClick={()=>move(i,-1)} disabled={i===0}><Icon name="chevron" size={14} style={{transform:"rotate(-90deg)"}}/></button>
            <button className="cbtn" style={{width:24,height:20,border:"none",background:"none",color:"var(--ink-4)"}} onClick={()=>move(i,1)} disabled={i===chapters.length-1}><Icon name="chevron" size={14} style={{transform:"rotate(90deg)"}}/></button>
          </div>
          <div className="idx">{ch.n}</div>
          <div className="gro">
            <input className="input" style={{border:"1px solid transparent",background:"none",fontWeight:600,fontSize:14.5,padding:"4px 6px",marginLeft:-6}}
              value={ch.title} placeholder="Untitled chapter — click to name" onChange={e=>setTitle(ch.id,e.target.value)}/>
            <small style={{paddingLeft:0}}>{ch.materials.length} materials · {ch.slides.length} slides{ch.quiz?" · quiz ready":""}</small>
          </div>
          <StatusBadge status={ch.scriptStatus}/>
          <button className="btn btn-ghost btn-sm" onClick={()=>go("teacher-chapter",{courseId:course.id,chapterId:ch.id})}>Open<Icon name="arrow" size={14}/></button>
        </div>
      ))}

      <AvatarModal open={avatarOpen} onClose={()=>setAvatarOpen(false)} course={course} mutate={mutate}/>

      <Modal open={pubOpen} onClose={()=>setPubOpen(false)}>
        <h3>Almost ready to publish</h3>
        <p>Every chapter needs an approved, generated lecture before students can see the course. These still need attention:</p>
        {incomplete.map(c=>(
          <div key={c.id} className="lrow click" style={{marginBottom:8}} onClick={()=>{setPubOpen(false);go("teacher-chapter",{courseId:course.id,chapterId:c.id});}}>
            <div className="idx">{c.n}</div>
            <div className="gro"><b>{c.title||"Untitled chapter"}</b><small>Script status: pending generation</small></div>
            <Icon name="arrow" size={16} style={{color:"var(--ink-3)"}}/>
          </div>
        ))}
        <div className="row between" style={{marginTop:20}}>
          <button className="btn btn-ghost" onClick={()=>setPubOpen(false)}>Close</button>
        </div>
      </Modal>
    </div>
  );
}

/* ---------- Avatar config modal ---------- */
function AvatarModal({open,onClose,course,mutate}){
  const toast=useToast();
  const [rate,setRate]=useState(course.avatar.rate);
  const [voice,setVoice]=useState(course.avatar.voice);
  return (
    <Modal open={open} onClose={onClose}>
      <h3>Configure the AI lecturer</h3>
      <p>This avatar and voice apply to every chapter in the course by default.</p>
      <div className="sb-section" style={{padding:"0 0 10px"}}>Avatar</div>
      <div className="row" style={{gap:12,marginBottom:22}}>
        <div className="card" style={{padding:16,borderColor:"var(--accent)",boxShadow:"0 0 0 3px var(--accent-wash)",display:"flex",alignItems:"center",gap:12}}>
          <Lumen size={42} state="speaking"/><div><b style={{fontWeight:600}}>Lumen</b><div className="dim" style={{fontSize:12}}>The water drop</div></div>
        </div>
        <div className="card" style={{padding:16,opacity:.5,display:"flex",alignItems:"center",gap:12}}>
          <div style={{width:42,height:42,borderRadius:"50%",background:"var(--paper-3)"}}></div>
          <div><b style={{fontWeight:600}}>Halo</b><div className="dim" style={{fontSize:12}}>Coming soon</div></div>
        </div>
      </div>
      <div className="field">
        <label>Voice &amp; language</label>
        <select className="select" value={voice} onChange={e=>setVoice(e.target.value)}>
          <option>English (US)</option><option>English (UK)</option><option>Vietnamese (Hà Nội)</option><option>Vietnamese (Sài Gòn)</option>
        </select>
      </div>
      <div className="field">
        <label>Speech rate · <span className="mono">{rate.toFixed(1)}×</span></label>
        <input type="range" min={0.5} max={2} step={0.1} value={rate} onChange={e=>setRate(parseFloat(e.target.value))} style={{accentColor:"var(--accent)"}}/>
      </div>
      <div className="row between" style={{marginTop:18}}>
        <button className="btn btn-ghost btn-sm" onClick={()=>toast("Playing a 5-second voice preview…")}><Icon name="play" size={14}/>Preview voice</button>
        <div className="row" style={{gap:10}}>
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={()=>{mutate(course.id,c=>({...c,avatar:{...c.avatar,rate,voice}}));toast("Avatar applied to course.","good");onClose();}}>Apply to course</button>
        </div>
      </div>
    </Modal>
  );
}

Object.assign(window,{ TeacherHome, CourseCreate, CourseDetail, KPI, MiniStat });
