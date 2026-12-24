const STORAGE="eunomia.teacher.results.v1";
const papers=[
  {id:"P-1042",student:"Aarav Kumar",roll:"21CS042",subject:"Computer Networks",exam:"B.Tech - Mid Term",pdf:"0a4b1d69-a717-401f-80a4-9f2665ef62e5.pdf",answerKey:"sample_answer_key.txt",status:"not_started"},
  {id:"P-1045",student:"Meera Nair",roll:"21CS045",subject:"Computer Networks",exam:"B.Tech - Mid Term",pdf:"sample_student_script.pdf",answerKey:"sample_answer_key.txt",status:"in_progress"},
  {id:"P-1048",student:"Rahul Singh",roll:"21CS048",subject:"Computer Networks",exam:"B.Tech - Mid Term",pdf:"sample_student_script.pdf",answerKey:"sample_answer_key.txt",status:"completed"},
  {id:"P-1051",student:"Diya Patel",roll:"21CS051",subject:"Operating Systems",exam:"B.Tech - Mid Term",pdf:"bad-handwriting.pdf",answerKey:"sample_answer_key.txt",status:"not_started"}
];

function load(){try{return JSON.parse(localStorage.getItem(STORAGE)||"{}")}catch{return{}}}
let results=load();
function state(p){if(!results[p.id])results[p.id]={status:p.status,questions:{},submittedAt:null};return results[p.id]}
function save(){localStorage.setItem(STORAGE,JSON.stringify(results))}
function label(s){return s==="completed"?"Completed":s==="in_progress"?"In progress":"Pending"}

function render(){
  const counts={not_started:0,in_progress:0,completed:0};
  papers.forEach(p=>counts[state(p).status||p.status]++);
  document.getElementById("allocatedCount").textContent=papers.length;
  document.getElementById("pendingCount").textContent=counts.not_started;
  document.getElementById("progressCount").textContent=counts.in_progress;
  document.getElementById("completedCount").textContent=counts.completed;
  const search=document.getElementById("searchInput").value.trim().toLowerCase();
  const filter=document.getElementById("statusFilter").value;
  const rows=papers.filter(p=>{
    const s=state(p).status||p.status;
    return(filter==="all"||s===filter)&&(!search||`${p.student} ${p.roll} ${p.subject} ${p.id}`.toLowerCase().includes(search));
  });
  document.getElementById("paperList").innerHTML=rows.length?rows.map(p=>{
    const s=state(p).status||p.status,initials=p.student.split(" ").map(n=>n[0]).join("");
    return `<article class="paper-row" data-id="${p.id}">
      <div class="paper-name"><span class="paper-avatar">${initials}</span><div><strong>${p.student}</strong><small>${p.roll} · ${p.id}</small></div></div>
      <div class="subject">${p.subject}<br><small>${p.exam}</small></div>
      <span class="status ${s}">${label(s)}</span><strong>${Object.keys(state(p).questions).length} evaluated</strong><span class="open">${s==="completed"?"View":"Evaluate"} →</span>
    </article>`;
  }).join(""):`<div class="empty">No answer sheets match this filter.</div>`;
  document.querySelectorAll(".paper-row").forEach(row=>row.addEventListener("click",()=>{
    const p=papers.find(x=>x.id===row.dataset.id),s=state(p);
    if(s.status==="not_started")s.status="in_progress";
    save();
    location.href=`/evaluator/?teacher=1&paper=${encodeURIComponent(p.id)}&pdf=${encodeURIComponent(p.pdf)}&key=${encodeURIComponent(p.answerKey)}`;
  }));
}
document.getElementById("searchInput").addEventListener("input",render);
document.getElementById("statusFilter").addEventListener("change",render);
document.getElementById("completedNav").addEventListener("click",()=>{document.getElementById("statusFilter").value="completed";render()});
render();
