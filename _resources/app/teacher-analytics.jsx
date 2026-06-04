/* ============================================================
   AI LECTURER — Teacher: analytics, heatmaps, export
   ============================================================ */

function heatColor(v,max){
  if(max===0||v===0) return {bg:"var(--paper-2)",fg:"var(--ink-4)"};
  const t=v/max;
  // amber wash -> deep amber
  const bg=`color-mix(in oklab, var(--accent) ${Math.round(18+t*72)}%, var(--accent-wash))`;
  return {bg, fg: t>0.55?"#fff":"var(--accent)"};
}

function Heatmap({title,hint,data,unit}){
  const [hover,setHover]=useState(null);
  const max=Math.max(...data,1);
  return (
    <div className="card card-pad">
      <div className="row between" style={{marginBottom:4}}>
        <b className="serif" style={{fontSize:17,fontWeight:500}}>{title}</b>
        <span className="heat-legend">low
          <span className="scale">
            <i style={{background:"var(--paper-2)"}}></i>
            <i style={{background:"color-mix(in oklab, var(--accent) 36%, var(--accent-wash))"}}></i>
            <i style={{background:"color-mix(in oklab, var(--accent) 64%, var(--accent-wash))"}}></i>
            <i style={{background:"var(--accent)"}}></i>
          </span>high
        </span>
      </div>
      <div className="dim" style={{fontSize:12,marginBottom:14}}>{hint}</div>
      <div className="heat-grid" style={{gridTemplateColumns:`repeat(${data.length},1fr)`}}>
        {data.map((v,i)=>{ const c=heatColor(v,max); return (
          <div key={i} className="heat-cell" style={{background:c.bg,color:c.fg}}
            onMouseEnter={()=>setHover(i)} onMouseLeave={()=>setHover(null)}>
            {v}
            {hover===i && <div className="tooltip">Slide {i+1}: {v} {unit}</div>}
          </div>
        );})}
      </div>
      <div className="row" style={{justifyContent:"space-between",marginTop:8}}>
        {data.map((_,i)=><span key={i} className="mono dim" style={{fontSize:10,flex:1,textAlign:"center"}}>S{i+1}</span>)}
      </div>
    </div>
  );
}

function EngagementDonut({eng}){
  const total=eng.active+eng.missed+eng.finished||1;
  const segs=[["Active",eng.active,"var(--accent)"],["Finished",eng.finished,"var(--good)"],["Missed",eng.missed,"var(--ink-4)"]];
  let acc=0; const R=52,C=2*Math.PI*R;
  return (
    <div className="card card-pad">
      <b className="serif" style={{fontSize:17,fontWeight:500}}>Engagement</b>
      <div className="dim" style={{fontSize:12,marginBottom:14}}>How enrolled students are tracking</div>
      <div className="row" style={{gap:24,alignItems:"center"}}>
        <svg width={130} height={130} style={{transform:"rotate(-90deg)",flex:"none"}}>
          <circle cx={65} cy={65} r={R} fill="none" stroke="var(--paper-2)" strokeWidth={16}/>
          {segs.map(([l,v,col],i)=>{ const frac=v/total; const dash=`${frac*C} ${C}`; const off=-acc*C; acc+=frac;
            return <circle key={i} cx={65} cy={65} r={R} fill="none" stroke={col} strokeWidth={16} strokeDasharray={dash} strokeDashoffset={off}/>; })}
        </svg>
        <div style={{flex:1}}>
          {segs.map(([l,v,col])=>(
            <div key={l} className="eng-row">
              <span className="dotc" style={{background:col}}></span>
              <span className="lab">{l}</span>
              <span className="ct tnum">{v}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function TeacherAnalytics({courses,route,go}){
  const toast=useToast();
  const published=courses.filter(c=>c.status==="published");
  const cid=route.courseId||published[0]?.id||courses[0].id;
  const course=courses.find(c=>c.id===cid)||published[0]||courses[0];
  const [chSel,setChSel]=useState(course.chapters[0].id);
  const chapter=course.chapters.find(c=>c.id===chSel)||course.chapters[0];

  return (
    <div className="page page-wide fin">
      <div className="phead">
        <div><div className="eyebrow">Analytics</div><h1>Course insights</h1>
          <div className="sub">See where students struggle — by engagement, by quiz, and slide-by-slide.</div></div>
        <div className="row" style={{gap:10}}>
          <select className="select" style={{width:"auto"}} value={course.id} onChange={e=>{go("teacher-analytics",{courseId:e.target.value});setChSel(courses.find(c=>c.id===e.target.value).chapters[0].id);}}>
            {published.map(c=><option key={c.id} value={c.id}>{c.title}</option>)}
          </select>
          <button className="btn btn-ghost" onClick={()=>toast("Exporting analytics as CSV…","good")}><Icon name="download" size={16}/>CSV</button>
          <button className="btn btn-dark" onClick={()=>toast("Generating PDF report…","good")}><Icon name="download" size={16}/>PDF</button>
        </div>
      </div>

      <div className="grid g4 stagger" style={{marginBottom:22}}>
        <KPI icon="user" label="Enrolled" value={course.enrolled}/>
        <KPI icon="award" label="Avg quiz score" value={course.avgScore+"%"}/>
        <KPI icon="chat" label="AI questions" value={course.aiQuestions}/>
        <KPI icon="check" label="Completion" value={Math.round(course.engagement.finished/course.enrolled*100)+"%"}/>
      </div>

      <div className="grid" style={{gridTemplateColumns:"1fr 1.4fr",marginBottom:22}}>
        <EngagementDonut eng={course.engagement}/>
        <div className="card card-pad">
          <div className="row between" style={{marginBottom:12}}>
            <b className="serif" style={{fontSize:17,fontWeight:500}}>Students</b>
            <span className="dim" style={{fontSize:12}}>{course.students.length} shown</span>
          </div>
          <div style={{maxHeight:208,overflowY:"auto"}}>
            <table style={{width:"100%",borderCollapse:"collapse"}}>
              <thead><tr style={{textAlign:"left"}}>
                {["Student","Status","Score","AI Qs","Done"].map(h=><th key={h} className="mono dim" style={{fontSize:10,textTransform:"uppercase",letterSpacing:".08em",padding:"0 10px 8px",position:"sticky",top:0,background:"var(--surface)"}}>{h}</th>)}
              </tr></thead>
              <tbody>
                {course.students.map((s,i)=>(
                  <tr key={i} style={{borderTop:"1px solid var(--line-2)"}}>
                    <td style={{padding:"9px 10px",fontWeight:600,fontSize:13}}>{s.name}</td>
                    <td style={{padding:"9px 10px"}}><Badge kind={s.state==="active"?"accent":s.state==="finished"?"approved":"bad"}>{s.state}</Badge></td>
                    <td className="tnum" style={{padding:"9px 10px",fontSize:13}}>{s.done?s.score+"%":"—"}</td>
                    <td className="tnum dim" style={{padding:"9px 10px",fontSize:13}}>{s.qs}</td>
                    <td style={{padding:"9px 10px",width:90}}><div className="bar"><i style={{width:s.done+"%"}}></i></div></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="row between" style={{marginBottom:14,paddingTop:14,borderTop:"1px solid var(--line)"}}>
        <h3 className="serif" style={{fontSize:20,fontWeight:500}}>Slide heatmaps</h3>
        <select className="select" style={{width:"auto"}} value={chapter.id} onChange={e=>setChSel(e.target.value)}>
          {course.chapters.map(c=><option key={c.id} value={c.id}>Ch.{c.n} — {c.title}</option>)}
        </select>
      </div>
      <div className="grid g2">
        <Heatmap title="Slide replays" hint="Slides students rewound or replayed most — friction points." data={chapter.heat.replay} unit="replays"/>
        <Heatmap title="AI questions per slide" hint="Where the lecture sparked the most questions." data={chapter.heat.question} unit="questions"/>
      </div>
    </div>
  );
}

Object.assign(window,{ TeacherAnalytics });
