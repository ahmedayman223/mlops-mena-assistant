const el = id=>document.getElementById(id);
const input=document.querySelector('textarea');
const form=document.querySelector('form');
let ar=false, pending=false;

function refresh(){
  document.documentElement.lang=ar?'ar':'en';
  document.documentElement.dir=ar?'rtl':'ltr';
  el('language').textContent=ar?'English':'العربية';
  el('clear').textContent=ar?'＋ محادثة جديدة':'＋ New chat';
  document.querySelector('h1').textContent=ar?'اسأل مينا':'Ask MENA';
  el('hint').textContent=ar?'اسأل عن المجتمع والكورسات ومسارات التعلّم وشوف مصدر كل إجابة.':'Explore the community, courses and roadmaps with cited answers.';
  input.placeholder=ar?'اسأل عن مجتمع MLOps MENA…':'Ask about MLOps MENA…';
  el('mode').textContent=ar?'إجابات موثّقة من الدليل':'Answers with source excerpts';
  el('source').textContent=ar?'قنوات التواصل':'Community channels';
  el('snapshot').textContent=ar?'قاعدة معرفة المجتمع · ديسمبر 2026':'Community knowledge base · December 2026';
  el('examples').replaceChildren();
  const examples=ar?['أبدأ بأنهي roadmap؟','مين قدّم KRAG؟','كام سعر FDE؟']:['Which roadmap should I start with?','Who presented KRAG?','What does FDE cost?'];
  for(const q of examples){
    const b=document.createElement('button');
    b.textContent=q;
    b.onclick=()=>{input.value=q;form.requestSubmit()};
    el('examples').append(b);
  }
}
function bubble(text,kind){
  const box=document.createElement('div');
  box.className=kind;
  box.dir='auto';
  box.textContent=text;
  el('log').append(box);
  return box;
}
async function ask(question){
  const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question})});
  if(!r.ok) throw new Error();
  return r.json();
}
form.onsubmit=async event=>{
  event.preventDefault();
  const q=input.value.trim();
  if(pending||!/[a-z0-9ء-ي]/i.test(q)) return;
  pending=true;
  el('clear').disabled=true;
  form.querySelector('button').disabled=true;
  document.body.classList.add('talk');
  input.value='';
  bubble(q,'question');
  const wait=bubble(ar?'ببحث في الملف…':'Searching the PDF…','reply');
  try{
    const result=await ask(q);
    for(const a of result.answers){
      const box=bubble(a.text,'reply');
      if(!a.pages.length) continue;
      const details=document.createElement('details');
      const summary=document.createElement('summary');
      summary.dir='ltr';
      summary.textContent=a.section+' · PDF '+a.pages.join('–');
      const excerpt=document.createElement('blockquote');
      excerpt.dir='auto';
      excerpt.textContent=a.evidence;
      details.append(summary,excerpt);
      box.append(details);
    }
  }catch{
    bubble(ar?'الخدمة غير متاحة دلوقتي. جرّب تاني.':'The service is busy or unavailable. Please retry.','reply');
    if(!input.value) input.value=q;
  }finally{
    wait.remove();
    pending=false;
    el('clear').disabled=false;
    form.querySelector('button').disabled=false;
    window.scrollTo(0,document.body.scrollHeight);
  }
};
el('language').onclick=()=>{ar=!ar;refresh()};
el('clear').onclick=()=>{document.body.classList.remove('talk');el('log').replaceChildren();input.value='';input.focus()};
input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}};
refresh();
el('source').onclick=()=>{
  if(pending) return;
  input.value=ar?'ايه قنوات التواصل؟ ازاي اتواصل معاكم؟':'Community channels? Contact email?';
  form.requestSubmit();
};
