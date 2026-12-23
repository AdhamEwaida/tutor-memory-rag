(function recallClient(){
"use strict"
const $=s=>document.querySelector(s), app=$("#app"), dialog=$("dialog")
const voice=createVoiceControls()
const path={
    mic:"M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 10v2a7 7 0 0 0 14 0v-2m-7 9v3m-4 0h8",
    speaker:"M3 9h4l5-4v14l-5-4H3ZM16 8q4 4 0 8m3-11q7 7 0 14",
    arrow:"M4 12h16m-6-6 6 6-6 6",back:"M20 12H4m6 6-6-6 6-6",down:"M6 9l6 6 6-6",
    goal:"M21 12a9 9 0 1 1-9-9m5 9a5 5 0 1 1-5-5m0 5L22 2m-5 0v5h5",
    book:"M12 6Q8 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
    sparkle:"M9 4Q10 12 17 13Q10 14 9 22Q8 14 1 13Q8 12 9 4M19 2v7m-3-3h6",
    clock:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
    chat:"M21 12a9 9 0 0 1-13 8l-6 2 2-6a9 9 0 1 1 17-4M8 10h8m-8 4h5",
    check:"M4 12l5 5L20 6", chart:"M4 5v15h16M8 16v-4m5 4V7m5 9V3",
    info:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.1"
}
const ic=k=>`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${path[k]}"/></svg>`
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))
const btn=(key,label,style="")=>`<button type="button" data-a="${key}" class="${style}">${label}</button>`
const sym=(k,c="")=>`<span class="symbol ${c}">${ic(k)}</span>`
let deviceReady=false
let config,learner="sara",plan,topic="",turns=[],review,view="plan",pending=false,notice
const historyKey=()=>"recall:v1:"+learner
function history(){
    try{return JSON.parse(localStorage.getItem(historyKey())||"[]")}catch{return []}
}
function toast(t){
    if(dialog.open){$("#err").textContent=t;return}
    const node=$("#toast")
    node.textContent=t;node.hidden=false
    clearTimeout(notice);notice=setTimeout(()=>node.hidden=true,4800)
}
  function accessHeaders() {
    const key = sessionStorage.getItem("recall:live") || "";
    return key ? { "X-Recall-Access": key } : {};
  }
  async function getConfig() {
    return fetch("/api/demo", { headers: accessHeaders() }).then((r) => r.json());
  }
  async function api(action, extra = {}) {
    const response=await fetch("/api/tutor",{method:"POST",headers: { "Content-Type": "application/json", ...accessHeaders() },
        body:JSON.stringify({learner,history:history(),topic,action,lesson:plan?.lesson.id||"",...extra})})
    if(!response.ok) throw Error("Could not complete this step. Check the entry or reset this demo learner.")
    const payload=await response.json()
    return ["ask","turn"].includes(action)?enhance(payload):payload
}
function modal(title,body){
    voice.stop()
    $("#modal-title").textContent=title
    $("#err").textContent=""
    $("#modal").innerHTML=body
    dialog.showModal()
    dialog.scrollTop=0
}
dialog.addEventListener("close",()=>{if(!dialog.open)$("#modal").replaceChildren()})
function picker(){
    const p=plan.profile
    $("#nav").innerHTML=btn("log",ic("clock")+" History") + (config.bedrock_authorized ? btn("lock",ic("check")+" Live AI on","active") : config.bedrock_configured ? btn("unlock",ic("sparkle")+" Enable live AI","enable") : "")
    $("#tools").innerHTML=`<label class="id"><span class="avatar ${p.id}"></span><span>${p.name}</span>${ic("down")}
    <select aria-label="Switch synthetic learner">${config.learners.map(l=>`<option value="${l.id}" ${l.id===learner?"selected":""}>${l.name} · ${l.level}</option>`).join("")}</select></label>`
    $("select").onchange=async e=>{
        const next=e.target.value
        voice.stop()
        e.target.value=learner
        if(pending)return
        if(view!=="plan"&&!confirm("Discard this unsaved practice and switch learners?"))return
        await guarded(()=>load("",next))
    }
}
function step(icon,heading,body,color=""){
    return `<div class="step">${sym(icon,color)}<div><strong>${heading}</strong><p>${body}</p></div></div>`
}
function evidence(){
    const l=plan.lesson,mem=plan.memories[0],p=plan.profile
    return `<section class="box"><div class="line"><h2>Why this lesson?</h2>${btn("trace","View sources "+ic("arrow"))}</div>
    ${mem?step("chat","From your practice",`<q>${esc(mem.excerpt)}</q>${esc(mem.note)}`):step("chat","Starting point",p.sessions.length?"No past practice matched this topic.":"Your goal and level guide this first suggestion.")}
    ${step("goal",config.skills[l.skill],esc(l.rule),"sun")}</section>`
}
function progress(){
    return `<div class="box"><div class="line"><h2>Skill progress</h2>${ic("chart")}</div>
    ${Object.entries(plan.scores).sort((a,b)=>a[1]-b[1]).map(([k,v])=>`<div class="signal ${k===plan.lesson.skill?'focus':''}"><div class="line"><span>${config.skills[k]}</span><span>${v}<small> / 100</small></span></div><div class="meter"><i style="width:${v}%"></i></div></div>`).join("")||`<p class="small topicline">Complete a practice to record your first signal.</p>`}
    <p class="note">Estimates based on practice, not official grades.</p></div>`
}
function sessions(all=false){
    const list=[...plan.profile.sessions].reverse()
    return `<div class="${all?"":"box"}"><div class="line"><h3>${all?"Activity log":"Recent practice"}</h3><span class="sessions">${list.length} sessions</span></div>
    <div class="timeline">${list.slice(0,all?list.length:3).map(s=>`<div class="item"><b>${config.skills[s.skill]}</b><p>${s.id} · ${s.minutes?s.minutes+" min · Sample":s.words+" words · Saved here"}</p>${all?`<p><q>${esc(s.excerpt)}</q></p><p>${esc(s.note)}</p>`:""}</div>`).join("")||'<p class="small">No history yet.</p>'}</div>
    ${!all&&list.length?`<div class="actions topicline">${btn("log","See activity "+ic("arrow"))}</div>`:""}</div>`
}
function home(){
    voice.stop();view="plan";picker()
    const l=plan.lesson,p=plan.profile
    app.innerHTML=`<div class="intro line"><div><h1>${p.sessions.length?"Welcome back":"Welcome"}, ${p.name.split(" ")[0]}!</h1>
    <p>${p.goal}</p></div>${btn("memory",ic("chat")+" Ask your tutor","askTutor")}</div>
    <section class="hero"><div class="kicker">${ic("sparkle")} Recommended for you</div><h2>${l.title}</h2>
    <div class="tags">${l.mode}<i></i>3 questions<i></i>${p.level} English</div>
    <div class="actions">${btn("voice",ic("mic")+" Voice practice","btn")}${btn("start","Text practice","btn soft")}${btn("topic","Change topic","change")}</div></section>
    ${topic?`<div class="line topicline"><span class="small" style="overflow-wrap:anywhere">Topic · ${esc(topic)}</span>${btn("clear","Clear")}</div>`:""}
    <div class="grid dashboard">${evidence()}${progress()}</div>`
}
async function load(q="",who=learner){
    const result=await api("plan",{learner:who,topic:q,history:JSON.parse(localStorage.getItem("recall:v1:"+who)||"[]")})
    plan=result;learner=who;topic=q;turns=[];review=null
    home();window.scrollTo(0,0)
}
function sources(){
    const l=plan.lesson
    modal("Retrieval trace",`<p>Search first filters by learner, then ranks personal memories and shared lessons separately.</p>
    <div class="kicker topicline">Profile · ${learner}</div><p>${plan.profile.goal} · ${plan.profile.interest}</p>
    <div class="kicker topicline">Memory · ${plan.memories.length} retrieved</div>
    ${plan.memories.map(m=>`<div class="trace"><b>${m.id} · ${config.skills[m.skill]}</b><p>${esc(m.excerpt)}</p><small>Rank score ${m.score} · ${esc(m.matches.join(", ")||"Topic or skill match")}</small></div>`).join("")||"<p>No prior evidence.</p>"}
    <div class="kicker topicline">Lessons · top 3 of ${config.lessonCount}</div>
    ${[l,...plan.alternatives].map(x=>`<div class="trace line"><span>${x.id} · ${x.title}</span><b>${x.score.toFixed(2)}</b></div>`).join("")}
    <p class="note">Winning score · ${Object.entries(l.signals).map(([k,v])=>`${k} ${v}`).join(" · ")}. Ranking units, not percentages.</p>
    <details><summary>What would the voice tutor receive?</summary><pre id="brief">Preparing the session context…</pre></details>`)
    return api("brief").then(r=>{if($("#brief"))$("#brief").textContent=r.context})
}
function followup(r){
    if (r.engine === "Guided - live AI unavailable") return '<p class="note">Live follow-up unavailable. The guidance above still uses your lesson and practice.</p>';
    if(!r.followup)return ""
    return `<div class="callout"><b>Follow-up · ${esc(r.engine)}</b><br>${esc(r.followup)}</div>`
}
function qa(){
    const popup=view==="plan"
    return `<section class="${popup?"":"box"}">${popup?"":`<h3>${ic("chat")} Ask your tutor</h3>`}<p class="small">Look up a past session or another lesson.</p>
    <form class="topic" id="ask"><input aria-label="Question for tutor" placeholder="What did I miss last time?" required maxlength="400" minlength="2"><button class="btn light">Ask</button></form>
    <div class="actions topicline">${learner==="sara"?btn("wait","Ask about wait times"):""}${btn("recall","Recall my last session")}${btn("hint","Show an example")}</div><div id="reply" role="status"></div></section>`
}
async function ask(text){
    const node=dialog.open?$("#modal #reply"):$("#app #reply")
    node.innerHTML='<p class="small">Retrieving evidence…</p>'
    let r
    try {r=await api("ask",{text})}catch(err){node.textContent="";throw err}
    node.innerHTML=`<div class="answer small">${esc(text)}</div><div class="question small">${esc(r.text)}</div>${followup(r)}<p class="note">Sources · ${r.sources.join(" + ")||"No source"}</p>`
    if(r.engine==="Guided - live AI unavailable"){
        const retry=document.createElement("button")
        retry.textContent="Retry live follow-up"
        retry.onclick=()=>guarded(()=>ask(text))
        node.append(retry)
    }
}
function voicePractice(){
    view="voice"
    const n=turns.length, l=plan.lesson, last=turns[n-1], done=n===3
    const follow=!done && last?.followup && !turns.some(t=>t.prompt===last.followup)
    const question=done?"Ready to review?":follow?last.followup:l.steps[n][0]
    const name=plan.profile.name.split(" ")[0]
    const intro=`Hi ${name}. Let's practice ${config.skills[l.skill].toLowerCase()}.`
    const feedback=!last?intro:last.check.hit?`Good work! You used “${last.check.signal}”.`:last.check.feedback
    const prompt=done?"That’s all three questions. Let’s review your practice.":question
    const source=follow?last.engine:"Guided practice"
    app.innerHTML=`<div class="topline voiceTop">${btn("leave",ic("back")+" My plan")}<span class="goal">Voice practice · ${plan.profile.level}</span></div>
      <section class="box" id="voice">
        <div class="line"><span class="kicker">${l.mode}</span><span class="small">${done?"Complete":`Question ${n+1} of 3`}</span></div>
        <div class="voiceSteps" aria-hidden="true">${[0,1,2].map(i=>`<i class="${i<=n?'filled':''}"></i>`).join("")}</div>
        <div class="soundwave" aria-hidden="true">${[8,14,24,16,30,44,22,32,48,34,18,26,14,8].map((h,i)=>`<i style="height:${h}px;animation-delay:-${i*83}ms"></i>`).join("")}</div>
        <p>${esc(feedback)}</p><h1>${esc(question)}</h1>
        ${follow?`<small>Follow-up · ${esc(source)}</small>`:""}
        <div class="actions voiceActions">
          ${done?btn("review","Review practice "+ic("arrow"),"btn"):`<button id="listen" type="button" class="btn">${ic("mic")}<span>Tap to speak</span></button>`}
          <button id="replay" type="button" class="btn light">${ic("speaker")}<span>Listen again</span></button>
        </div>
        <div id="voiceStatus" role="status"></div>
        ${done?"":`<form id="spoken">
          <textarea id="voiceText" aria-label="Your answer" required minlength="2" maxlength="400" placeholder="Speak or type your answer in English…"></textarea>
          <div class="line">${!follow?btn("sample","Use example"):`<span class="small">English · US</span>`}<button id="voiceSend" class="btn">Send answer ${ic("arrow")}</button></div>
        </form>
        <p class="note">${voice.canListen?"Your browser may send audio to its speech service.":"Mic input unavailable here. Try Chrome or keyboard dictation."} Recall receives the text you send. Use fictional details.</p>`}
      </section>`
    window.scrollTo(0,0)
    voice.bind(`${feedback} ${prompt}`)
}
async function submitVoice(answer){
    if(answer.length<2)return toast("Speak or type a short answer first.")
    const prompt=$("#voice h1").textContent
    voice.stop()
    voice.state("Checking your answer…","waiting")
    try{
        const output=await api("turn",{index:turns.length,text:answer})
        turns.push({...output,answer,prompt})
        voicePractice()
    }catch(err){
        voice.state("Couldn’t send. Your answer is still here. Try again.")
        throw err
    }
}
function practice(){
    view="practice"
    const l=plan.lesson,n=turns.length
    app.innerHTML=`<div class="topline">${btn("leave",ic("back")+" My plan")}<span class="goal">Practice · ${plan.profile.level}</span></div>
    <div class="grid"><section class="box session"><div class="kicker">${l.mode} · ${config.skills[l.skill]}</div><h2>${l.title}</h2>
    ${deviceReady && !config.local_model && !config.bedrock_authorized ?'<label class="small"><input style="width:auto" type="checkbox" id="device" '+(sessionStorage.getItem("recall:device")==="yes"?"checked":"")+'> Use on-device follow-up questions</label>':""}
    <div id="thread"></div><div id="prompt"></div></section>
    <aside class="stack">${qa()}${evidence()}</aside></div>`
    if($("#device"))$("#device").onchange=e=>sessionStorage.setItem("recall:device",e.target.checked?"yes":"no")
    updateThread()
    window.scrollTo(0,0)
}
function updateThread(){
    const l=plan.lesson,n=turns.length
    $("#thread").innerHTML=turns.map((x,i)=>`<div class="question">${l.steps[i][0]}</div><div class="answer">${esc(x.answer)}</div><div class="small">${esc(x.text)}</div>${followup(x)}<small>Sources · ${x.sources.join(" + ")}</small>`).join("")
    $("#prompt").innerHTML=n<3?`<div class="question"><b>Question ${n+1} of 3</b><p>${l.steps[n][0]}</p></div>
    <form id="answer"><textarea minlength="2" maxlength="400" required aria-label="Practice answer" placeholder="Reply in English…"></textarea><div class="actions">
    <button class="btn">Send answer ${ic("arrow")}</button>${btn("sample","Use example")}${btn("simulate","Run sample session","end")}</div></form>
    <p class="note">Only use fictional details. Examples are for testing the demo.</p>`:`<div class="actions topicline">${btn("review","Review my practice","btn")}</div>`
    if(n)$("#prompt").scrollIntoView({block:"nearest"})
}
async function submit(){
    const answer=$("textarea").value.trim()
    if(answer.length<2)return toast("Write a short answer first.")
    const submitButton=$("#answer button")
    submitButton.textContent="Reviewing…"
    let output
    try{output=await api("turn",{index:turns.length,text:answer})}
    finally{submitButton.textContent="Send answer"}
    turns.push({...output,answer});updateThread()

}
async function analyze(samples=false){
    voice.stop()
    const l=plan.lesson,answers=samples?l.steps.map(s=>s[1]):turns.map(r=>r.answer)
    review=await api("review",{answers});view="review"
    const r=review,k=l.skill
    app.innerHTML=`<div class="topline">${btn("discard",ic("back")+" Discard practice")}<span class="goal">Review before saving</span></div>
    <div class="grid"><div class="box review"><div class="kicker">${samples?"Sample answers":"Your practice"} · ${l.id}</div><h1>${r.summary.hits} of 3 target patterns found</h1>
    <p>${r.summary.words} words · ${config.skills[k]} · Text checks only</p>
    ${r.summary.checks.map((x,i)=>step(x.hit?"check":"info",esc(answers[i]),esc(x.feedback),x.hit?"":"sun")).join("")}
    <p class="note">These checks may miss valid answers or match imperfect ones. No pronunciation or fluency grade is inferred.</p></div>
    <div class="stack"><div class="box"><h2>What changes?</h2>
    <p class="small topicline">${config.skills[k]}</p><div class="bar big">${r.before.scores[k]??"New"} ${ic("arrow")} ${r.after.scores[k]}</div>
    <p class="small">Next recommended lesson</p><h3>${r.after.lesson.title}</h3><p class="small">${esc(r.after.why[0])}</p>
    <div class="callout">Saving will add this practice to ${plan.profile.name.split(" ")[0]}'s demo history in this browser. Your topic filter will clear.</div>
    ${btn("save","Save & update plan "+ic("arrow"),"btn")}</div></div></div>`
    window.scrollTo(0,0)
}
async function guarded(fn){
    if(pending)return
    pending=true
    document.body.setAttribute("aria-busy","true")
    const el=document.activeElement
    if(el?.tagName==="BUTTON")el.disabled=true
    try{await fn()}catch(e){toast(e.message||"Please try again.")}finally{
        if(el?.tagName==="BUTTON")el.disabled=false
        pending=false; document.body.removeAttribute("aria-busy")
    }
}
  const actions = {
    unlock: () => modal("Live AI access", '<p>Use the private demo code to enable real Bedrock follow-up questions. Only enter fictional learner data.</p><form id="liveAccess"><input aria-label="Demo access code" type="password" maxlength="128" required autocomplete="off"><button class="btn">Enable live AI</button></form>'),
    lock: async () => {
      sessionStorage.removeItem("recall:live");
      config = await getConfig();
      picker();
    },
    close:()=>dialog.close(),
    home:()=>actions.leave(),
    memory:()=>{
        modal("Ask your tutor",qa())
        return actions[learner==="sara"?"wait":plan.profile.sessions.length?"recall":"hint"]()
    },
    help:()=>modal("Try the demo",`
    ${step("chat","Ask your tutor","With Sara selected, open Ask your tutor to recall her earlier comment about wait times.")}
    ${step("goal","Try a lesson","Choose Voice practice to hear the tutor and speak. For a quick walkthrough, choose Text practice and Run sample session.","sun")}
    ${step("chart","See what changes","Save the session to update the recommendation. Switch learners to compare their plans.","blue")}
    <p class="note">Use fictional details only. Practice is saved in this browser and sent to the server for each calculation. Guided mode uses prepared responses. Live AI generates follow-up questions for invited reviewers.</p>`),
    log:()=>modal("Practice history",sessions(true)),trace:sources,
    topic:()=>modal("Change practice topic",`<p>Search the lesson library in English or try Arabic keywords like سفر. Your goal stays the same.</p><form id="topic" class="topic"><input aria-label="Practice topic" value="${esc(topic)}" maxlength="160" required placeholder="e.g. travel, interview, negotiation"><button class="btn">Find lesson</button></form><div class="actions topicline">${["Travel","Job interview","Client meeting"].map((x,i)=>btn("q"+i,x,"btn light")).join("")}</div>`),
    clear:()=>load(),start:practice,voice:voicePractice,
    leave:()=>{if(!turns.length||confirm("Leave without saving?")){turns=[];home();window.scrollTo(0,0)}},
    discard:()=>{turns=[];home();window.scrollTo(0,0)},
    wait:()=>ask("What did I say about wait times?"),recall:()=>ask("What happened in my last session?"),hint:()=>ask("Please give me an example"),
    sample:()=>{voice.stop();$("textarea").value=plan.lesson.steps[turns.length][1];$("textarea").focus()},
    simulate:()=>{if(!turns.length||confirm("Replace the current answers with sample answers?"))return analyze(true)},
    review:()=>analyze(),
    save:async()=>{
        const records=history()
        if(records.length>=25)return toast("Demo limit reached. Reset the learner to start again.")
        records.push(review.record)
        localStorage.setItem(historyKey(),JSON.stringify(records))
        plan={profile:{...plan.profile,sessions:[...plan.profile.sessions,{...review.summary,id:"Practice "+records.length}]},...review.after}
        topic="";turns=[];review=null;home();window.scrollTo(0,0);toast("Practice saved. Your plan is up to date.")
    },
    reset:()=>modal("Reset this learner?",`<p>Remove saved practice for ${plan.profile.name} on this browser and restore the synthetic history. Other learners will stay unchanged.</p><div class="actions topicline">${btn("confirmReset","Reset learner","btn")}${btn("close","Cancel")}</div>`),
    confirmReset:()=>{dialog.close();localStorage.removeItem(historyKey());return load()}
}
;["Travel","Job interview","Client meeting"].forEach((s,i)=>actions["q"+i]=()=>{dialog.close();return load(s)})
document.addEventListener("click",e=>{
    const el=e.target.closest("[data-a]")
    if(el&&plan){e.preventDefault();guarded(actions[el.dataset.a])}
})
document.addEventListener("submit",e=>{
    e.preventDefault()
    const id=e.target.id,text=e.target.querySelector("input,textarea").value.trim()
    guarded(async()=>{
              if (id === "liveAccess") {
        sessionStorage.setItem("recall:live", text);
        config = await getConfig();
        if (!config.bedrock_authorized) {
          sessionStorage.removeItem("recall:live");
          return toast("Invalid or expired demo access code.");
        }
        dialog.close();
        picker();
        return toast("Live Bedrock AI enabled.");
      }
      if (id === "spoken") return submitVoice(text);
      if (id === "answer") return submit();
        if(id==="ask")return ask(text)
        if(id==="topic"){dialog.close();return load(text)}
    })
})
modelAvailable().then(x=>deviceReady=x)
  getConfig().then(c=>{config=c;return load()}).catch(()=>{
    app.innerHTML='<div class="box">Unable to load the demo. <a href="/">Retry</a></div>'
})
})()
