/* ============================================================
   AI LECTURER — root App (routing + state)
   ============================================================ */
function Profile({user,role,go}){
  const toast=useToast();
  return (
    <div className="page fin" style={{maxWidth:560}}>
      <div className="phead"><div><div className="eyebrow">Account</div><h1>Profile</h1></div></div>
      <div className="card card-pad">
        <div className="row" style={{gap:16,marginBottom:22}}>
          <div className="sb-user" style={{padding:0,border:"none"}}><div className="av" style={{width:56,height:56,fontSize:20}}>{user.initials}</div></div>
          <div><b className="serif" style={{fontSize:22,fontWeight:500}}>{user.name}</b>
            <div className="dim" style={{fontSize:13}}>{user.email}</div>
            <Badge kind="accent">{role}</Badge></div>
        </div>
        <div className="field"><label>Display name</label><input className="input" defaultValue={user.name}/></div>
        <div className="field"><label>Email</label><input className="input" defaultValue={user.email} disabled/></div>
        <div className="field"><label>New password</label><input className="input" type="password" placeholder="••••••••"/></div>
        <div className="row between" style={{marginTop:8}}>
          <span className="dim" style={{fontSize:12}}>Changing your password signs out other sessions.</span>
          <button className="btn btn-primary" onClick={()=>toast("Profile updated.","good")}>Save changes</button>
        </div>
      </div>
    </div>
  );
}

function App(){
  const [session,setSession]=useState(null);
  const [route,setRoute]=useState({name:"teacher-home"});
  const [courses,setCourses]=useState(()=>JSON.parse(JSON.stringify(window.LX.courses)));
  const [enrollments,setEnrollments]=useState(()=>JSON.parse(JSON.stringify(window.LX.enrollments)));

  const go=(name,params={})=>setRoute({name,...params});
  const mutate=(id,fn)=>setCourses(cs=>cs.map(c=>c.id===id?fn(c):c));
  const onEnroll=(courseId)=>setEnrollments(es=>[...es,{courseId,current:false,done:0,total:courses.find(c=>c.id===courseId).chapters.length,completion:0,time:"0m",lastChapter:courses.find(c=>c.id===courseId).chapters[0].id}]);
  const addCourse=(name,n)=>{
    const id="c"+Date.now();
    const base=courses[0].chapters[0];
    const chapters=Array.from({length:n},(_,i)=>({id:id+"_"+i,n:i+1,title:"",status:"draft",scriptStatus:"pending",slides:base.slides,quiz:null,materials:[],heat:{replay:[0,0,0,0,0],question:[0,0,0,0,0]}}));
    const code=name.replace(/[^a-z]/gi,"").slice(0,3).toUpperCase()+Math.floor(100+Math.random()*900);
    setCourses(cs=>[...cs,{id,title:name,code,status:"draft",avatar:{name:"Lumen",voice:"English (US)",accent:"Neutral",rate:1.0},enrolled:0,avgScore:0,aiQuestions:0,engagement:{active:0,missed:0,finished:0},chapters,students:[]}]);
    go("teacher-course",{courseId:id});
  };

  const authed=(role,user)=>{ setSession({role,user}); go(role==="teacher"?"teacher-home":"student-home"); };
  const logout=()=>{ setSession(null); setRoute({name:"teacher-home"}); };
  const completeChapter=(chId)=>setEnrollments(es=>es.map(e=>{
    const c=courses.find(x=>x.id===e.courseId); if(!c||!c.chapters.find(ch=>ch.id===chId)) return e;
    const n=c.chapters.find(ch=>ch.id===chId).n;
    return {...e,done:Math.max(e.done,n),completion:Math.min(100,Math.round(n/e.total*100))};
  }));

  if(!session) return <AuthScreen onAuth={authed}/>;

  const role=session.role;
  const course=route.courseId?courses.find(c=>c.id===route.courseId):null;
  const chapter=course&&route.chapterId?course.chapters.find(c=>c.id===route.chapterId):null;
  const enrollment=course?enrollments.find(e=>e.courseId===course.id):null;
  const fullscreen = route.name==="student-learning" || route.name==="teacher-script";

  let body=null;
  switch(route.name){
    case "teacher-home": body=<TeacherHome courses={courses} go={go} onCreate={()=>go("teacher-course-create")}/>; break;
    case "teacher-course-create": body=<CourseCreate go={go} onCreate={addCourse}/>; break;
    case "teacher-course": body=course?<CourseDetail course={course} go={go} mutate={mutate}/>:<TeacherHome courses={courses} go={go} onCreate={()=>go("teacher-course-create")}/>; break;
    case "teacher-chapter": body=course&&chapter?<ChapterDetail course={course} chapter={chapter} go={go} mutate={mutate}/>:null; break;
    case "teacher-script": body=course&&chapter?<ScriptEditor course={course} chapter={chapter} go={go} mutate={mutate}/>:null; break;
    case "teacher-analytics": body=<TeacherAnalytics courses={courses} route={route} go={go}/>; break;
    case "student-home": body=<StudentHome courses={courses} enrollments={enrollments} go={go} onEnroll={onEnroll}/>; break;
    case "student-course": body=course?<StudentCourse course={course} enrollment={enrollment} go={go}/>:<StudentHome courses={courses} enrollments={enrollments} go={go} onEnroll={onEnroll}/>; break;
    case "student-learning": body=course&&chapter?<LearningScreen course={course} chapter={chapter} go={go} onComplete={completeChapter}/>:null; break;
    case "student-quiz": body=course&&chapter&&chapter.quiz?<QuizScreen course={course} chapter={chapter} go={go}/>:<StudentCourse course={course} enrollment={enrollment} go={go}/>; break;
    case "student-progress": body=<StudentProgress courses={courses} enrollments={enrollments} go={go}/>; break;
    case "profile": body=<Profile user={session.user} role={role} go={go}/>; break;
    default: body=<div className="page"><div className="empty">Not found.</div></div>;
  }

  if(fullscreen) return body;

  return (
    <div className="app">
      <Sidebar role={role} route={route} go={go} user={session.user} onLogout={logout}/>
      <main className="main">{body}</main>
    </div>
  );
}

function Root(){ return <ToastHost><App/></ToastHost>; }
ReactDOM.createRoot(document.getElementById("root")).render(<Root/>);
