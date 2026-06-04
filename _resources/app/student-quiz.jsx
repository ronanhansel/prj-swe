/* ============================================================
   AI LECTURER — Student: Quiz flow (delivery, grading, results)
   ============================================================ */
function QuizScreen({course,chapter,go}){
  const toast=useToast();
  const quiz=chapter.quiz;
  const qs=quiz.questions;
  const [step,setStep]=useState(0);          // index, or "results"
  const [answers,setAnswers]=useState({});
  const [results,setResults]=useState(null);

  if(!quiz) return null;
  const q=qs[step];
  const set=(v)=>setAnswers(a=>({...a,[q.id]:v}));
  const answered = answers[q?.id]!==undefined && answers[q?.id]!=="";

  const submit=()=>{
    const mc=qs.filter(x=>x.type==="mc");
    const correct=mc.filter(x=>answers[x.id]===x.correct).length;
    const score=Math.round(correct/Math.max(1,mc.length)*100);
    setResults({score,correct,total:mc.length});
    toast("Quiz submitted — graded instantly.","good");
  };

  // ---- results view ----
  if(results){
    return (
      <div className="page fin" style={{maxWidth:680}}>
        <div className="crumbs"><button onClick={()=>go("student-course",{courseId:course.id})}>{course.title}</button><span className="sep">/</span>{chapter.title} quiz</div>
        <div className="card card-pad" style={{textAlign:"center",marginBottom:22,background:"radial-gradient(120% 130% at 80% 0%,var(--accent-wash),var(--surface) 60%)"}}>
          <div className="dim mono" style={{fontSize:11,letterSpacing:".14em",textTransform:"uppercase",marginBottom:10}}>Your score</div>
          <div className="serif" style={{fontSize:64,fontWeight:500,lineHeight:1,letterSpacing:"-.02em",color: results.score>=80?"var(--good)":results.score>=50?"var(--accent)":"var(--bad)"}}>{results.score}%</div>
          <div className="muted" style={{marginTop:8}}>{results.correct} of {results.total} multiple-choice correct{qs.some(x=>x.type!=="mc")?" · written answers pending review":""}</div>
          <div className="row" style={{gap:10,justifyContent:"center",marginTop:20}}>
            <button className="btn btn-ghost" onClick={()=>{setResults(null);setAnswers({});setStep(0);}}><Icon name="refresh" size={15}/>Retake quiz</button>
            <button className="btn btn-primary" onClick={()=>go("student-course",{courseId:course.id})}>Back to course<Icon name="arrow" size={15}/></button>
          </div>
        </div>

        <h3 className="serif" style={{fontSize:19,fontWeight:500,marginBottom:14}}>Review</h3>
        {qs.map((x,i)=>(
          <div key={x.id} className="card card-pad" style={{marginBottom:12}}>
            <div className="row" style={{gap:10,marginBottom:12}}>
              <span className="badge b-accent">Q{i+1}</span>
              <b style={{fontSize:15,fontWeight:600}}>{x.text}</b>
            </div>
            {x.type==="mc" ? x.options.map((o,oi)=>{
              const sel=answers[x.id]===oi, corr=x.correct===oi;
              return <div key={oi} className={`quiz-opt ${corr?"correct":sel?"wrong":""}`} style={{cursor:"default"}}>
                <span className="mk">{corr?<Icon name="check" size={12}/>:sel?<Icon name="x" size={12}/>:String.fromCharCode(65+oi)}</span>{o}
              </div>;
            }) : (
              <div className="card card-pad" style={{background:"var(--surface-2)"}}>
                <div className="dim mono" style={{fontSize:11,marginBottom:6}}>{x.type==="text"?"Your written answer":"Your uploaded file"}</div>
                <div style={{fontSize:14}}>{answers[x.id]||<span className="dim">— not answered —</span>}</div>
                <div className="badge b-pending" style={{marginTop:10}}>Pending review</div>
              </div>
            )}
          </div>
        ))}
      </div>
    );
  }

  // ---- question view ----
  return (
    <div className="page fin" style={{maxWidth:680}}>
      <div className="crumbs"><button onClick={()=>go("student-course",{courseId:course.id})}>{course.title}</button><span className="sep">/</span>{chapter.title} quiz</div>
      <div className="phead" style={{marginBottom:18}}>
        <div><div className="eyebrow">{quiz.title}</div><h1 style={{fontSize:28}}>Question {step+1} <span className="dim" style={{fontWeight:400}}>of {qs.length}</span></h1></div>
        <div className="col" style={{alignItems:"flex-end",gap:7}}>
          <span className="dim mono" style={{fontSize:12}}>{Math.round((step)/qs.length*100)}% done</span>
          <div className="bar" style={{width:140}}><i style={{width:(step/qs.length*100)+"%"}}></i></div>
        </div>
      </div>

      <div className="card card-pad" style={{marginBottom:20}}>
        <span className="badge b-accent" style={{marginBottom:14}}>{q.type==="mc"?"Multiple choice":q.type==="text"?"Written answer":"File upload"}</span>
        <h2 className="serif" style={{fontSize:24,fontWeight:500,lineHeight:1.2,marginBottom:22}}>{q.text}</h2>

        {q.type==="mc" && q.options.map((o,oi)=>(
          <div key={oi} className={`quiz-opt ${answers[q.id]===oi?"sel":""}`} onClick={()=>set(oi)}>
            <span className="mk">{answers[q.id]===oi?<Icon name="check" size={12}/>:String.fromCharCode(65+oi)}</span>{o}
          </div>
        ))}
        {q.type==="text" && (
          <textarea className="textarea" placeholder="Type your answer…" value={answers[q.id]||""} onChange={e=>set(e.target.value)} style={{minHeight:120}}/>
        )}
        {q.type==="file" && (
          <div className="dropzone" onClick={()=>set("submission.pdf")}>
            <div className="ico"><Icon name="upload" size={20}/></div>
            <b className="serif" style={{fontSize:16,fontWeight:500}}>{answers[q.id]||"Click to attach a file"}</b>
            <div className="dim" style={{fontSize:12,marginTop:4}}>PDF, image or document</div>
          </div>
        )}
      </div>

      <div className="row between">
        <button className="btn btn-ghost" onClick={()=>step>0?setStep(step-1):go("student-course",{courseId:course.id})}>
          <Icon name="back" size={15}/>{step>0?"Previous":"Exit"}
        </button>
        {step<qs.length-1
          ? <button className="btn btn-primary" disabled={!answered} onClick={()=>setStep(step+1)}>Next question<Icon name="arrow" size={15}/></button>
          : <button className="btn btn-primary" disabled={!answered} onClick={submit}><Icon name="check" size={15}/>Submit quiz</button>}
      </div>
    </div>
  );
}
Object.assign(window,{ QuizScreen });
