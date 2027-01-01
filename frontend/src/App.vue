<script setup lang="ts">
import {provideReadiness} from './readiness'
const {state:aiState,failed:aiFailed,missing}=provideReadiness()
const statusLabels={lesson:'备课',generate:'出题',parse:'解析',grade:'批改',insight:'讲评',manage:'教学分析',tutor:'助教',speaking:'口语陪练',speech:'语音服务'}
import TeacherAI from './TeacherAI.vue'
import FoxBuddy from './FoxBuddy.vue'
import type {Option} from './CourseSkills.vue'
import Studio from './Studio.vue'
import Dashboard from "./Dashboard.vue"
import AiStatus from "./AiStatus.vue"
import TaskCenter from './TaskCenter.vue'
import Messages from "./Messages.vue"
import Classroom from "./Classroom.vue"
import Insights from "./Insights.vue"
import Grading from "./Grading.vue"
import Papers from "./Papers.vue"
import Office from './Office.vue'
import {ref,computed,nextTick} from 'vue'
import {Headphones,Bell,RefreshCw,House,Users,MessagesSquare,ChartNoAxesCombined,NotebookPen,Sparkles,Menu,ClipboardCheck,BookOpen,LockKeyhole,UserRound,ArrowRight,LogOut,School,KeyRound,Eye,EyeOff} from 'lucide-vue-next'
type Person={id:string,name:string,role:string,login?:string,member?:string,permissions?:string[]}
type Me=Person & {archives:{id:string,name:string,student:string,learner:string}[],specialties:Option[],institution:string,people:Person[],rooms:Person[]}
import ClassArchive from './ClassArchive.vue'
const roles:Record<string,string>={admin:'管理员',teacher:'教师',student:'学生',parent:'家长'}
const me=ref<Me>(),room=ref(''),teacher=ref(''),members=ref<Person[]>([])
const login=ref(''),password=ref(''),newPass=ref(''),change=ref(false),show=ref(false),busy=ref(false),msg=ref('')
const papers=ref<InstanceType<typeof Papers>>()
const grading=ref<InstanceType<typeof Grading>>()
const inbox=ref<InstanceType<typeof Messages>>()
const office=ref<InstanceType<typeof Office>>()
const report=ref<InstanceType<typeof Insights>>()
const current=computed(()=>me.value?.rooms.find(x=>x.id===room.value))
const canPublish=computed(()=>current.value?.permissions?.includes('publish'))
const page=ref('home')
const classroom=computed(()=>page.value==='lesson')
const links=computed(()=>{
 const role=me.value?.role,student=role==='student',staff=role==='teacher'
 const publish=current.value?.permissions?.includes('publish'),grade=current.value?.permissions?.includes('grade')
 const list=[{id:'home',label:'首页',icon:House}]
 function add(id:string,label:string,icon:typeof House){list.push({id,label,icon})}
 if(admin.value){
  add('accounts','账号列表',Users)
  add('enroll','账号建档',NotebookPen)
  add('operations','密码与学籍',KeyRound)
  add('settings','班级设置',School)
  if(room.value)add('roster','任教管理',Users)
  add('reviews','归属审批',ClipboardCheck)
  if(room.value)add('progress','教学进度',BookOpen)
  add('ai','模型与技能',Sparkles)
  add('tasks','任务中心',ClipboardCheck)
 }else{
  if(room.value){
   if(staff&&publish)add('lesson','课件与讲稿',BookOpen)
   if(student||publish)add('papers',student?'作业':'作业管理',NotebookPen)
   if(student)add('lesson','AI 课堂',Headphones)
   if(!staff||grade)add('grading',staff?'批改作业':'成绩明细',ClipboardCheck)
   if(!staff||grade||publish)add('insight','学情报告',ChartNoAxesCombined)
   if(!student&&members.value.length)add('inbox',staff?'问答与审批':'请假',MessagesSquare)
  }
  add('office',staff?'教材与教务':student?'我的班级':'绑定与进度',School)
  if(room.value)add('roster','班级成员',Users)
  if(student&&room.value&&members.value.length)add('inbox','问老师',MessagesSquare)
  if(staff)add('ai','AI 中心',Sparkles)
 }
 return list
})
const groups=computed(()=>{
 if(admin.value)return [
  {label:'AI 中心',ids:['ai','tasks']},
  {label:'账号管理',ids:['accounts','enroll','operations']},
  {label:'班级管理',ids:['settings','roster']}]
 if(me.value?.role==='teacher')return []
 if(me.value?.role==='student')return [
  {label:'学情',ids:['grading','insight']},
  {label:'我的',ids:['office','roster','inbox']}]
 return [
  {label:'成绩与学情',ids:['grading','insight']},
  {label:'孩子与班级',ids:['office','roster']}]
})
const activeGroup=computed(()=>groups.value.find(g=>g.ids.includes(page.value)))
const primary=computed(()=>links.value.flatMap(x=>{
 const group=groups.value.find(g=>g.ids.includes(x.id))
 if(!group)return [x]
 if(me.value?.role==='student'&&x.id===group.ids[0])
  return [{...x,label:group.label,icon:x.id==='office'?UserRound:ChartNoAxesCombined}]
 return group.ids[0]===x.id?[{...x,label:group.label}]:[]
}))
const active=computed(()=>activeGroup.value?.ids[0]??page.value)
const overflow=computed(()=>primary.value.length>5?primary.value.slice(4):[])
async function jumpAI(mode:'lesson'|'generate'|'import'|'insight'){
 const target=mode==='lesson'?'ai':mode==='insight'?'insight':'papers'
 visit(target)
 await nextTick()
 if(page.value!==target)return
 if(mode==='lesson')studio.value?.prepare()
 else if(mode==='insight')report.value?.focusPlan()
 else if(!await papers.value?.author(mode))return
 const message={lesson:'已定位到智能备课，请填写教学目标',generate:'已定位到 AI 出题，请填写范围和难度',import:'已定位到原卷导入，请先选择文件',insight:'已定位到讲评计划，可生成教学建议'}[mode]
 msg.value=message
 window.setTimeout(()=>{if(msg.value===message)msg.value=''},3500)
}
const deckId=ref('')
function homeAction(target:string,id:string){
 if(target==='progress'){
  if(id!==room.value&&canLeave())run(()=>select(id))
 }else if(target==='papers'&&papers.value?.fromHome(id)===false)return
 visit(target)
 if(target==='lesson')deckId.value=id
}
function visit(id:string,push=true){
 if(id===page.value)return
 if(lesson.value?.leave()===false){
  if(!push)history.pushState({page:page.value},'')
  return
 }
 deckId.value=''
 page.value=id
 if(push)history.pushState({page:id},'')
 nextTick(()=>window.scrollTo(0,0))
}
window.addEventListener('popstate',e=>{
 if(!me.value||change.value)return
 const id=e.state?.page
 visit(links.value.some(x=>x.id===id)||(id==='more'&&overflow.value.length)?id:'home',false)
})
const studio=ref<InstanceType<typeof Studio>>()
const lesson=ref<InstanceType<typeof Classroom>>()
function canLeave(){return papers.value?.canLeave()!==false && lesson.value?.leave()!==false}
const epoch=ref(0)
const resetting=ref(false)
const admin=computed(()=>me.value?.role==='admin')
async function api(path:string,body?:object,method=body?'POST':'GET',signal?:AbortSignal){
 const res=await fetch('/api/v1/'+path,{signal,method,headers:{'Content-Type':body instanceof File?'application/octet-stream':'application/json','X-Qinghe':'1'},body:body instanceof File?body:JSON.stringify(body)})
 const v=await res.json()
 if(res.status===401)clear()
 if(!res.ok)throw Object.assign(Error(typeof v.detail==='string'?v.detail:'请检查输入内容'),{fields:v.fields,status:res.status})
 return v
}
function clear(){
 aiState.value=undefined;aiFailed.value=false
 resetting.value=false;page.value='home';me.value=undefined;members.value=[];room.value=teacher.value=password.value=newPass.value='';change.value=show.value=false
}
async function run(action:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{await action()}catch(e){msg.value=(e as Error).message}
 finally{busy.value=false;password.value=''}
}
const assigned=computed(()=>members.value.some(x=>x.member===teacher.value))
function switchRoom(e:Event){
 const el=e.target as HTMLSelectElement
 if(canLeave())run(()=>select(el.value))
 else el.value=room.value
}
async function select(id:string){
 if(room.value!==id&&(!admin.value||!id))page.value='home'
 room.value=id;members.value=[]
 if(id) members.value=await api('classes/'+id)
}
async function refresh(){
 const m:Me=await api('me')
 aiState.value=undefined;aiFailed.value=false
 if(['teacher','admin'].includes(m.role)){
  try{aiState.value=await api('ai/readiness')}catch(e){if((e as {status?:number}).status===401)throw e;aiFailed.value=true}
 }
 me.value=m;teacher.value=m.people.find(x=>x.role==='teacher')?.id??''
 epoch.value++;await select(m.rooms.find(x=>x.id===room.value)?.id??m.rooms[0]?.id??'')
}
async function enter(){
 const result=await api('auth/login',{login:login.value,password:password.value,replacement:resetting.value?newPass.value:undefined})
 if(result.reset){resetting.value=true;show.value=false;msg.value='请再次输入临时密码并设置新密码';return}
 resetting.value=false;newPass.value=''
 show.value=false;await refresh()
}
async function save(){
 if(assigned.value){
  if(!confirm('确认解除该教师在当前班级的任教关系？该班教学权限将立即撤销。'))return
  await api('admin/staff/'+room.value+'/'+teacher.value,undefined,'DELETE')
 }else await api('admin/assign',{member:teacher.value,room:room.value})
 await refresh();msg.value='任教关系已更新'
}
async function update(){
 await api('me/password',{current:password.value,new:newPass.value},'PUT')
 clear();msg.value='密码已更新，请重新登录'
}
run(async()=>{try{await refresh()}catch(e){if((e as Error).message!=='请重新登录')throw e}})
</script>
<template>
<header><b><img src="/sprout.svg" width="36" height="36" alt=""> 青禾英语</b><span v-if="!me">教学空间</span><div v-else>
<select v-if="!change&&me.role==='student'&&room" aria-label="切换班级" :value="room" :disabled="busy" @change="switchRoom"><option v-for="r in me.rooms" :key="r.id" :value="r.id">{{r.name}}</option></select>
<button v-if="!change&&(admin||inbox)" class="bell" :aria-label="admin?'归属审批':'消息'" @click="visit(admin?'reviews':'inbox')"><Bell/><span v-if="admin?office?.reviews:inbox?.count">{{admin?office?.reviews:inbox?.count}}</span></button>
<template v-if="me.role!=='student'||change"><button @click="if(canLeave()){change=!change;msg='';password=newPass=''}" :disabled="busy"><KeyRound/>{{change?'返回':'改密'}}</button><button :disabled="busy" @click="canLeave()&&run(async()=>{await api('auth/logout',{});clear();login=''})"><LogOut/>退出</button></template></div></header>
<main v-if="!me||change" class="welcome">
<section class="art"><small>QINGHE  /  ENGLISH</small><h1>每天，学一点英语。</h1><p>Every day is a new page.</p><div class="sun"></div><div class="hill"></div><div class="hill front"></div><BookOpen class="book"/></section>
<form @submit.prevent="run(change?update:enter)">
<h2>{{resetting?'设置新密码':change?'修改密码':'欢迎回来'}}</h2><p>{{change?'修改后所有设备需要重新登录。':'使用机构分配的账号登录'}}</p>
<label v-if="!change">账号<div><UserRound/><input autocomplete="username" required v-model.trim="login" :readonly="resetting" placeholder="请输入账号"></div></label>
<label>{{resetting?'临时密码':change?'当前密码':'密码'}}<div><LockKeyhole/><input autocomplete="current-password" :type="show?'text':'password'" required v-model="password" placeholder="请输入密码"><button type="button" aria-label="显示或隐藏密码" @click="show=!show"><EyeOff v-if="show"/><Eye v-else/></button></div></label>
<label v-if="change||resetting">新密码<div><input type="password" autocomplete="new-password" required minlength="10" v-model="newPass" placeholder="至少 10 个字符"></div></label>
<button class="primary" :disabled="busy">{{busy?'请稍候':resetting?'改密并登录':change?'确认修改':'登录'}}<ArrowRight/></button>
<button type="button" v-if="resetting" @click="clear();msg=''">返回登录</button><p v-else-if="!change">忘记密码？请联系机构管理员。</p></form></main>
<main v-else class="workspace" :data-page="page" :class="[me.role,{inside:page!=='home'}]">
<nav class="rail" :class="{compact:overflow.length}" aria-label="主导航">
<button v-for="x in primary" :key="x.id" :aria-current="active===x.id?'page':undefined" @click="visit(x.id)"><component :is="x.icon"/>{{x.label}}</button>
<button v-if="overflow.length" class="more" :aria-current="page==='more'||overflow.some(x=>x.id===active)?'page':undefined" @click="visit('more')"><Menu/>更多</button>
</nav>
<div class="toolbar">
<b v-if="me.role==='student'">{{page==='home'?'Hi，'+me.name+'！':page==='papers'?'我的作业':active==='grading'?'成绩与学情':page==='office'?'我的班级':links.find(x=>x.id===page)?.label}}</b>
<b v-else-if="page==='home'">{{admin?'机构概览':me.role==='parent'?'孩子的学习':me.name+'，你好！'}}</b>
<b v-else><component :is="primary.find(x=>x.id===active)?.icon||Menu"/>{{primary.find(x=>x.id===active)?.label||'更多'}}</b>
<select v-if="me.role!=='student'&&room&&(!admin||['operations','settings','roster','progress','ai'].includes(page))" aria-label="切换班级" :value="room" :disabled="busy" @change="switchRoom"><option v-for="r in me.rooms" :key="r.id" :value="r.id">{{r.name}}</option></select>
<button class="aiLink" v-if="me.role==='teacher'&&page!=='ai'" @click="visit('ai')"><Sparkles/>AI 中心</button>
<FoxBuddy v-if="me.role==='student'&&page==='home'" class="hello"/>
<button aria-label="刷新" title="刷新" :disabled="busy" @click="canLeave()&&run(refresh)"><RefreshCw/></button>
</div>
<div v-if="page==='more'" class="shortcuts"><button v-for="x in overflow" :key="x.id" @click="visit(x.id)"><component :is="x.icon"/>{{x.label}}</button></div>

<nav v-if="activeGroup" class="subnav" :aria-label="activeGroup.label">
<button v-for="x in links.filter(x=>activeGroup?.ids.includes(x.id))" :key="x.id" :aria-current="page===x.id?'page':undefined" @click="visit(x.id)">{{x.label}}</button>
</nav>
<div class="profileActions" v-if="me.role==='student'&&page==='office'"><button @click="if(canLeave()){change=!change;msg='';password=newPass=''}" :disabled="busy"><KeyRound/>{{change?'返回':'改密'}}</button><button :disabled="busy" @click="canLeave()&&run(async()=>{await api('auth/logout',{});clear();login=''})"><LogOut/>退出</button></div>
<Dashboard v-if="page==='home'" @visit="visit" @action="homeAction" :api="api" :epoch="epoch" :overview="office?.overview" :applications="office?.applications" :leaves="inbox?.leaves" :key="me.id+room" :me="me" :room="current" :members="members"
 :items="papers?.items" :rows="grading?.rows" :messages="inbox?.count" :reviews="office?.reviews"
 :report="report?.data"/>
<ClassArchive v-if="page==='home'&&me.archives?.length" :key="me.id+epoch" :archives="me.archives" :api="api"/>
<TaskCenter v-if="admin&&page==='tasks'" :api="api" :epoch="epoch"/>
<AiStatus v-show="page==='ai'" v-if="admin" :api="api"/>
<Classroom :recommendation="me.role==='student'?report?.data?.review.find(t=>t.ready)?.name:undefined" :student-name="me.name" @home="visit('home')" :initial="deckId" ref="lesson" v-if="classroom&&room" :key="me.id+room" :room="room" :teacher="me.role==='teacher'" :api="api" :epoch="epoch"/>
<div v-show="!classroom">
<section v-if="page==='ai'&&me.role==='teacher'" class="aiStatus" aria-label="AI 状态">
<b>AI 状态</b>
<span v-for="(label,k) in statusLabels" :key="k" :class="{offline:missing(k)}" :title="missing(k)">{{label}} {{!aiState?'…':k==='speech'?(missing(k)?'未启用':'已启用'):missing(k)?'✗':'✓'}}</span>
<small v-if="!aiState">{{missing('lesson')}}</small>
<small v-else-if="Object.keys(statusLabels).some(k=>missing(k))">未就绪的服务请联系管理员在「AI 管理中心」启用并配置</small>
</section>
<div class="shortcuts" v-if="page==='ai'&&!admin">
<button :disabled="!canPublish||!!missing('lesson')" :title="missing('lesson')" @click="jumpAI('lesson')"><BookOpen/>智能备课</button>
<button :disabled="!canPublish||!!missing('generate')" :title="missing('generate')" @click="jumpAI('generate')"><Sparkles/>智能出题</button>
<button :disabled="!canPublish||!!missing('parse')" :title="missing('parse')" @click="jumpAI('import')"><NotebookPen/>试卷解析</button>
<button :disabled="(!canPublish&&!current?.permissions?.includes('grade'))||!!missing('insight')" :title="missing('insight')"  @click="jumpAI('insight')"><ChartNoAxesCombined/>学情分析</button>
<small v-if="!canPublish">当前班级未开放发布权限，请联系管理员</small></div>

<TeacherAI v-if="page==='ai'&&me.role==='teacher'" :key="room+epoch" :api="api" :room="room"/>
<Studio :publish="!!canPublish" ref="studio" v-show="page==='ai'" :options="me.specialties" v-if="admin||me.role==='teacher'" :key="me.id+room" :api="api" :room="room" :admin="admin" :epoch="epoch"/>
<Messages v-show="page==='inbox'" ref="inbox" v-if="room && !admin && members.length" :key="me.id+room" :room="room" :role="me.role" :members="members" :api="api"/>
<Papers @ai="jumpAI" v-show="page==='papers'" :options="me.specialties" ref="papers" v-if="room && (me.role==='student' || me.rooms.find(x=>x.id===room)?.permissions?.includes('publish'))" :key="me.id+room" :room="room" :name="me.rooms.find(x=>x.id===room)!.name" :teacher="me.role==='teacher'" :api="api" :epoch="epoch"/>
<Grading :schedule="me.role==='student'?report?.data?.review:undefined" @practiced="report?.refreshPractice()" v-show="page==='grading'" ref="grading" :room-name="me.rooms.find(x=>x.id===room)?.name||''" v-if="room && (me.role==='student'||me.role==='parent'||me.rooms.find(x=>x.id===room)?.permissions?.includes('grade'))" :key="me.id+room" :room="room" :role="me.role" :rights="me.rooms.find(x=>x.id===room)?.permissions||[]" :epoch="epoch" :api="api"/>
<Insights v-show="page==='insight'" ref="report" v-if="room && me.role!=='admin' && (me.role!=='parent'||members.length>0)" :key="me.id+room" :room="room" :role="me.role" :uid="me.id" :members="members" :rights="me.rooms.find(x=>x.id===room)?.permissions||[]" :epoch="epoch" :api="api"/>
<p v-if="!room" v-show="page!=='home'">暂无可查看的班级。</p>
<div v-else v-show="page==='roster'" id="roster"  class="grid">
<section><h3>{{me.rooms.find(x=>x.id===room)?.name}} · {{admin||me.role==='teacher'?'班级成员':'师生信息'}}</h3>
<div class="person" v-for="x in members" :key="x.member"><i>{{x.name[0]}}</i>{{x.name}}<small>{{roles[x.role]}}</small></div>
<p v-if="!members.length">暂无可显示成员</p></section>
<section v-if="admin"><h3>教师任教管理 · {{current?.name}}</h3>
<select v-model="teacher" aria-label="教师"><option v-for="t in me.people.filter(x=>x.role==='teacher')" :value="t.id" :key="t.id">{{t.name}} · {{t.login}}</option></select>
<p>任教后自动获得本班教学权限，包括作业、成绩、学情、教材及请假审批。</p>
<button class="primary" :disabled="busy||!teacher" @click="run(save)">{{assigned?'解除任教':'安排任教'}}</button></section>
</div>
<Office :page="page" @visit="visit" v-show="['office','settings','reviews','accounts','operations','enroll','progress'].includes(page)" ref="office" :key="me.id+room" :epoch="epoch" :me="me" :room="room" :api="api" @reload="run(refresh)"/>
</div></main>
<div class="toast" role="status" v-if="msg" @click="msg=''">{{msg}}　×</div>
</template>
<style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui;color:#132f40;background:#f3f8f7}header,b,header div,button,label div,.tabs,.item,.person{display:flex;align-items:center;gap:10px}header{height:76px;justify-content:space-between;padding:0 6%;background:white}b{font-size:22px}svg{width:19px;color:#00785f}b svg{width:32px;height:32px}main{width:min(92%,1000px);margin:45px auto}.welcome,.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.welcome{background:white;margin:9vh auto;border-radius:26px;overflow:hidden;box-shadow:0 18px 70px #14353410}.art{position:relative;overflow:hidden;background:#ccf2e4;padding:12%;border-radius:0;min-height:520px}.art p{font:italic 22px Georgia;color:#236358}.sun,.hill{position:absolute;border-radius:50%}.sun{width:130px;height:130px;background:#ffc761;bottom:25%;right:19%}.hill{width:155%;height:92%;top:62%;left:-65%;background:#48b995;transform:rotate(17deg)}.front{background:#00785f;left:8%;top:69%;transform:rotate(-18deg)}.book{position:absolute;width:150px;height:150px;bottom:9%;left:20%;color:white;stroke-width:1.4;transform:rotate(-10deg)}form{padding:10%}h2{font-size:30px;margin:12px 0}p,header span{color:#526d72;font-size:14px;line-height:1.7}small{font-weight:700;color:#04755e;letter-spacing:1px}label{display:block;margin-top:22px;font-size:14px}label div,select{border:1px solid #cee0db;border-radius:10px;padding:0 13px;height:50px;margin-top:8px;width:100%}input,button,select{font:inherit;color:inherit;background:white}input{border:none;min-width:0;flex:1;outline:none}label div:focus-within{border-color:teal}button{border:none;border-radius:10px;cursor:pointer;justify-content:center;padding:10px;color:#006953}.primary,.active{background:#00785f;color:white}.primary{width:100%;height:50px;margin-top:26px;font-weight:bold}button svg{color:inherit}button:hover{filter:brightness(.94)}button:disabled{opacity:.6}.tabs{flex-wrap:wrap;margin:22px 0}section{background:white;padding:24px;border-radius:18px}h3{margin-top:0}.person{border-top:1px solid #ecf2ef;padding:16px 0}.person small{margin-left:auto}i{background:#dbf5ed;padding:9px 13px;border-radius:50%;font-style:normal}.item{margin:16px 0}.item input{flex:none;width:18px;height:18px;accent-color:#00785f}.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#183848;color:white;padding:12px 20px;border-radius:12px}p button{display:inline;margin-left:15px}
@media(max-width:750px){.grid,.welcome{grid-template-columns:1fr}.welcome{margin:24px auto;gap:0}.art{min-height:132px;padding:22px}.art h1{font-size:19px}.art p,.hill,.book{display:none}.sun{width:66px;height:66px;right:6%;bottom:12%}form{padding:24px}header{padding:0 4%}header div{gap:0}b{font-size:18px}header button{font-size:14px;padding:6px}main{margin:22px auto}}
.workspace{margin:24px auto 60px;overflow-wrap:anywhere}.room-bar{display:flex;align-items:center;justify-content:space-between}.workspace .tabs{margin:10px 0 16px}.workspace :is(section,details,.office,#roster){scroll-margin-top:14px}.workspace .grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}.workspace .tabs button{max-width:100%}
</style>
<style>
.rail{position:fixed;inset:76px auto 0 0;background:white;border-right:1px solid #e4ece8;width:204px;padding:24px 12px;overflow:auto;z-index:5}
.rail button{color:#263c34;gap:14px;width:100%;justify-content:flex-start;padding:14px;background:transparent;margin-bottom:6px}
.rail button:hover{background:#f0f8f4}
.rail [aria-current],.rail [aria-current]:hover{background:#e1f6eb;color:#057040;font-weight:700}
.rail .more{display:none}
.shortcuts button{flex:1}
body:has(.rail) header{position:sticky;top:0;z-index:6;padding:0 24px;border-bottom:1px solid #e4ece8}
.workspace{width:min(calc(100% - 268px),1190px);margin-left:calc(236px + max(0px,(100% - 1458px)/2))}
.aiStatus{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;color:#08745e}
.aiStatus small,.aiStatus .offline,.aiReason{color:#895015}
.aiStatus small{width:100%}
.workspace button:disabled{cursor:not-allowed;opacity:.55}
.toolbar,.shortcuts{display:flex;gap:10px;align-items:center;margin-bottom:18px;flex-wrap:wrap}
.toolbar b{margin-right:auto}
.toolbar select{width:auto;max-width:42%;min-width:0}
.shortcuts button{padding:16px;background:white;box-shadow:0 3px 14px #16443b09}
.young .papers button{min-height:48px;font-size:17px}
.subnav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}
.subnav [aria-current]{background:#007e65;color:white}
@media(max-width:420px){.rail button,.subnav button{font-size:12px}.subnav button{padding:12px 8px}}
.workspace .studio>details[open]{background:white;border-radius:16px;padding:20px}
@media(max-width:950px){
.workspace{margin:14px auto calc(100px + env(safe-area-inset-bottom));width:94%}
.rail{inset:auto 0 0;width:100%;background:white;display:flex;padding:6px 4px calc(6px + env(safe-area-inset-bottom));box-shadow:0 -3px 18px #123c4412}
.rail button,.rail .more{display:flex;flex-direction:column;align-items:center;gap:4px;padding:7px 0;font-size:13px;color:#356059;margin:0}
.rail button:hover{background:#eaf7f2}
.rail.compact button:nth-child(n+5):not(.more){display:none}
.rail button{min-width:0;font-size:clamp(11px,3.2vw,13px)}
.toolbar{gap:6px;font-size:14px;margin-bottom:10px}
.toolbar button{padding:9px 6px}
.toolbar select{padding:8px}
.shortcuts{display:grid;grid-template-columns:1fr 1fr}
.shortcuts button{padding:14px 4px;font-size:14px}
body:has(.rail) header{height:58px}
.workspace .studio>details[open]{padding:12px}
}
</style>
<style>
body:has(.rail){background:#f5f9f8;color:#142b25}
body:has(.teen){background:#f5f8fe}
body:has(.kids){background:#fffaf0}
header b{color:#0b3829;letter-spacing:.025em}
.bell{position:relative}
.bell span{position:absolute;top:0;right:0;min-width:17px;border-radius:12px;color:white;background:#b13a22;font-size:11px}
@media(max-width:370px){header b{gap:4px;font-size:16px}header b img{width:28px}}
.toolbar b{font-size:clamp(20px,2.1vw,30px);letter-spacing:-.02em}
.toolbar select{margin:0;height:44px}
.toolbar button{min-height:44px}
.workspace button:focus-visible{outline:3px solid #2a76b7;outline-offset:2px}
.workspace>div>section,.workspace .office>fieldset>section{border:1px solid #e1ebe6;box-shadow:0 4px 16px #18322605}
@media(max-width:950px){
 .rail button{gap:4px;min-height:54px}
 body:has(.rail) header{padding-inline:4%}
 .toolbar{margin-bottom:14px}
 .toolbar b{font-size:18px}
}
@media(max-width:500px){
 .toolbar select{font-size:14px}
}
@media(prefers-reduced-motion:no-preference){
 .tasks li.running i{animation:tracking 1.6s infinite}
 @keyframes tracking{50%{box-shadow:0 0 0 6px #265ac421}}
}
</style>
