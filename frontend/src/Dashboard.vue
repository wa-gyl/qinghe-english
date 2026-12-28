<script setup lang="ts">
import {computed,onUnmounted,ref} from 'vue'
import {ArrowUpRight,BookOpen,ClipboardCheck,GraduationCap,Users,School,MessagesSquare,ChartNoAxesCombined,NotebookPen,Sun,Sparkles,LibraryBig} from 'lucide-vue-next'
type Person={name:string,role:string}
const p=defineProps<{
 junior:boolean,me:Person & {people:Person[],rooms:unknown[]},room?:{name:string,permissions?:string[]},members:Person[],
 items?:{title:string,due:string,submitted:string,published:string}[],rows?:{submitted:string,version:number}[],
 messages?:number,reviews?:number,report?:{name:string,period:string,completion:number|null,average:number|null,assigned:number,submitted:number,lessons:{completed:string|null}[],skills:{skill:string,n:number,rate:number|null}[]}
}>()
const emit=defineEmits(['visit'])
const admin=p.me.role==='admin',student=p.me.role==='student',teacher=p.me.role==='teacher'
const title=computed(()=>admin?'机构概览':student?(p.junior?'我的学习天地':'学习计划'):teacher?'教学工作台':'孩子的学习报告')
const now=ref(Date.now())
const clock=setInterval(()=>now.value=Date.now(),30000)
onUnmounted(()=>clearInterval(clock))
const publish=computed(()=>p.room?.permissions?.includes('publish'))
const grade=computed(()=>p.room?.permissions?.includes('grade'))
const todo=computed(()=>p.items?.filter(x=>!x.submitted&&Date.parse(x.due)>now.value).sort((a,b)=>Date.parse(a.due)-Date.parse(b.due))??[])
const upcoming=computed(()=>todo.value[0])
const skills=computed(()=>p.report?.skills.filter(x=>x.n&&x.rate!==null)??[])
const count=(role:string)=>p.me.people.filter(m=>m.role===role).length
function go(target:string){emit('visit',target)}
const cards=computed(()=>{
 if(admin)return [
  [School,'教学班级',p.me.rooms.length,'settings'],
  [GraduationCap,'教师账号',count('teacher'),'accounts'],
  [Users,'学生账号',count('student'),'accounts'],
  [ClipboardCheck,'待审核',p.reviews,'reviews']]
 if(!p.room)return []
 if(teacher)return [
  [Users,'本班学生',p.members.filter(m=>m.role==='student').length,'roster'],
  ...(publish.value?[[NotebookPen,'我的草稿',p.items?.filter(x=>!x.published).length,'papers']]:[]),
  ...(grade.value?[[ClipboardCheck,'待批改',p.rows?.filter(x=>x.submitted&&!x.version).length,'grading']]:[]),
  [MessagesSquare,'待处理消息',p.messages,'inbox']]
 if(student)return [
  [NotebookPen,'待完成',p.items?todo.value.length:undefined,'papers'],
  [ClipboardCheck,'已提交',p.items?.filter(x=>x.submitted).length,'papers'],
  [ChartNoAxesCombined,'已公布成绩',p.rows?.length,'grading'],
  [MessagesSquare,'未读回复',p.messages,'inbox']]
 const d=p.report
 return [
  [ClipboardCheck,'作业提交',d?d.submitted+' / '+d.assigned:undefined,'insight'],
  [ChartNoAxesCombined,'平均分',d?.average,'insight'],
  [BookOpen,'累计自报已学',d?d.lessons.filter(l=>l.completed).length+' / '+d.lessons.length:undefined,'insight'],
  [MessagesSquare,'未读审批',p.messages,'inbox']]
})
</script>
<template>
<div class="dashboard" :class="[me.role,{junior}]">
 <div class="banner">
  <div class="artwork" aria-hidden="true"><div class="orb"></div><div class="ridge"></div><div class="ridge near"></div>
   <img v-if="student&&junior" src="/fox.png" alt=""><LibraryBig v-else-if="admin"/><BookOpen v-else-if="teacher||student"/><Sun v-else/>
  </div>
  <div class="intro">
   <span>{{me.name}}，你好</span>
   <h1>{{title}}</h1>
   <div v-if="admin">全机构 · {{count('parent')}} 个家长账号</div>
   <div v-else-if="!room">{{teacher?'暂未分配教学班级':student?'在教务管理中申请加入班级':'在教务管理中申请绑定孩子'}}</div>
   <div v-else-if="student&&upcoming">{{upcoming.title}}<br>截止 · {{new Date(upcoming.due).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})}}</div>
   <div v-else-if="student">{{items&&!items.length?'还没有作业，去课堂听一听吧':'每天读一句英语，试着跟小禾一起说。'}}</div>
   <div v-else-if="teacher">{{room.name}} · {{new Date(now).toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'})}}</div>
   <div v-else>{{report?report.name+' · '+report.period:room.name}}</div>
  </div>
 </div>
 <div class="cards">
  <button v-for="[icon,label,value,selector] in cards" :key="String(label)" @click="go(String(selector))">
   <component :is="icon"/><span>{{label}}</span><strong>{{value??'—'}}</strong><ArrowUpRight class="arrow"/>
  </button>
 </div>
 <div v-if="me.role==='parent'&&report" class="overview">
  <div><strong>作业完成率</strong><span>{{report.completion==null?'暂无作业':report.completion+'%'}}</span></div>
  <progress v-if="report.completion!=null" max="100" :value="report.completion" aria-label="作业完成率"/>
  <div v-for="s in skills.slice(0,2)" :key="s.skill"><span>{{s.skill}} · {{s.n}} 次{{s.n<5?'（样本少）':''}}</span><meter min="0" max="100" :value="s.rate??0" :aria-label="s.skill+'得分率'"/>{{s.rate}}%</div>
  <p v-if="!skills.length">暂无分项数据。教师标注知识点并公布成绩后，这里会显示各项得分率。</p>
 </div>
 <button v-if="admin&&reviews" class="pending" @click="go('reviews')"><ClipboardCheck/>有 {{reviews}} 条归属申请待处理 <ArrowUpRight/></button>
 <nav aria-label="常用操作">
  <button v-if="room&&(student||publish)" class="lead" @click="go('lesson')"><BookOpen/>{{student?'小禾 AI 课堂':'课件与讲稿'}}</button>
  <button v-if="room&&(student||publish)" @click="go('papers')"><NotebookPen/>{{student?'做作业':'作业管理'}}</button>
  <button v-if="room&&grade" @click="go('grading')"><ClipboardCheck/>批改作业</button>
  <button v-if="room&&(student||me.role==='parent'||grade)" @click="go('insight')"><ChartNoAxesCombined/>{{me.role==='parent'?'切换孩子与周期':'查看学情'}}</button>
  <button v-if="room&&!admin&&members.length" @click="go('inbox')"><MessagesSquare/>{{teacher?'问答与审批':student?'问老师':'申请请假'}}</button>
  <button v-if="admin" @click="go('reviews')"><Users/>归属审批</button>
  <button v-else-if="!room" @click="go('office')"><Users/>{{teacher?'申请任教':student?'申请入班':'申请绑定'}}</button>
  <button v-if="admin&&room" class="lead" @click="go('roster')"><Users/>任教管理</button>
  <button v-if="teacher||admin" @click="go('ai')"><Sparkles/>AI 中心</button>
  <button v-if="admin||(room&&!teacher)" @click="go(admin?'enroll':'office')"><School/>{{admin?'账号建档':student?'班级与进度':'绑定与进度'}}</button>
 </nav>
</div>
</template>
<style scoped>
.pending{width:100%;justify-content:flex-start;background:#fff6df;color:#855008;padding:16px;margin-bottom:12px}
.dashboard.junior{--ink:#006554;--sky:#009475;--hill:#48b494;--front:#80d8ab}

.dashboard{--ink:#12574f;--sky:#176f65;--hill:#279380;--front:#48b494}
.student{--ink:#284b80;--sky:#3864a3;--hill:#5585c2;--front:#78a9dd}
.parent{--ink:#344476;--sky:#505f97;--hill:#737fc0;--front:#959ed2}
.admin{--ink:#12394c;--sky:#1f5369;--hill:#287589;--front:#3f99a1}
.banner{background:linear-gradient(105deg,var(--ink),var(--sky));border-radius:22px;overflow:hidden;color:white;position:relative;isolation:isolate}
.intro{position:relative;padding:28px 32% 30px 32px;font-size:15px;line-height:1.55}
.intro span{color:#fff1bc;font-weight:600}
h1{font-size:32px;margin:4px 0;letter-spacing:1px}
.artwork{position:absolute;right:0;bottom:0;width:35%;height:100%;pointer-events:none}
.orb,.ridge{position:absolute;border-radius:50%}
.orb{width:112px;height:112px;background:#ffd178;right:26%;bottom:20%}
.ridge{background:var(--hill);width:145%;height:116%;bottom:-64%;left:8%;transform:rotate(-14deg)}
.near{background:var(--front);left:-5%;bottom:-90%;transform:rotate(12deg)}
.artwork svg,.artwork img{position:absolute;right:24%;bottom:14%;height:72%;width:45%;color:white;stroke-width:1.45;filter:drop-shadow(0 6px 5px #11344133);transform:rotate(-9deg);object-fit:contain}
.artwork img{height:auto;aspect-ratio:1;max-width:145px;bottom:50%;transform:translateY(50%);border-radius:50%;border:4px solid #ffffff80}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:14px 0}
.cards button{position:relative;display:grid;grid-template-columns:auto 1fr;justify-items:start;gap:8px 10px;padding:18px;text-align:left;border-radius:16px;border:1px solid #e0ece9;color:#46616a;font-size:14px}
.cards svg:first-child{background:#e5f6f0;border-radius:10px;padding:7px;width:34px;height:34px;color:#057963}
.cards button:nth-child(2) svg:first-child{background:#edf1ff;color:#4766a7}
.cards button:nth-child(3) svg:first-child{background:#fff2d8;color:#a66104}
.cards strong{grid-column:1/-1;font-size:27px;color:var(--ink);font-variant-numeric:tabular-nums}
.arrow{position:absolute;right:12px;bottom:18px;color:#739393;width:17px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 20px}
nav button{min-height:44px;font-size:14px;padding:10px 14px;color:var(--ink);font-weight:600}
nav .lead{color:white;background:var(--ink)}
.overview{padding:18px;background:white;border-radius:16px}
.overview div{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:14px;margin:6px 0}
progress,meter{width:100%;accent-color:#087861;height:15px;min-width:0}
meter{flex:1}
.overview p{margin:6px 0 0}
@media(max-width:760px){
.cards{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.cards button{padding:12px;gap:5px;font-size:13px}
.cards strong{font-size:23px}
.intro{padding:20px 34% 20px 18px;font-size:13px}
h1{font-size:23px}.artwork svg,.artwork img{right:9%;width:77%}.orb{width:74px;height:74px;right:19%}
nav{display:grid;grid-template-columns:1fr 1fr}nav button{padding:8px 4px;gap:5px}
}
</style>
