/* ============================================================
   AI LECTURER — mock data store  (window.LX)
   ============================================================ */
(function(){
  // ---- slide + script content for SE Chapter 1 (fully fleshed) ----
  const ch1Slides = [
    { kicker:"Chapter 1 · Foundations", title:"What is Software Engineering?",
      bullets:["The application of engineering principles to software","Concerned with cost, time and quality at scale","More than coding — it is process, people and product"],
      script:"Welcome to the course. Software engineering is the disciplined application of engineering principles to the design, development and maintenance of software. Unlike casual programming, it is concerned with building systems that are reliable, affordable and maintainable at scale — where teams, deadlines and quality all matter.",
      takeaways:["SE applies engineering rigour to software","It balances cost, time and quality","It spans the whole product, not just code"] },
    { kicker:"Chapter 1 · Foundations", title:"Why software is different",
      bullets:["Software is intangible and endlessly malleable","It does not wear out — it degrades through change","Complexity grows non-linearly with size"],
      script:"Software is unlike physical products. It has no mass, it can be copied perfectly, and it can be changed at any time. But that flexibility is a trap: every change risks introducing defects, and as a system grows, the number of interactions between its parts grows far faster than the system itself.",
      takeaways:["Software is intangible and malleable","Change, not wear, is what degrades it","Interactions explode as systems grow"] },
    { kicker:"Chapter 1 · Foundations", title:"The software crisis",
      bullets:["The 1968 NATO conference coined the term","Projects ran over budget and behind schedule","It sparked the search for engineering discipline"],
      script:"In 1968, a NATO conference gave a name to a problem the whole industry felt: the software crisis. Large projects were chronically late, over budget, and unreliable. This crisis is the reason the field of software engineering exists at all — it was a call to bring engineering discipline to a craft that had none.",
      takeaways:["1968 NATO conference named the crisis","Projects were late, costly, unreliable","The crisis motivated SE as a discipline"] },
    { kicker:"Chapter 1 · Foundations", title:"The software lifecycle",
      bullets:["Requirements → Design → Implementation","Verification → Deployment → Maintenance","Each phase feeds and constrains the next"],
      script:"Every system moves through a lifecycle: we gather requirements, design a solution, implement it, verify that it works, deploy it, and then maintain it for years. Maintenance is usually the longest and most expensive phase — which is why decisions made early, in requirements and design, matter so much.",
      takeaways:["The lifecycle runs from requirements to maintenance","Maintenance is the longest, costliest phase","Early decisions dominate total cost"] },
    { kicker:"Chapter 1 · Foundations", title:"Process models at a glance",
      bullets:["Waterfall: sequential and plan-driven","Agile: iterative and adaptive","The model should fit the problem"],
      script:"Finally, a process model is the shape we give to the lifecycle. Waterfall runs the phases in strict sequence and works when requirements are stable. Agile runs them in short, repeating iterations and works when requirements evolve. Neither is universally better — the skill is choosing the model that fits your problem.",
      takeaways:["Waterfall is sequential and plan-driven","Agile is iterative and adaptive","Match the model to the problem"] }
  ];

  const ch1Quiz = {
    id:"q-se-1", title:"Chapter 1 — Foundations Quiz",
    questions:[
      { id:"q1", type:"mc", text:"Which statement best describes software engineering?",
        options:["Writing code as quickly as possible","The disciplined application of engineering principles to software","A synonym for computer programming","The study of computer hardware"], correct:1 },
      { id:"q2", type:"mc", text:"Which event is credited with coining the term “software crisis”?",
        options:["The 1968 NATO conference","The release of UNIX","The founding of the ACM","The first Agile Manifesto"], correct:0 },
      { id:"q3", type:"mc", text:"Why is software said to “not wear out” like hardware?",
        options:["It is made of more durable materials","It degrades through change, not physical use","It is never used long enough","It repairs itself automatically"], correct:1 },
      { id:"q4", type:"mc", text:"Which process model is iterative and adaptive?",
        options:["Waterfall","The V-model","Agile","Big-design-up-front"], correct:2 },
      { id:"q5", type:"text", text:"In one sentence, explain why complexity grows non-linearly with system size." }
    ]
  };

  const seChapters = [
    { id:"c1", n:1, title:"What is Software Engineering?", status:"published", scriptStatus:"approved",
      slides:ch1Slides, quiz:ch1Quiz,
      materials:[
        {id:"m1",name:"Ch1 — Foundations.pptx",type:"ppt",size:"4.2 MB",embed:"embedded"},
        {id:"m2",name:"Brooks — No Silver Bullet.pdf",type:"pdf",size:"1.1 MB",embed:"embedded"},
        {id:"m3",name:"Lecture notes wk1.docx",type:"doc",size:"320 KB",embed:"embedded"}],
      heat:{ replay:[3,8,21,12,5], question:[2,4,15,9,3] } },
    { id:"c2", n:2, title:"Requirements Engineering", status:"published", scriptStatus:"approved",
      slides:ch1Slides, quiz:ch1Quiz, materials:[{id:"m4",name:"Ch2 — Requirements.pptx",type:"ppt",size:"5.0 MB",embed:"embedded"}],
      heat:{ replay:[6,4,9,18,7], question:[3,2,8,12,5] } },
    { id:"c3", n:3, title:"Software Design & Architecture", status:"published", scriptStatus:"approved",
      slides:ch1Slides, quiz:ch1Quiz, materials:[{id:"m5",name:"Ch3 — Design.pptx",type:"ppt",size:"6.3 MB",embed:"embedded"}],
      heat:{ replay:[2,5,7,4,3], question:[1,3,4,2,2] } },
    { id:"c4", n:4, title:"Testing & Verification", status:"published", scriptStatus:"pending",
      slides:ch1Slides, quiz:ch1Quiz, materials:[{id:"m6",name:"Ch4 — Testing.pptx",type:"ppt",size:"4.8 MB",embed:"embedded"}],
      heat:{ replay:[1,2,3,2,1], question:[0,1,2,1,0] } },
    { id:"c5", n:5, title:"Agile & Process Models", status:"published", scriptStatus:"pending",
      slides:ch1Slides, quiz:null, materials:[], heat:{ replay:[0,0,0,0,0], question:[0,0,0,0,0] } },
    { id:"c6", n:6, title:"Maintenance & Evolution", status:"draft", scriptStatus:"pending",
      slides:ch1Slides, quiz:null, materials:[], heat:{ replay:[0,0,0,0,0], question:[0,0,0,0,0] } }
  ];

  // ---- analytics students ----
  const seStudents = [
    { name:"An Nguyen", state:"active", score:88, qs:14, done:62 },
    { name:"Minh Tran", state:"active", score:79, qs:9, done:54 },
    { name:"Linh Vo", state:"finished", score:94, qs:6, done:100 },
    { name:"Khoa Le", state:"missed", score:41, qs:1, done:12 },
    { name:"Thu Pham", state:"active", score:72, qs:11, done:48 },
    { name:"Bao Hoang", state:"finished", score:90, qs:8, done:100 },
    { name:"Mai Dang", state:"missed", score:0, qs:0, done:0 },
    { name:"Quan Do", state:"active", score:66, qs:5, done:38 }
  ];

  window.LX = {
    teacher:{ name:"Dr. Linh Pham", initials:"LP", role:"teacher", email:"linh.pham@hust.edu.vn" },
    student:{ name:"An Nguyen", initials:"AN", role:"student", email:"an.nguyen@sis.hust.edu.vn", streak:7 },

    courses:[
      { id:"se", title:"Introduction to Software Engineering", code:"SE204X", status:"published",
        avatar:{name:"Lumen",voice:"English (US)",accent:"Neutral",rate:1.0},
        enrolled:48, avgScore:78, aiQuestions:213,
        engagement:{active:31,missed:9,finished:8},
        chapters:seChapters, students:seStudents,
        accent:"#b45309" },
      { id:"dsa", title:"Data Structures & Algorithms", code:"DSA118", status:"published",
        avatar:{name:"Lumen",voice:"English (US)",accent:"Neutral",rate:1.1},
        enrolled:36, avgScore:71, aiQuestions:167,
        engagement:{active:22,missed:8,finished:6},
        chapters:seChapters.slice(0,4).map((c,i)=>({...c,id:"d"+i})), students:seStudents.slice(0,6) },
      { id:"hci", title:"Human–Computer Interaction", code:"HCI330", status:"draft",
        avatar:{name:"Lumen",voice:"English (UK)",accent:"Neutral",rate:1.0},
        enrolled:0, avgScore:0, aiQuestions:0,
        engagement:{active:0,missed:0,finished:0},
        chapters:seChapters.slice(0,4).map((c,i)=>({...c,id:"h"+i,status:"draft",scriptStatus:"pending"})), students:[] }
    ],

    // student-side enrollment + progress
    enrollments:[
      { courseId:"se", current:true, done:0, total:6, completion:16, time:"1h 48m", lastChapter:"c1" },
      { courseId:"dsa", current:false, done:2, total:4, completion:38, time:"2h 40m", lastChapter:"d1" }
    ],
    quizHistory:[
      { course:"Intro to Software Engineering", chapter:"Ch.1 — Foundations", score:88, date:"May 28", state:"done" },
      { course:"Intro to Software Engineering", chapter:"Ch.2 — Requirements", score:74, date:"May 30", state:"done" },
      { course:"Data Structures", chapter:"Ch.1 — Complexity", score:81, date:"Jun 1", state:"done" },
      { course:"Intro to Software Engineering", chapter:"Ch.3 — Design", score:null, date:"—", state:"missed" }
    ],
    suggestions:[
      { kind:"review", text:"Revisit Chapter 1, slides 3–4 — the software crisis prompted the most questions from your peers." },
      { kind:"next", text:"You haven’t started Chapter 4 — Testing & Verification yet. It builds on Ch.3." },
      { kind:"quiz", text:"Retake the Chapter 2 quiz — you scored 74%. A quick review of requirements types could push it higher." }
    ],

    // canned, context-grounded AI answers for the in-lecture chat
    answer(q){
      const t=(q||"").toLowerCase();
      const grounded=(text,slide)=>({text, source:`Ch.1 · Slide ${slide}`});
      if(/crisis|1968|nato/.test(t)) return grounded("The “software crisis” was named at the 1968 NATO conference. Large projects were routinely late, over budget and unreliable — and that pain is exactly what motivated software engineering to emerge as a discipline.",3);
      if(/agile/.test(t)) return grounded("Agile is an iterative, adaptive process model: work proceeds in short repeating cycles, so the plan can respond as requirements evolve. It contrasts with Waterfall, which fixes the plan up front.",5);
      if(/waterfall/.test(t)) return grounded("Waterfall runs the lifecycle phases in strict sequence — requirements, design, implementation, verification — and is best when requirements are stable and well understood from the start.",5);
      if(/wear|degrade|different|intangible/.test(t)) return grounded("Software doesn’t wear out physically — it degrades through change. Every modification risks introducing defects, and complexity compounds as the system grows.",2);
      if(/lifecycle|maintenance|phase/.test(t)) return grounded("The lifecycle runs from requirements through design, implementation, verification, deployment and maintenance. Maintenance is typically the longest and most expensive phase, which is why early decisions matter so much.",4);
      if(/complex/.test(t)) return grounded("Complexity grows non-linearly because the number of possible interactions between components rises far faster than the number of components — doubling the parts can more than double the ways they can interact.",2);
      if(/what is|define|software engineering|meaning/.test(t)) return grounded("Software engineering is the disciplined application of engineering principles to building and maintaining software — balancing cost, time and quality, across the whole product rather than just the code.",1);
      return grounded("Good question. Based on this chapter’s material: software engineering is about applying disciplined, repeatable practice to building reliable software at scale. Could you point me to the slide or term you’d like me to expand on?",1);
    }
  };
})();
