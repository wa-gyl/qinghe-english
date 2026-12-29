<script setup lang="ts">
import FoxBuddy from './FoxBuddy.vue'
import {computed,onUnmounted,ref,watch} from 'vue'
import {ArrowRight,BookOpen,CalendarDays,CheckCircle2,ChevronRight,ClipboardCheck,FileText,GraduationCap,Layers,MessageCircle,NotebookPen,Play,Plus,UserRound} from 'lucide-vue-next'
type Person={name:string,role:string}
type Paper={id:string,title:string,due:string,submitted:string,published:string,category:string}
type Deck={id:string,filename:string,position:number|null}
const p=defineProps<{
 junior:boolean,me:Person & {people:Person[],rooms:unknown[]},room?:{id:string,name:string,permissions?:string[]},members:Person[],
 items?:Paper[],rows?:{id:string,submitted:string,version:number}[],epoch:number,api:(url:string)=>Promise<any>,
 messages?:number,leaves?:number,reviews?:number,applications?:Record<string,string>[],
 overview?:{id:string,name:string,teachers:string,lessons:number,taught:number,unit:string}[],
 report?:{name:string,period:string,completion:number|null,assigned:number,submitted:number,tip:string,trend:{title:string,average:number|null}[]}
}>()
const emit=defineEmits(['visit','action'])
const admin=p.me.role==='admin',student=p.me.role==='student',teacher=p.me.role==='teacher'
const now=ref(Date.now())
const clock=setInterval(()=>now.value=Date.now(),30000)
onUnmounted(()=>clearInterval(clock))
const publish=computed(()=>p.room?.permissions?.includes('publish'))
const grade=computed(()=>p.room?.permissions?.includes('grade'))
const deck=ref<Deck>()
const deckError=ref(false)
watch(()=>p.epoch,async(_,__,cancel)=>{
 if(!p.room||!(student||publish.value))return
 let stale=false
 cancel(()=>stale=true)
 deckError.value=false
 try{
  const list:Deck[]=await p.api('classes/'+p.room.id+'/decks')
  if(!stale)deck.value=list.find(x=>student&&x.position!=null)??list[0]
 }catch{if(!stale)deckError.value=true}
},{immediate:true})
const count=(role:string)=>p.me.people.filter(m=>m.role===role).length
const stats=computed(()=>[
 [Layers,'教学班级',p.me.rooms.length,'settings'],[UserRound,'教师',count('teacher'),'accounts'],
 [GraduationCap,'学生',count('student'),'accounts'],[ClipboardCheck,'待审批',p.reviews,'reviews']])
const items=computed(()=>p.items??[])
const drafts=computed(()=>items.value.filter(x=>!x.published).slice(0,3))
const pending=computed(()=>p.rows?.filter(x=>x.submitted&&!x.version)??[])
const activity=computed(()=>items.value.filter(x=>x.published).slice(0,5).map(x=>{
 const rows=p.rows?.filter(r=>r.id===x.id)??[]
 return {...x,submitted:rows.filter(r=>r.submitted).length,total:rows.length,waiting:pending.value.filter(r=>r.id===x.id).length}
}))
const tasks=computed(()=>items.value.filter(x=>x.submitted||Date.parse(x.due)>now.value)
 .sort((a,b)=>Number(!!a.submitted)-Number(!!b.submitted)||Date.parse(a.due)-Date.parse(b.due)))
const done=computed(()=>tasks.value.filter(t=>t.submitted).length)
const points=computed(()=>{
 const marks=p.report?.trend.filter(x=>x.average!==null).slice(-7)??[]
 return marks.map((m,i)=>({...m,x:marks.length===1?150:10+i*280/(marks.length-1),y:110-Number(m.average)}))
})
const path=computed(()=>points.value.map(t=>t.x+','+t.y).join(' '))
function due(s:string){return new Date(s).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})}
</script>
<template>
<div class="dashboard">
<template v-if="admin">
 <div class="panel stats">
  <button v-for="[icon,label,n,target] in stats" :key="String(label)" @click="emit('visit',target)"><component :is="icon"/><span>{{label}}</span><strong>{{n??'—'}}</strong></button>
 </div>
 <div class="panel">
  <h2>班级教学进度</h2>
  <div v-if="overview?.length" class="line classes legend"><span>班级</span><span>教师</span><span>最近授课</span><span>教学进度</span></div>
  <button v-for="r in overview" :key="r.id" class="line classes" @click="emit('action','progress',r.id)">
   <strong>{{r.name}}</strong><span>{{r.teachers||'未安排'}}</span><span>{{r.unit||'—'}}</span>
   <span class="meter" v-if="r.lessons"><progress :max="r.lessons" :value="r.taught" :aria-label="r.name+'授课进度'"/>{{Math.round(100*r.taught/r.lessons)}}%</span>
   <small v-else>未关联教材</small>
  </button>
  <button v-if="!me.rooms.length" class="cta" @click="emit('visit','settings')">新建班级</button>
 </div>
 <div class="panel">
  <h2>归属审批<button @click="emit('visit','reviews')">查看全部 <ChevronRight/></button></h2>
  <p v-if="reviews===0">暂无待审批申请</p>
  <button class="line" v-for="x in applications?.slice(0,4)" :key="x.digest||x.id" @click="emit('visit','reviews')">
   <strong>{{x.name}}</strong><span>{{x.child?'绑定 '+x.child:x.room?(x.role==='teacher'?'任教 ':'入班 ')+x.room:'教师申请'}}</span><em>审核</em>
  </button>
 </div>
</template>
<div class="panel" v-else-if="!room">
 <h2>{{teacher?'暂未安排教学班级':student?'加入你的班级':'绑定孩子的学习账号'}}</h2>
 <button class="cta" @click="emit('visit','office')">{{teacher?'申请任教':student?'申请入班':'申请绑定'}}<ArrowRight/></button>
</div>
<template v-else-if="teacher||student">
 <div :class="teacher?'workbench':junior?'kids':'teen'">
  <div v-if="publish||student" class="cover">
   <div v-if="junior&&student" class="fox" role="img" aria-label="小禾戴着耳机读英语书"></div>
   <div class="copy">
    <FoxBuddy v-if="student&&junior" class="hello"/>
    <strong v-else>{{teacher?'最近课件':'AI 英语课堂'}}</strong>
    <h1>{{deck?.filename.replace(/\.pptx?$/i,'')|| (deckError?'查看课件列表':room.name)}}</h1>
    <button class="cta" @click="emit('action','lesson',deck?.id||'')">{{teacher?'打开课件':!deck?'进入课堂':junior?'开始跟读':deck.position!=null?'继续学习':'开始学习'}}<Play v-if="student&&junior" fill="currentColor"/><ArrowRight v-else/></button>
   </div>
  </div>
  <template v-if="teacher">
   <div class="panel todo">
    <h2>待办事项</h2>
    <button v-if="grade" class="line" @click="emit('visit','grading')"><NotebookPen/>待批改作业<strong>{{pending.length}}</strong><ChevronRight/></button>
    <template v-if="members.length">
     <button class="line" @click="emit('visit','inbox')"><MessageCircle/>学生提问<strong>{{(messages??0)-(leaves??0)}}</strong><ChevronRight/></button>
     <button class="line" @click="emit('visit','inbox')"><CalendarDays/>请假申请<strong>{{leaves??0}}</strong><ChevronRight/></button>
    </template>
   </div>
   <div v-if="publish" class="panel">
    <h2>作业动态<button @click="emit('visit','papers')">全部作业 <ChevronRight/></button></h2>
    <p v-if="!activity.length">本班暂无已发布的作业</p>
    <div v-else class="line activity legend"><span>作业名称</span><span>提交进度</span><span>待批改</span></div>
    <button class="line activity" v-for="x in activity" :key="x.id" @click="emit('visit',grade?'grading':'papers')">
     <strong>{{x.title}}</strong><span class="meter"><progress v-if="x.total" :value="x.submitted" :max="x.total" :aria-label="x.title+'提交进度'"/>{{x.submitted}}/{{x.total}}</span><span>{{x.waiting}}</span>
    </button>
   </div>
   <div v-if="publish" class="panel drafts">
    <h2>最近草稿</h2><p v-if="!drafts.length">保存的作业草稿会显示在这里。</p>
    <button v-for="d in drafts" :key="d.id" class="line" @click="emit('action','papers',d.id)"><FileText/>{{d.title}}<ChevronRight/></button>
    <button class="cta" @click="emit('action','papers','new')"><Plus/>创建作业</button>
   </div>
  </template>
  <div v-else class="panel study">
   <h2>{{junior?'我的学习':'学习任务'}}<span>{{done}} / {{tasks.length}}</span></h2>
   <progress v-if="tasks.length" :max="tasks.length" :value="done" aria-label="作业完成进度"/>
   <p v-else>暂无待完成的作业，可以去课堂听一听。</p>
   <button class="line" v-for="t in tasks.slice(0,5)" :key="t.id" @click="emit('action','papers',t.id)">
    <CheckCircle2 v-if="t.submitted"/><NotebookPen v-else/><strong>{{t.title}}<small>{{t.category}} · {{due(t.due)}} 截止</small></strong>
    <em>{{t.submitted?'已提交':'去完成'}}</em>
   </button>
   <button v-if="items.length>5||tasks.length<items.length" @click="emit('visit','papers')">全部作业 <ChevronRight/></button>
  </div>
 </div>
</template>
<template v-else-if="report">
 <div class="family">
  <button class="familyTop" @click="emit('visit','insight')"><strong>{{report.name}} 〉</strong>{{room.name}} · {{report.period}}</button>
  <div class="panel summary">
   <h2>学习概况</h2><div><BookOpen/><strong>{{report.submitted}} / {{report.assigned}}</strong>作业已提交</div>
   <progress v-if="report.completion!=null" :value="report.completion" max="100" aria-label="作业完成率"/>
  </div>
  <div class="panel trend">
   <h2>得分率趋势<button @click="emit('visit','insight')">学情报告 <ChevronRight/></button></h2>
   <template v-if="points.length">
    <svg viewBox="0 0 300 120" role="img" aria-label="最近作业得分率，纵轴从零到百分之百">
     <path d="M10 10H290 M10 60H290 M10 110H290" stroke="#dceae4" stroke-dasharray="3 3"/>
     <polyline :points="path" fill="none" stroke="#078455" stroke-width="2"/>
     <circle v-for="v in points" :key="v.x" :cx="v.x" :cy="v.y" r="4" fill="white" stroke="#078455" stroke-width="2"><title>{{v.title}} · {{v.average}}%</title></circle>
    </svg>
    <p>最近一次 · {{points[points.length-1].title}}　{{points[points.length-1].average}}%</p>
   </template>
   <p v-else>暂无已公布的成绩</p>
  </div>
  <div class="panel"><h2>学习建议</h2><p>{{report.tip}}</p></div>
 </div>
</template>
<button v-else class="panel" @click="emit('visit','insight')">查看孩子的学情报告 <ArrowRight/></button>
</div>
</template>
<style scoped>
.dashboard{--accent:#087947;--soft:#eaf8ef;display:grid;gap:20px;color:#122720}
.panel,.cover,.familyTop{border:1px solid #e1ebe6;border-radius:20px;background:white;padding:clamp(17px,2vw,30px);box-shadow:0 5px 18px #193c2b06;min-width:0}
h2{display:flex;align-items:center;justify-content:space-between;font-size:21px;margin:0 0 16px;min-height:34px}
h2 button{font-size:14px;font-weight:500;padding:6px 0}
h2 span{font-size:16px}
button{color:var(--accent);gap:8px}
button:hover{filter:none;background:var(--soft)}
.line{display:flex;align-items:center;justify-content:flex-start;gap:14px;width:100%;text-align:left;min-height:58px;padding:12px 6px;color:inherit;border-top:1px solid #edf1ef;border-radius:0}
.line strong{min-width:0;flex:1}
em{margin-left:auto;font-style:normal;color:var(--accent);font-size:14px;background:var(--soft);padding:7px 12px;border-radius:20px;white-space:nowrap}
.line small{display:block;color:#566c66;letter-spacing:0;font-size:13px;font-weight:400;line-height:1.7}
.stats{display:grid;grid-template-columns:repeat(4,1fr);padding:16px 0}
.stats button{display:grid;grid-template-columns:auto auto;align-items:center;justify-content:center;color:inherit;gap:4px 18px;border-radius:0}
.stats button+button{border-left:1px solid #e3eae6}
.stats svg{color:var(--accent);grid-row:span 2;width:34px;height:34px;stroke-width:1.65}
.stats button:nth-child(even) svg{color:#df8121}
.stats strong{font-size:30px;text-align:left}
.classes,.activity{display:grid;grid-template-columns:1fr 1fr 1fr 1.3fr;padding-inline:14px}
.activity{grid-template-columns:1.3fr 1fr 60px}
.legend{color:#466059;background:#f2f8f5;font-size:14px;border-radius:9px;min-height:40px}
.meter{display:flex;align-items:center;gap:10px;font-variant-numeric:tabular-nums}
progress{width:100%;min-width:0;height:9px;appearance:none;border-radius:10px;border:0;background:#e5efea;accent-color:#179751}
progress::-webkit-progress-bar{background:#e5efea;border-radius:10px}
progress::-webkit-progress-value{background:linear-gradient(90deg,#0a874c,#41b567);border-radius:10px;transition:width .35s ease}
.meter progress{flex:1}
.workbench,.family,.kids,.teen{display:grid;gap:20px}
.workbench{grid-template-columns:minmax(0,1.85fr) minmax(300px,1fr)}
.cover{background:linear-gradient(90deg,#e3f5ffbd,transparent 70%),url(/campus.webp) right center/cover;display:flex;align-items:center;min-height:clamp(260px,22vw,360px);padding:4%;overflow:hidden}
.copy{width:74%}
.copy strong{border-left:4px solid var(--accent);padding-left:10px}
h1{font-size:clamp(27px,3vw,43px);line-height:1.17;margin:20px 0 26px;letter-spacing:-.025em;text-wrap:balance;color:#0c2432}
.cta{background:var(--accent);color:white;padding:14px 22px;font-weight:650;font-size:17px;min-height:50px}
.cta:hover{background:var(--accent);filter:brightness(1.08)}
.cta svg{color:inherit}
.todo,.drafts{display:flex;flex-direction:column}
.todo .line{flex:1}
.todo strong{text-align:right;color:var(--accent);font-size:20px}
.line>svg{flex:none;color:var(--accent)}
.line>svg:first-child{padding:9px;background:var(--soft);width:42px;height:42px;border-radius:13px}
.line:nth-child(3)>svg:first-child{color:#315ace;background:#eff3ff}
.line:nth-child(4)>svg:first-child{color:#ab6400;background:#fff5df}
.line>svg:last-child{margin-left:auto;color:#657a72}
.drafts .cta{width:100%;margin-top:auto}
.drafts .line+.cta{margin-top:16px}
.teen{--accent:#164cc4;--soft:#edf4ff}
.teen .cover{background-image:linear-gradient(90deg,#d9efffc9,transparent 80%),url(/roof.webp);background-position:center}
.teen h1{font:700 clamp(32px,4vw,56px)/1.16 Georgia,serif}
.study>progress{margin-bottom:14px;height:12px}
.study .line{font-size:18px}
.kids{grid-template-columns:minmax(0,1fr) minmax(0,1fr);background:#fffdf6;border-radius:24px;overflow:hidden}
.kids .cover{display:block;padding:0;background:transparent;border:0;box-shadow:none}
.fox{background:url(/meadow.webp) center 53%/cover;aspect-ratio:1.35}
.kids .copy{position:relative;background:#fffdf6;width:100%;border-radius:40px 40px 0 0;padding:20px;margin-top:-32px}
.kids .hello{min-height:52px}
.hello :deep(button){width:60px}
.hello :deep(span:empty)::after{content:'点点小禾，打个招呼';font-size:14px;color:#33624c}
.kids h1{font-size:24px;margin:10px 0 18px}
.kids .cta{width:100%;border-radius:30px;box-shadow:0 4px 0 #075932;font-size:20px}
.kids .study{align-self:center;margin:16px}
.family{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
.familyTop{grid-column:1/-1;display:flex;flex-direction:column;align-items:start;min-height:180px;background:url(/hills.webp) center 60%/cover;color:#153e29}
.familyTop:hover{background:url(/hills.webp) center 60%/cover}
.familyTop strong{font-size:28px}
.summary{background:linear-gradient(120deg,#eefbf5,#d8f5e4)}
.summary div{display:flex;align-items:center;gap:14px;margin:24px 0;color:#18573a}
.summary strong{font-size:32px}
.summary svg{width:50px;height:50px;transform:rotate(-9deg)}
.trend{grid-row:2/4;grid-column:2}
.trend>svg{width:100%;height:auto}
.family p{margin:0;font-size:16px}
@media(max-width:1100px){
 .workbench{grid-template-columns:minmax(0,1.6fr) minmax(270px,1fr)}
 .activity{grid-template-columns:1fr 1fr 50px;padding-inline:0;font-size:14px}
 .todo .line{padding:8px 0}
}
@media(max-width:760px){
 .dashboard,.workbench,.family,.kids,.teen{grid-template-columns:minmax(0,1fr);gap:14px}
 .dashboard{font-size:15px}
 .trend{grid-column:auto;grid-row:auto}
 .familyTop{min-height:145px}
 .stats{grid-template-columns:repeat(2,1fr);padding:6px}
 .stats button{justify-content:start;padding-left:15px}
 .stats button:nth-child(3){border:0}
 .stats strong{font-size:24px}
 .classes{grid-template-columns:1fr .9fr 1fr;gap:6px;padding:9px 0;font-size:14px}
 .classes>:nth-child(2){display:none}
 .classes.legend{padding-left:4px}
 .cover{min-height:220px;background-position:76% center;padding:20px}
 .teen .cover{background-position:67% center}
 .copy{width:80%;text-shadow:0 1px 6px #ffffffb0}
 .copy h1{margin:12px 0 20px}
 .line{gap:9px}
 .study .line{font-size:16px}
 .kids{gap:0}
 .kids .study{border:0;background:transparent;padding:0 20px 14px;box-shadow:none;margin:0}
 .fox{aspect-ratio:1.18;max-height:390px}
 .kids .copy{padding-bottom:24px}
 .kids h2{margin-bottom:4px}
 .kids .study>progress{margin-bottom:6px}
 .summary div{margin:12px 0}
 .summary strong{font-size:26px}
 .activity{gap:6px}
}
@media(prefers-reduced-motion:no-preference){
 .dashboard{animation:enter .24s ease-out}
 button{transition:background-color .16s,transform .16s}
 button:active{transform:scale(.985)}
 @keyframes enter{from{opacity:0;transform:translateY(5px)}}
}
</style>
