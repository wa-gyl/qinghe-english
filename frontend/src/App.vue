<script setup lang="ts">
import Dashboard from "./Dashboard.vue"
import AiStatus from "./AiStatus.vue"
import Messages from "./Messages.vue"
import Classroom from "./Classroom.vue"
import Insights from "./Insights.vue"
import Grading from "./Grading.vue"
import Papers from "./Papers.vue"
import Office from './Office.vue'
import {ref,computed} from 'vue'
import {BookOpen,LockKeyhole,UserRound,ArrowRight,LogOut,School,KeyRound,Check,Eye,EyeOff} from 'lucide-vue-next'
type Person={id:string,name:string,role:string,member?:string,permissions?:string[]}
type Me=Person & {institution:string,people:Person[],rooms:Person[]}
const roles:Record<string,string>={admin:'管理员',teacher:'教师',student:'学生',parent:'家长'}
const labels:Record<string,string>={view:'查看班级',publish:'发布作业',grade:'批改作业',record:'登记成绩',edit:'修改成绩',export:'导出成绩',approve:'请假审批',enroll:'入班审核',teach:'登记授课进度'}
const me=ref<Me>(),room=ref(''),teacher=ref(''),members=ref<Person[]>([]),rights=ref<string[]>([])
const login=ref(''),password=ref(''),newPass=ref(''),change=ref(false),show=ref(false),busy=ref(false),msg=ref('')
const papers=ref<InstanceType<typeof Papers>>()
const grading=ref<InstanceType<typeof Grading>>()
const inbox=ref<InstanceType<typeof Messages>>()
const office=ref<InstanceType<typeof Office>>()
const report=ref<InstanceType<typeof Insights>>()
const current=computed(()=>me.value?.rooms.find(x=>x.id===room.value))
const classroom=ref(false)
const lesson=ref<InstanceType<typeof Classroom>>()
function canLeave(){return papers.value?.canLeave()!==false && lesson.value?.leave()!==false}
const epoch=ref(0)
const resetting=ref(false)
const admin=computed(()=>me.value?.role==='admin')
async function api(path:string,body?:object,method=body?'POST':'GET'){
 const res=await fetch('/api/v1/'+path,{method,headers:{'Content-Type':body instanceof File?'application/octet-stream':'application/json','X-Qinghe':'1'},body:body instanceof File?body:JSON.stringify(body)})
 const v=await res.json()
 if(res.status===401)clear()
 if(!res.ok)throw Object.assign(Error(typeof v.detail==='string'?v.detail:'请检查输入内容'),{fields:v.fields})
 return v
}
function clear(){
 resetting.value=false;classroom.value=false;me.value=undefined;members.value=[];room.value=teacher.value=password.value=newPass.value='';change.value=show.value=false
}
async function run(action:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{await action()}catch(e){msg.value=(e as Error).message}
 finally{busy.value=false;password.value=''}
}
function sync(){
 rights.value=[...(members.value.find(m=>m.member===teacher.value)?.permissions??[])]
}
async function select(id:string){
 if(room.value!==id)classroom.value=false
 room.value=id;members.value=[];rights.value=[]
 if(id) members.value=await api('classes/'+id)
 sync()
}
async function refresh(){
 const m:Me=await api('me')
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
 await api('classes/'+room.value+'/staff',{teacher:teacher.value,permissions:rights.value},'PUT')
 await select(room.value);msg.value='权限已保存'
}
async function update(){
 await api('me/password',{current:password.value,new:newPass.value},'PUT')
 clear();msg.value='密码已更新，请重新登录'
}
run(async()=>{try{await refresh()}catch(e){if((e as Error).message!=='请重新登录')throw e}})
</script>
<template>
<header><b><BookOpen/> 青禾英语</b><span v-if="!me">教学空间</span><div v-else><button @click="if(canLeave()){change=!change;msg='';password=newPass=''}" :disabled="busy"><KeyRound/>{{change?'返回':'改密'}}</button><button :disabled="busy" @click="canLeave()&&run(async()=>{await api('auth/logout',{});clear();login=''})"><LogOut/>退出</button></div></header>
<main v-if="!me||change" class="welcome">
<section class="art"><small>QINGHE  /  ENGLISH</small><h1>每天，学一点英语。</h1><p>Every day is a new page.</p><div class="sun"></div><div class="hill"></div><div class="hill front"></div><BookOpen class="book"/></section>
<form @submit.prevent="run(change?update:enter)">
<h2>{{resetting?'设置新密码':change?'修改密码':'欢迎回来'}}</h2><p>{{change?'修改后所有设备需要重新登录。':'使用机构分配的账号登录'}}</p>
<label v-if="!change">账号<div><UserRound/><input autocomplete="username" required v-model.trim="login" :readonly="resetting" placeholder="请输入账号"></div></label>
<label>{{resetting?'临时密码':change?'当前密码':'密码'}}<div><LockKeyhole/><input autocomplete="current-password" :type="show?'text':'password'" required v-model="password" placeholder="请输入密码"><button type="button" aria-label="显示或隐藏密码" @click="show=!show"><EyeOff v-if="show"/><Eye v-else/></button></div></label>
<label v-if="change||resetting">新密码<div><input type="password" autocomplete="new-password" required minlength="10" v-model="newPass" placeholder="至少 10 个字符"></div></label>
<button class="primary" :disabled="busy">{{busy?'请稍候':resetting?'改密并登录':change?'确认修改':'登录'}}<ArrowRight/></button>
<button type="button" v-if="resetting" @click="clear();msg=''">返回登录</button><p v-else-if="!change">忘记密码？请联系机构管理员。</p></form></main>
<main v-else class="workspace">
<div class="room-bar">
<small>{{me.institution}} · {{roles[me.role]}}端</small>
<button :disabled="busy" @click="canLeave()&&run(refresh)">刷新</button>
</div>
<div class="tabs" v-if="me.rooms.length">
<button v-for="r in me.rooms" :key="r.id" :disabled="busy" :aria-pressed="r.id===room" :class="{active:r.id===room}" @click="r.id!==room&&canLeave()&&run(()=>select(r.id))"><School/>{{r.name}}</button>
</div>
<Dashboard v-if="!classroom" :key="me.id+room" :me="me" :room="current" :members="members"
 :items="papers?.items" :rows="grading?.rows" :messages="inbox?.count" :reviews="office?.reviews"
 :report="report?.data" @lesson="classroom=true"/>
<button v-else @click="lesson?.leave()!==false&&(classroom=false)">← 班级首页</button>
<AiStatus v-if="admin" :api="api"/>
<Classroom ref="lesson" v-if="classroom&&room" :key="room" :room="room" :teacher="me.role==='teacher'" :api="api" :epoch="epoch"/>
<div v-show="!classroom">
<Messages ref="inbox" v-if="room && !admin && members.length" :key="me.id+room" :room="room" :role="me.role" :members="members" :api="api"/>
<Papers ref="papers" v-if="room && (me.role==='student' || me.rooms.find(x=>x.id===room)?.permissions?.includes('publish'))" :key="me.id+room" :room="room" :name="me.rooms.find(x=>x.id===room)!.name" :teacher="me.role==='teacher'" :api="api" :epoch="epoch"/>
<Grading ref="grading" :room-name="me.rooms.find(x=>x.id===room)?.name||''" v-if="room && (me.role==='student'||me.role==='parent'||me.rooms.find(x=>x.id===room)?.permissions?.includes('grade'))" :key="room" :room="room" :role="me.role" :rights="me.rooms.find(x=>x.id===room)?.permissions||[]" :epoch="epoch" :api="api"/>
<Insights ref="report" v-if="room && me.role!=='admin' && (me.role!=='parent'||members.length>0)" :key="me.id+room" :room="room" :role="me.role" :uid="me.id" :members="members" :rights="me.rooms.find(x=>x.id===room)?.permissions||[]" :epoch="epoch" :api="api"/>
<p v-if="!room">暂无可查看的班级，请联系机构确认。</p>
<div v-else id="roster" class="grid">
<section><h3>{{me.rooms.find(x=>x.id===room)?.name}} · {{admin||me.role==='teacher'?'班级成员':'师生信息'}}</h3>
<div class="person" v-for="x in members" :key="x.member"><i>{{x.name[0]}}</i>{{x.name}}<small>{{roles[x.role]}}</small></div>
<p v-if="!members.length">暂无可显示成员</p></section>
<section v-if="admin"><h3>教师授权</h3>
<select v-model="teacher" @change="sync" aria-label="教师"><option v-for="t in me.people.filter(x=>x.role==='teacher')" :value="t.id" :key="t.id">{{t.name}}</option></select>
<label class="item" v-for="(v,k) in labels" :key="k"><input type="checkbox" :disabled="busy||(k!=='view'&&!rights.includes('view'))" :value="k" v-model="rights" @change="!rights.includes('view')&&(rights=[])">{{v}}</label>
<p>取消查看班级并保存，将撤销该班全部权限。</p>
<button class="primary" :disabled="busy||!teacher" @click="run(save)">保存权限</button></section>
<section v-if="me.role==='teacher'"><h3>本班已授权</h3><div class="item" v-for="k in me.rooms.find(x=>x.id===room)?.permissions" :key="k"><Check/>{{labels[k]}}</div></section>
</div>
<Office ref="office" :key="me.id+room" :epoch="epoch" :me="me" :room="room" :api="api" @reload="run(refresh)"/>
</div></main>
<div class="toast" role="status" v-if="msg" @click="msg=''">{{msg}}　×</div>
</template>
<style>
*{box-sizing:border-box}body{margin:0;font:16px system-ui;color:#132f40;background:#f3f8f7}header,b,header div,button,label div,.tabs,.item,.person{display:flex;align-items:center;gap:10px}header{height:76px;justify-content:space-between;padding:0 6%;background:white}b{font-size:22px}svg{width:19px;color:#00785f}b svg{width:32px;height:32px}main{width:min(92%,1000px);margin:45px auto}.welcome,.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.welcome{background:white;margin:9vh auto;border-radius:26px;overflow:hidden;box-shadow:0 18px 70px #14353410}.art{position:relative;overflow:hidden;background:#ccf2e4;padding:12%;border-radius:0;min-height:520px}.art p{font:italic 22px Georgia;color:#236358}.sun,.hill{position:absolute;border-radius:50%}.sun{width:130px;height:130px;background:#ffc761;bottom:25%;right:19%}.hill{width:155%;height:92%;top:62%;left:-65%;background:#48b995;transform:rotate(17deg)}.front{background:#00785f;left:8%;top:69%;transform:rotate(-18deg)}.book{position:absolute;width:150px;height:150px;bottom:9%;left:20%;color:white;stroke-width:1.4;transform:rotate(-10deg)}form{padding:10%}h2{font-size:30px;margin:12px 0}p,header span{color:#526d72;font-size:14px;line-height:1.7}small{font-weight:700;color:#04755e;letter-spacing:1px}label{display:block;margin-top:22px;font-size:14px}label div,select{border:1px solid #cee0db;border-radius:10px;padding:0 13px;height:50px;margin-top:8px;width:100%}input,button,select{font:inherit;color:inherit;background:white}input{border:none;min-width:0;flex:1;outline:none}label div:focus-within{border-color:teal}button{border:none;border-radius:10px;cursor:pointer;justify-content:center;padding:10px;color:#006953}.primary,.active{background:#00785f;color:white}.primary{width:100%;height:50px;margin-top:26px;font-weight:bold}button svg{color:inherit}button:hover{filter:brightness(.94)}button:disabled{opacity:.6}.tabs{flex-wrap:wrap;margin:22px 0}section{background:white;padding:24px;border-radius:18px}h3{margin-top:0}.person{border-top:1px solid #ecf2ef;padding:16px 0}.person small{margin-left:auto}i{background:#dbf5ed;padding:9px 13px;border-radius:50%;font-style:normal}.item{margin:16px 0}.item input{flex:none;width:18px;height:18px;accent-color:#00785f}.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#183848;color:white;padding:12px 20px;border-radius:12px}p button{display:inline;margin-left:15px}
@media(max-width:750px){.grid,.welcome{grid-template-columns:1fr}.welcome{margin:24px auto;gap:0}.art{min-height:132px;padding:22px}.art h1{font-size:19px}.art p,.hill,.book{display:none}.sun{width:66px;height:66px;right:6%;bottom:12%}form{padding:24px}header{padding:0 4%}header div{gap:0}b{font-size:18px}header button{font-size:14px;padding:6px}main{margin:22px auto}}
.workspace{margin:24px auto 60px;overflow-wrap:anywhere}.room-bar{display:flex;align-items:center;justify-content:space-between}.workspace .tabs{margin:10px 0 16px}.workspace :is(section,details,.office,#roster){scroll-margin-top:14px}.workspace .grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}.workspace .tabs button{max-width:100%}
</style>
