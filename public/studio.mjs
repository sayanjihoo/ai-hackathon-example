import {lessons} from './lessons.mjs';
const $ = id => document.getElementById(id);
const ui = {
 ru:['Практикум','Своя задача с ИИ','Мастерская решений','Ход решения','Следующий шаг','Проверить','Ты разобрал задачу','Ты выбрал метод и самостоятельно проверил результат.','Следующая задача','Заново','Введи число'],
 kk:['Жаттығу','ЖИ-мен өз есебіңді талдау','Есеп шеберханасы','Шешу барысы','Келесі қадам','Тексеру','Есепті шешіп шықтың','Әдісті таңдап, нәтижені өзің тексердің.','Келесі есеп','Қайта бастау','Санды енгіз']
};
let lang='ru',topic=0;
const fresh=()=>({step:0,choice:null,correct:false,entry:'',retry:false});
const states=lessons.map(fresh);
function draw(key){
 const c=$('drawing'),g=c.getContext('2d');g.clearRect(0,0,880,336);
 g.strokeStyle='#dcf8a1';g.fillStyle='#efffd1';g.lineWidth=5;g.lineJoin='round';g.lineCap='round';g.font='28px monospace';g.textAlign='center';
 function line(...pts){g.beginPath();g.moveTo(...pts[0]);for(const p of pts.slice(1))g.lineTo(...p);g.stroke()}
 function label(t,x,y){g.fillText(t,x,y)}
 function dot(x,y,r=7){g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill()}
 if(key==='physics'){
  line([88,175],[215,175],[215,102],[313,102]);line([215,175],[215,244],[313,244]);g.strokeRect(313,83,105,38);g.strokeRect(313,225,105,38);line([418,102],[495,102],[495,244],[418,244]);line([495,175],[585,175]);g.strokeRect(585,156,110,38);line([695,175],[784,175]);[88,215,495,784].forEach(x=>dot(x,175));label('6 Ω',365,66);label('12 Ω',365,305);label('5 Ω',640,138)
 }else if(key==='informatics'){
  const p=[[140,169],[425,61],[425,275],[735,169]];for(const [a,b] of [[0,1],[0,2],[1,3],[2,3]])line(p[a],p[b]);
  p.forEach(([x,y],i)=>{g.fillStyle='#d9f79e';dot(x,y,26);g.fillStyle='#243c23';label('ABCD'[i],x,y+10)});g.fillStyle='#efffd1';[['2',275,92],['5',275,257],['9',585,92],['2',585,257]].forEach(v=>label(...v));
 }else if(key==='math'){
  for(const [x,y,t] of [[85,165,'100 ₸'],[342,85,'+20%'],[610,160,'−20%']]){g.strokeRect(x,y,162,71);label(t,x+81,y+46)}
  line([248,185],[301,185],[301,118],[336,118]);line([507,118],[562,118],[562,194],[602,194]);
 }else{
  for(const x of [220,520]){line([x,85],[x+14,258],[x+145,258],[x+160,85]);const y=x===220?145:187;g.fillStyle='#accf76';g.fillRect(x+18,y,123,250-y);g.fillStyle='#efffd1';for(let k=0;k<9;k++)dot(x+27+(k%5)*21,235-Math.floor(k/5)*18,4)}
  line([415,170],[481,170],[464,156]);line([481,170],[464,184]);label('−30 g',596,66);
 }
 c.setAttribute('aria-label', key==='informatics'?'A–B: 2, B–D: 9, A–C: 5, C–D: 2':lessons[topic][lang][1]);c.setAttribute('role','img')
}
function btn(text,action){const b=document.createElement('button');b.type='button';b.className='option';b.textContent=text;b.onclick=action;return b}
function render(focus=false){
 document.getElementById('labLink').textContent=lang==='kk'?'Тәсілді жаңа есепте қолдану ↗':'Практика переноса ↗';
 const u=ui[lang],l=lessons[topic],t=l[lang],s=states[topic];
 $('practiceTab').textContent=u[0];$('customTab').textContent=u[1];$('studioTitle').textContent=u[2];
 $('topics').replaceChildren(...lessons.map((item,i)=>{const b=btn(item[lang][0],()=>{topic=i;render()});b.className='';b.setAttribute('aria-pressed',String(i===topic));return b}));
 $('subjectLabel').textContent=t[0];$('lessonTitle').textContent=t[1];$('story').textContent=t[2];draw(l.key);
 $('coachTag').textContent=u[3];$('count').textContent=Math.min(s.step+1,3)+' / 3';document.querySelector('.meter i').style.width=(Math.min(s.step+1,3)*100/3)+'%';
 const q=$('ask'),a=$('advance'),feedback=$('feedback'),box=$('choices');feedback.textContent='';box.replaceChildren();a.hidden=true;
 if(s.step<2){
  const offset=3+s.step*3;q.textContent=t[offset];
  box.replaceChildren(...t[offset+1].map((v,i)=>{const b=btn(v,()=>{s.choice=i;s.correct=i===l.answers[s.step];render();if(s.correct)a.focus();else box.children[i].focus()});b.setAttribute('aria-pressed',String(i===s.choice));return b}));
  if(s.choice!==null)feedback.textContent=t[offset+2][s.choice];
  if(s.correct){a.hidden=false;a.textContent=u[4];a.onclick=()=>{s.step++;s.choice=null;s.correct=false;render(true)}}
 }else if(s.step===2){
  q.textContent=t[9];const f=document.createElement('form'),input=document.createElement('input'),b=document.createElement('button');input.inputMode='decimal';input.required=true;input.value=s.entry;input.placeholder=u[10];input.setAttribute('aria-labelledby','ask');input.oninput=()=>{s.entry=input.value};b.className='primary';b.textContent=u[5];f.append(input,b);box.append(f);
  if(s.retry)feedback.textContent=t[10];f.onsubmit=e=>{e.preventDefault();const v=s.entry.trim().replace(',','.');if(/^\d+(?:\.\d+)?$/.test(v)&&Number(v)===l.value)s.step=3;else s.retry=true;render(true)};
 }else{
  q.textContent=u[6];feedback.textContent=u[7];a.hidden=false;a.textContent=u[8];a.onclick=()=>{topic=(topic+1)%lessons.length;render(true)};box.append(btn(u[9],()=>{states[topic]=fresh();render(true)}));
 }
 if(focus){q.tabIndex=-1;q.focus()}
}
function mode(practice){$('studio').hidden=!practice;$('custom').hidden=practice;$('practiceTab').setAttribute('aria-pressed',practice);$('customTab').setAttribute('aria-pressed',!practice)}
$('practiceTab').onclick=()=>mode(true);$('customTab').onclick=()=>mode(false);
document.querySelectorAll('[data-lang]').forEach(b=>b.addEventListener('click',()=>{lang=b.dataset.lang;render()}));
render();
