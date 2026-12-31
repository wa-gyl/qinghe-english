<script setup lang="ts">
import {computed,onUnmounted,ref,watch} from 'vue'
import {Workflow,Clock3,ChevronRight} from 'lucide-vue-next'
const props=defineProps<{api:(path:string)=>Promise<any>,epoch:number}>()
const states:Record<string,string>={running:'运行中',success:'已完成',failed:'失败',fallback:'本地回退',blocked:'已拦截',stale:'长时间无更新'}
const roles:Record<string,string>={admin:'管理员',teacher:'教师',student:'学生',parent:'家长'}
type Step={prompt_tokens?:number,completion_tokens?:number,diagnosis?:string,name:string,note:string,status:string,offset:number,ms?:number}
type Task={id:string,kind:string,room?:string,actor?:string,role:string,status:string,started:string,elapsed:number,steps:Step[]}
const kinds=ref<Record<string,string>>({}),items=ref<Task[]>([])
const status=ref(''),kind=ref(''),page=ref(1),more=ref(false),chosen=ref('')
const error=ref(''),busy=ref(false)
const active=computed(()=>items.value.find(x=>x.id===chosen.value)??items.value[0])
const usage=computed(()=>items.value.flatMap(t=>t.steps).filter(s=>s.prompt_tokens!==undefined))
const total=computed(()=>usage.value.reduce((n,s)=>n+(s.prompt_tokens??0)+(s.completion_tokens??0),0))
const duration=(n:number)=>n<1000?n+' ms':(n/1000).toFixed(1)+' 秒'
const time=(s:string)=>new Date(s).toLocaleString('zh-CN',{hour12:false})
let request=0
async function load(reset=false){
 const id=++request
 if(reset){chosen.value='';items.value=[];more.value=false}
 busy.value=true
 try{
  const data=await props.api('admin/tasks?'+new URLSearchParams({status:status.value,kind:kind.value,page:String(page.value)}))
  if(id!==request)return
  items.value=data.items;kinds.value=data.kinds;more.value=data.more;error.value=''
 }catch(e){if(id===request)error.value=e instanceof Error?e.message:'读取失败'}
 finally{if(id===request)busy.value=false}
}
watch([status,kind],()=>{page.value=1})
watch([page,status,kind],()=>load(true),{immediate:true})
watch(()=>props.epoch,()=>load())
const timer=setInterval(()=>{
 if(!document.hidden&&!busy.value&&(page.value===1||items.value.some(x=>x.status==='running')))load()
},5000)
onUnmounted(()=>{clearInterval(timer);request++})
</script>
<template>
<section class="tasks">
 <div class="tools">
  <h3><Workflow/> AI 任务中心</h3>
  <select aria-label="任务类型" v-model="kind"><option value="">全部任务</option><option v-for="(name,id) in kinds" :value="id">{{name}}</option></select>
  <select aria-label="执行状态" v-model="status"><option value="">全部状态</option><option v-for="(name,id) in states" :value="id">{{name}}</option></select>
 </div>
 <p v-if="items.length">本页 {{items.length}} 项任务 · 失败 {{items.filter(t=>t.status==='failed').length}} 项 · {{usage.length?'已上报 '+total.toLocaleString()+' Tokens':'暂无用量上报'}}</p>
 <p v-if="error" role="alert">{{error}} · 请刷新重试</p>
 <p v-if="!items.length&&!error">{{busy?'正在读取…':page>1?'本页已无记录，请返回上一页':status||kind?'没有符合条件的任务':'暂无任务。可在模型与技能中测试连接，或由教师发起备课。'}}</p>
 <div v-if="active" class="panes">
  <div class="history">
   <button v-for="t in items" :key="t.id" :aria-pressed="active.id===t.id" @click="chosen=t.id">
    <strong>{{kinds[t.kind]}}</strong><span :class="t.status">{{states[t.status]}}</span>
    <small>{{time(t.started)}} · {{t.room||roles[t.role]}} · {{duration(t.elapsed)}}</small><ChevronRight/>
   </button>
  </div>
  <article>
   <h3>{{kinds[active.kind]}} <span :class="active.status">{{states[active.status]}}</span></h3>
   <p>{{roles[active.role]}} {{active.actor}} {{active.room}} · {{time(active.started)}}</p>
   <small>任务编号 {{active.id}}</small>
   <p class="diagnosis" v-for="(s,i) in active.steps.filter(x=>x.diagnosis)" :key="i"><b>{{s.name}}</b> · {{s.diagnosis}}</p>
   <h4><Clock3/> 执行流程 · {{duration(active.elapsed)}}</h4>
   <ol>
    <li v-for="(s,i) in active.steps" :key="i" :class="s.status==='running'?active.status:s.status">
     <i>{{i+1}}</i><strong>{{s.name}}</strong>
     <small>{{states[s.status==='running'?active.status:s.status]}} · {{duration(s.ms??Math.max(0,active.elapsed-s.offset))}}</small>
     <p v-if="s.note">{{s.note}}</p>
    </li>
   </ol>
   <p v-if="active.status==='stale'">超过 15 分钟未收到更新，显示最后记录的耗时。</p>
   <small>仅显示执行步骤，不展示提问、作答或模型原文。</small>
  </article>
 </div>
 <div v-if="more||page>1" class="paging">
  <button :disabled="page===1||busy" @click="page--">上一页</button>第 {{page}} 页<button :disabled="!more||busy" @click="page++">下一页</button>
 </div>
</section>
</template>
<style scoped>
.tasks{padding:20px}
.diagnosis{padding:12px 14px;background:#fff2dc;color:#873d0b;border-radius:12px;overflow-wrap:anywhere}
.tools,h3,h4,.paging{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
h3{margin:0 auto 0 0}
.tools{margin-bottom:18px}
.tools select{width:auto;min-width:0;font-size:14px}
.panes{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:20px}
.history{max-height:65vh;overflow:auto}
.history button{display:grid;grid-template-columns:1fr auto;justify-items:start;text-align:left;gap:8px;width:100%;padding:14px;color:#14384a;border:1px solid #dfebe8;margin-bottom:8px}
.history button[aria-pressed=true]{background:#ecfaf5;border-color:#00836b}
.history svg{justify-self:end;width:16px}
article{padding:18px;background:#f7faf9;border-radius:16px;min-width:0}
small,p{font-size:13px;color:#506970;line-height:1.65}
span{font-size:12px;font-weight:600;padding:4px 8px;border-radius:8px;color:var(--tone);background:white}
.failed,[role=alert]{--tone:#bb302a;color:#bb302a}
.blocked,.fallback,.stale{--tone:#965700}
.success{--tone:#00725b}
.running{--tone:#265ac4}
ol{list-style:none;padding:0}
li{position:relative;padding:3px 0 22px 40px}
li:not(:last-child):before{content:'';position:absolute;left:13px;top:26px;bottom:0;border-left:2px solid #bddbd1}
i{padding:0;height:28px;position:absolute;left:0;top:0;background:var(--tone);color:white;font:14px/28px system-ui;width:28px;border-radius:50%;text-align:center}
li small{display:block;color:var(--tone)}
li p{margin:2px 0}
.paging{justify-content:center;margin-top:14px}
@media(max-width:760px){
 .tasks{padding:12px}
 .tools h3{width:100%}
 .tools select{flex:1;padding:9px 4px}
 .panes{grid-template-columns:100%;gap:10px}
 .history{max-height:195px}
 article{padding:14px}
}
</style>
