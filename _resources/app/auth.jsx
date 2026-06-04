/* ============================================================
   AI LECTURER — Auth (login / register, role select)
   ============================================================ */
function AuthScreen({onAuth}){
  const [mode,setMode]=useState("login");      // login | register
  const [role,setRole]=useState("student");
  const [email,setEmail]=useState("");
  const [pw,setPw]=useState("");
  const [name,setName]=useState("");
  const toast=useToast();

  const submit=(e)=>{
    e.preventDefault();
    const u = role==="teacher" ? window.LX.teacher : window.LX.student;
    onAuth(role, u);
  };
  const quick=(r)=>{ const u=r==="teacher"?window.LX.teacher:window.LX.student; onAuth(r,u); };

  return (
    <div className="auth">
      <div className="auth-art">
        <div className="ribbet"></div>
        <div className="sb-brand" style={{padding:0,color:"#fff"}}>
          <Lumen size={28}/>
          <b style={{color:"#fff",fontSize:20}}>AI Lecturer</b>
        </div>
        <div className="glowdrop"><Lumen size={116} state="speaking"/></div>
        <div style={{position:"relative"}}>
          <h2>The classroom that <em>teaches itself</em>, one student at a time.</h2>
          <div className="tagrow" style={{marginTop:26}}>
            <div><b>48</b>active learners</div>
            <div><b>6</b>AI-led chapters</div>
            <div><b>2–3s</b>answer latency</div>
          </div>
        </div>
      </div>

      <div className="auth-form">
        <div className="auth-card fin">
          <div className="lg">{mode==="login"?"Welcome back":"Create your account"}</div>
          <p className="muted" style={{marginBottom:24}}>
            {mode==="login"?"Sign in to continue to your dashboard.":"Join the platform as a teacher or a student."}
          </p>

          <div className="role-toggle">
            <button className={role==="student"?"on":""} onClick={()=>setRole("student")}>Student</button>
            <button className={role==="teacher"?"on":""} onClick={()=>setRole("teacher")}>Teacher</button>
          </div>

          <form onSubmit={submit}>
            {mode==="register" && (
              <div className="field">
                <label>Full name</label>
                <input className="input" placeholder="e.g. An Nguyen" value={name} onChange={e=>setName(e.target.value)} />
              </div>
            )}
            <div className="field">
              <label>Email</label>
              <input className="input" type="email" placeholder="you@hust.edu.vn" value={email} onChange={e=>setEmail(e.target.value)} />
            </div>
            <div className="field">
              <label>Password</label>
              <input className="input" type="password" placeholder="••••••••" value={pw} onChange={e=>setPw(e.target.value)} />
              {mode==="register" && <span className="hint">At least 8 characters, one uppercase and one digit.</span>}
            </div>
            {mode==="login" && (
              <div style={{textAlign:"right",marginTop:-6,marginBottom:16}}>
                <button type="button" className="sb-link" style={{display:"inline",width:"auto",padding:0,color:"var(--accent)",fontSize:12.5}}
                  onClick={()=>toast("Reset link sent — check your email.","good")}>Forgot password?</button>
              </div>
            )}
            <button className="btn btn-primary btn-lg" style={{width:"100%",justifyContent:"center"}} type="submit">
              {mode==="login"?"Log in":"Create account"} <Icon name="arrow" size={17}/>
            </button>
          </form>

          <div style={{textAlign:"center",marginTop:20,fontSize:13,color:"var(--ink-2)"}}>
            {mode==="login"?"New here? ":"Already have an account? "}
            <button onClick={()=>setMode(mode==="login"?"register":"login")}
              style={{background:"none",border:"none",color:"var(--accent)",fontWeight:600,fontSize:13}}>
              {mode==="login"?"Create an account":"Log in"}
            </button>
          </div>

          <div className="divider"></div>
          <div style={{textAlign:"center"}}>
            <div className="sb-section" style={{padding:"0 0 10px"}}>Quick demo access</div>
            <div className="row" style={{gap:10,justifyContent:"center"}}>
              <button className="btn btn-ghost btn-sm" onClick={()=>quick("teacher")}><Icon name="edit" size={15}/>Enter as Teacher</button>
              <button className="btn btn-ghost btn-sm" onClick={()=>quick("student")}><Icon name="book" size={15}/>Enter as Student</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
Object.assign(window,{ AuthScreen });
