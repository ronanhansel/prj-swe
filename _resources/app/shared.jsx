/* ============================================================
   AI LECTURER — shared UI kit  (Icon, Lumen, Sidebar, Toast…)
   ============================================================ */
const { useState, useEffect, useRef, createContext, useContext, useCallback } = React;

/* ---------------- Icons (simple line set) ---------------- */
const PATHS = {
  home:"M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  book:"M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2zM18 3v16",
  layers:"M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
  chart:"M4 20V10M10 20V4M16 20v-8M22 20H2",
  upload:"M12 16V4M7 9l5-5 5 5M4 20h16",
  download:"M12 4v12M7 11l5 5 5-5M4 20h16",
  play:"M7 4v16l13-8z",
  pause:"M7 4h4v16H7zM15 4h4v16h-4z",
  back:"M11 19l-7-7 7-7M20 12H5",
  prev:"M18 5v14l-9-7zM7 5v14",
  next:"M6 5v14l9-7zM17 5v14",
  chat:"M21 12a8 8 0 0 1-11.5 7.2L4 20l1-4.5A8 8 0 1 1 21 12z",
  sparkle:"M12 3l1.8 4.7L18.5 9l-4.7 1.8L12 15.5l-1.8-4.7L5.5 9l4.7-1.3zM18 14l.8 2.2L21 17l-2.2.8L18 20l-.8-2.2L15 17l2.2-.8z",
  check:"M4 12l5 5 11-11",
  x:"M6 6l12 12M18 6L6 18",
  plus:"M12 5v14M5 12h14",
  arrow:"M5 12h14M13 6l6 6-6 6",
  logout:"M16 17l5-5-5-5M21 12H9M9 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4",
  user:"M20 21a8 8 0 1 0-16 0M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  file:"M14 3v5h5M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z",
  edit:"M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
  trash:"M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14",
  clock:"M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 6v6l4 2",
  flame:"M12 22c4 0 7-2.7 7-7 0-4-3-5-2.5-9C13 8 11 8 11 11c-1 0-2-1-2-3-2 1.5-4 4-4 7 0 4.3 3 7 7 7z",
  grid:"M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  eye:"M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  send:"M22 2L11 13M22 2l-7 20-4-9-9-4z",
  mail:"M4 4h16v16H4zM4 6l8 6 8-6",
  lock:"M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4",
  bell:"M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0",
  chevron:"M9 6l6 6-6 6",
  grip:"M9 6a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM9 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM15 6a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM15 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2zM15 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
  refresh:"M3 12a9 9 0 0 1 15-6.7L21 8M21 3v5h-5M21 12a9 9 0 0 1-15 6.7L3 16M3 21v-5h5",
  doc:"M14 3v5h5M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM8 13h8M8 17h6",
  settings:"M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1V21a2 2 0 0 1-4 0v-.1A1.6 1.6 0 0 0 7 19.4l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0-1.1-2.7H3a2 2 0 0 1 0-4h.1A1.6 1.6 0 0 0 4.6 7l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 2.7-1.1V3a2 2 0 0 1 4 0v.1A1.6 1.6 0 0 0 17 4.6l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0 1.1 2.7H21a2 2 0 0 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z",
  award:"M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12zM8.5 13.5L7 22l5-3 5 3-1.5-8.5",
  key:"M15 7a4 4 0 1 1-3.5 6L9 15.5 7 17l-2-1 1-2 4-4A4 4 0 0 1 15 7z",
  flag:"M5 21V4M5 4h10l-2 4 2 4H5",
  list:"M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"
};
function Icon({name,size=18,stroke=1.8,fill="none",style,cls}){
  const filled = ["play","pause","flame","sparkle","grip"].includes(name);
  return (
    <svg className={cls} width={size} height={size} viewBox="0 0 24 24"
      fill={filled?"currentColor":fill} stroke={filled?"none":"currentColor"}
      strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" style={style}>
      <path d={PATHS[name]||""}/>
    </svg>
  );
}

/* ---------------- Lumen avatar ---------------- */
function Lumen({size=96, state="idle", className=""}){
  const noface = size<34;
  return (
    <div className={`lumen ${state} ${noface?"noface":""} ${className}`} style={{"--lumen-size":size+"px"}}>
      <div className="ripple"></div>
      <div className="ripple r2"></div>
      <div className="drop"></div>
      <div className="face">
        <div className="eyes"><span className="eye"></span><span className="eye"></span></div>
        <div className="mouth"></div>
      </div>
    </div>
  );
}

/* ---------------- Toast system ---------------- */
const ToastCtx = createContext(()=>{});
function useToast(){ return useContext(ToastCtx); }
function ToastHost({children}){
  const [toasts,setToasts]=useState([]);
  const push=useCallback((msg,kind="default")=>{
    const id=Math.random().toString(36).slice(2);
    setToasts(t=>[...t,{id,msg,kind}]);
    setTimeout(()=>setToasts(t=>t.filter(x=>x.id!==id)),2800);
  },[]);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toast-wrap">
        {toasts.map(t=>(
          <div key={t.id} className={`toast ${t.kind}`}>
            <span className="ic"><Icon name={t.kind==="good"?"check":"sparkle"} size={16}/></span>
            {t.msg}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

/* ---------------- Modal ---------------- */
function Modal({open,onClose,children}){
  useEffect(()=>{
    if(!open) return;
    const h=e=>{ if(e.key==="Escape") onClose&&onClose(); };
    window.addEventListener("keydown",h); return ()=>window.removeEventListener("keydown",h);
  },[open,onClose]);
  if(!open) return null;
  return (
    <div className="scrim" onMouseDown={e=>{ if(e.target===e.currentTarget) onClose&&onClose(); }}>
      <div className="modal">{children}</div>
    </div>
  );
}

/* ---------------- Ring progress ---------------- */
function Ring({value,size=54,stroke=5,color="var(--accent)"}){
  const r=(size-stroke)/2, c=2*Math.PI*r, off=c-(value/100)*c;
  return (
    <svg className="ring" width={size} height={size}>
      <circle cx={size/2} cy={size/2} r={r} stroke="var(--paper-2)" strokeWidth={stroke}/>
      <circle cx={size/2} cy={size/2} r={r} stroke={color} strokeWidth={stroke}
        strokeDasharray={c} strokeDashoffset={off} style={{transition:"stroke-dashoffset .6s ease"}}/>
    </svg>
  );
}

/* ---------------- Sidebar ---------------- */
function Sidebar({role,route,go,user,onLogout}){
  const teacherNav=[
    {id:"teacher-home",icon:"home",label:"Courses"},
    {id:"teacher-analytics",icon:"chart",label:"Analytics"},
  ];
  const studentNav=[
    {id:"student-home",icon:"home",label:"My Learning"},
    {id:"student-progress",icon:"chart",label:"My Progress"},
  ];
  const nav = role==="teacher"?teacherNav:studentNav;
  const active = route.name;
  return (
    <aside className="sidebar">
      <div className="sb-brand">
        <Lumen size={26}/>
        <b>AI Lecturer</b>
      </div>
      <div className="sb-section">{role==="teacher"?"Teach":"Learn"}</div>
      {nav.map(n=>(
        <button key={n.id} className={`sb-link ${active.startsWith(n.id)?"active":""}`} onClick={()=>go(n.id)}>
          <Icon name={n.icon} size={18}/>{n.label}
        </button>
      ))}
      <div className="sb-section">Account</div>
      <button className={`sb-link ${active==="profile"?"active":""}`} onClick={()=>go("profile")}>
        <Icon name="user" size={18}/>Profile
      </button>
      <div className="sb-spacer"></div>
      <div className="sb-user">
        <div className="av">{user.initials}</div>
        <div style={{minWidth:0}}>
          <div className="nm" style={{whiteSpace:"nowrap",overflow:"hidden",textOverflow:"ellipsis"}}>{user.name}</div>
          <div className="rl">{role}</div>
        </div>
        <button onClick={onLogout} title="Log out"><Icon name="logout" size={17}/></button>
      </div>
    </aside>
  );
}

/* ---------------- small helpers ---------------- */
function Badge({kind,children}){ return <span className={`badge b-${kind}`}>{children}</span>; }
function StatusBadge({status}){
  const map={published:["pub","Published"],draft:["draft","Draft"],
    approved:["approved","Approved"],pending:["pending","Pending"],
    processing:["info","Processing"]};
  const [k,l]=map[status]||["draft",status];
  return <span className={`badge b-${k}`}><span className="pip" style={{background:"currentColor"}}></span>{l}</span>;
}

Object.assign(window,{ Icon, Lumen, ToastHost, useToast, Modal, Ring, Sidebar, Badge, StatusBadge,
  React, useState, useEffect, useRef });
