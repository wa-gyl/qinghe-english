<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from 'vue'
import {MessagesSquare} from 'lucide-vue-next'
type Row={id:string,student:string,teacher:string|null,body:string,created:string,starts:string|null,ends:string|null,status:string,reply:string|null,handled:string|null,seen:boolean}
const props=defineProps<{room:string,role:string,members:{member?:string,name:string,role:string}[],api:(path:string,body?:object,method?:string)=>Promise<any>}>()
const teacher=props.role==='teacher', parent=props.role==='parent'
const title=teacher?'师生问答与请假审批':parent?'孩子请假':'向老师提问'
const path='classes/'+props.room+'/messages'
const rows=ref<Row[]>([]),busy=ref(false),notice=ref(''),error=ref('')
const target=ref(''),body=ref(''),starts=ref(''),ends=ref(''),draft=ref<Record<string,string>>({})
const choices=computed(()=>props.members.filter(m=>m.role===(parent?'student':'teacher')))
const status:Record<string,string>={pending:teacher?'待处理':parent?'待审批':'待回复',answered:'已回复',approved:'已批准',rejected:'未批准'}
function alertRow(x:Row){return teacher?x.status==='pending':!!x.handled&&!x.seen}
const filter=ref('全部')
const visible=computed(()=>rows.value.filter(x=>{
 if(filter.value==='全部')return true
 if(filter.value==='待处理'||filter.value==='未读')return alertRow(x)
 return filter.value==='请假'?!!x.starts:!x.starts
}))
const count=computed(()=>rows.value.filter(alertRow).length)
let timer:number,version=0
async function load(){
 const id=++version
 try{
  const data:Row[]=await props.api(path)
  if(id!==version)return
  rows.value=data.sort((a,b)=>Number(alertRow(b))-Number(alertRow(a)))
  error.value=''
 }catch(e){if(id===version){rows.value=[];error.value=(e as Error).message}}
}
onMounted(()=>{load();timer=window.setInterval(()=>{if(!document.hidden&&!busy.value)load()},30000)})
onUnmounted(()=>clearInterval(timer))
async function send(action:string,row?:Row){
 if(busy.value)return
 busy.value=true;notice.value=''
 try{
  if(!row){
   const member=target.value||choices.value[0]?.member
   await props.api(path+(parent?'/leave':'/questions'),parent?
    {student:member,starts:starts.value,ends:ends.value,body:body.value}:{teacher:member,body:body.value})
   body.value=starts.value=ends.value=''
   notice.value=parent?'请假申请已提交':'问题已发送'
  }else{
   const seen=action==='seen'
   await props.api(path+'/'+row.id+(seen?'/seen':''),seen?{}:{status:action,reply:draft.value[row.id]},'PUT')
   delete draft.value[row.id]
   notice.value=seen?'已标为已读':status[action]
  }
 }catch(e){notice.value=(e as Error).message}
 finally{await load();busy.value=false}
}
defineExpose({count,leaves:computed(()=>rows.value.filter(x=>alertRow(x)&&x.starts).length)})
</script>
<template>
<details open class="inbox">
 <summary><MessagesSquare/>{{title}}<strong v-if="count">{{count}} {{teacher?'待处理':'未读'}}</strong><span v-else>共 {{rows.length}} 条</span></summary>
 <div class="line"><small>本班消息每 30 秒更新</small><button @click="load" :disabled="busy">刷新消息</button></div>
 <p v-if="error" role="alert">{{error}}</p>
 <form v-if="!teacher" @submit.prevent="send('new')">
  <label>{{parent?'请假学生':'任课教师'}}<select required :value="target||choices[0]?.member" @change="target=($event.target as HTMLSelectElement).value">
   <option v-for="m in choices" :key="m.member" :value="m.member">{{m.name}}</option>
  </select></label>
  <div v-if="parent" class="dates">
   <label>开始日期<input type="date" v-model="starts" required></label>
   <label>结束日期<input type="date" v-model="ends" :min="starts" required></label>
  </div>
  <textarea v-model="body" :aria-label="parent?'请假原因':'我的问题'" :placeholder="parent?'简述请假原因，无需填写隐私细节':'写下你遇到的问题和已经尝试的方法…'" required maxlength="1000"/>
  <button class="primary" :disabled="busy||!body.trim()||!choices.length">{{parent?'提交请假申请':'发送给老师'}}</button>
 </form>
 <p role="status">{{notice}}</p>
 <h4 v-if="!teacher">{{parent?'请假记录':'我的提问'}}</h4>
 <div v-if="teacher||rows.length" class="segments"  aria-label="消息筛选">
  <button v-for="f in teacher?['全部','待处理','提问','请假']:['全部','未读']" :key="f" :aria-pressed="filter===f" @click="filter=f">{{f}}</button>
 </div>
 <p v-if="!visible.length&&!error" class="empty">{{parent?'暂无请假记录':'暂无消息'}}</p>
 <article v-for="x in visible" :key="x.id">
  <div class="line"><strong>{{x.student}} · {{x.starts?'请假':'提问'}}</strong><span :class="{hot:alertRow(x)}">{{status[x.status]}}</span></div>
  <small>{{new Date(x.created).toLocaleString('zh-CN')}} {{x.teacher?' · '+x.teacher:''}}</small>
  <p v-if="x.starts">{{x.starts}} 至 {{x.ends}}</p>
  <p>{{x.body}}</p>
  <div v-if="x.handled" class="reply">{{x.reply}}<br><small>{{new Date(x.handled).toLocaleString('zh-CN')}}</small>
   <button v-if="!teacher&&!x.seen" :disabled="busy" @click="send('seen',x)">标为已读</button>
  </div>
  <template v-else-if="teacher">
   <textarea v-model="draft[x.id]" :aria-label="x.starts?'审批意见':'教师回复'" :placeholder="x.starts?'请填写审批意见':'写下回复…'" maxlength="1000"/>
   <div class="line">
    <button v-if="x.starts" :disabled="busy||!draft[x.id]?.trim()" @click="send('rejected',x)">驳回申请</button>
    <button class="primary" :disabled="busy||!draft[x.id]?.trim()" @click="send(x.starts?'approved':'answered',x)">{{x.starts?'批准请假':'发送回复'}}</button>
   </div>
  </template>
 </article>
</details>
</template>
<style scoped>
.inbox{background:white;border-radius:16px;padding:16px;margin:16px 0}
summary,.line,.dates{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
summary{cursor:pointer;font-weight:650;color:#006953}
summary span,summary strong,.hot{margin-left:auto;background:#e1f6ed;padding:5px 10px;border-radius:14px;font-size:14px}
summary strong,.hot{background:#fff0cf;color:#84450b}
.line{justify-content:space-between}
form{padding:0;display:grid;gap:12px}
label{display:block;flex:1;min-width:132px}
input,textarea{display:block;width:100%;min-width:0;border:1px solid #cee0db;border-radius:10px;padding:10px;font:inherit;margin-top:6px}
textarea{min-height:88px;resize:vertical;margin-bottom:10px}
article{border-top:1px solid #dcebe7;padding:16px 0}
p,.reply{white-space:pre-wrap;overflow-wrap:anywhere}
.reply{background:#effaf6;padding:14px;border-radius:12px}
small{color:#526970}
</style>
