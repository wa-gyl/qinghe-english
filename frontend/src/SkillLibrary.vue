<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {Blocks,Plus} from 'lucide-vue-next'
type Skill={group?:string,id:string,name:string,instructions:string,agents:string[],enabled:boolean,builtin:boolean}
const props=defineProps<{api:(path:string,body?:object,method?:string)=>Promise<any>,agent:string}>()
const names=ref<Record<string,string>>({}),items=ref<Skill[]>([]),busy=ref(false),message=ref(''),error=ref(false)
const filter=ref(props.agent==='default'?'':props.agent)
const draft=ref<Skill>()
const kind=ref('')
const visible=computed(()=>items.value.filter(s=>(!filter.value||s.agents.includes(filter.value))&&
 (!kind.value||kind.value===(s.group|| (s.builtin?'基础':'自定义')))))
const path='admin/skills'
async function refresh(){
 const data=await props.api(path)
 items.value=data.items;names.value=data.agents
}
async function run(action:()=>Promise<void>,success=''){
 if(busy.value)return
 busy.value=true;error.value=false;message.value=''
 try{await action();message.value=success}
 catch(e){message.value=(e as Error).message;error.value=true}
 finally{busy.value=false}
}
onMounted(()=>run(refresh))
function edit(s?:Skill){
 message.value=''
 draft.value=s?{...s,agents:[...s.agents],id:s.builtin?'':s.id,name:s.builtin?s.name+'（副本）':s.name}
              :{id:'',name:'',instructions:'',agents:filter.value?[filter.value]:[],enabled:true,builtin:false}
}
function write(s:Skill){
 const {name,instructions,agents,enabled}=s
 return props.api(s.id?path+'/'+s.id:path,{name,instructions,agents,enabled},s.id?'PUT':'POST')
}
function save(){
 if(!draft.value)return
 const s=draft.value
 run(async()=>{
  await write(s)
  if(filter.value&&!s.agents.includes(filter.value))filter.value=''
  kind.value='自定义';draft.value=undefined
  await refresh()
 },'技能已保存，下次调用时生效。')
}
function toggle(s:Skill){
 run(async()=>{
  if(s.builtin)await props.api(path+(s.group?'/special/':'/basic/')+s.id+'?enabled='+!s.enabled,{},'PUT')
  else await write({...s,enabled:!s.enabled})
  await refresh()
 },s.enabled?'已停用该技能。':s.group?'已开放，教师刷新后可在备课和出题时选择。':'已启用该技能。')
}
function remove(s:Skill){
 if(confirm('确认从本机构所有关联助手中删除「'+s.name+'」？'))run(async()=>{
  await props.api(path+'/'+s.id,undefined,'DELETE')
  await refresh()
 },'已删除该技能。')
}
</script>
<template>
<details class="skills">
 <summary><Blocks/> 教学技能库 · Skills <small>{{visible.filter(s=>s.enabled).length}} / {{visible.length}} 已启用</small></summary>
 <p>基础和自定义技能启用后自动生效。课程和专项需先开放，再由教师按次选择。仅填写教学方法，不要放入密钥、学生资料或程序代码。基础技能可复制后调整。</p>
 <div role="status" v-if="message||busy" :class="{error}">{{busy?'处理中…':message}}</div>
 <fieldset :disabled="busy">
  <template v-if="draft">
   <h4>{{draft.id?'编辑技能':'新增技能'}}</h4>
   <label>技能名称<input maxlength="60" v-model.trim="draft.name" placeholder="例如 绘本精读"></label>
   <label>教学步骤<textarea rows="5" maxlength="2000" v-model.trim="draft.instructions" placeholder="说明适用场景、教学步骤和检查标准。例如，绘本课先看图预测，再分段阅读，最后让学生用自己的话复述。"/></label>
   <strong>应用到哪些助手</strong>
   <div class="targets"><label v-for="(name,id) in names" :key="id"><input type="checkbox" v-model="draft.agents" :value="id">{{name}}</label></div>
   <label class="check"><input type="checkbox" v-model="draft.enabled">启用技能</label>
   <div class="row"><button class="primary" :disabled="!draft.name||!draft.instructions||!draft.agents.length" @click="save">保存技能</button><button @click="draft=undefined;message=''">取消</button></div>
  </template>
  <template v-else>
   <div class="row">
    <select aria-label="按助手筛选技能" v-model="filter"><option value="">全部教学助手</option><option v-for="(n,id) in names" :key="id" :value="id">{{n}}</option></select>
    <select aria-label="按类型筛选技能" v-model="kind"><option value="">全部类型</option><option>课程</option><option>专项</option><option>基础</option><option>自定义</option></select>
    <button class="primary" @click="edit()"><Plus/>新增技能</button>
   </div>
   <p v-if="!visible.length">当前筛选下没有技能，请切换助手或类型。</p>
   <div class="list">
    <article v-for="s in visible" :key="s.id">
     <strong>{{s.name}}</strong> <small>{{s.group||(s.builtin?'基础':'自定义')}} · {{s.group?(s.enabled?'已开放':'未开放'):(s.enabled?'已启用':'已停用')}}</small>
     <p>{{s.agents.map(a=>names[a]).join('、')}}</p>
     <div class="steps">{{s.instructions}}</div>
     <div class="row">
      <button @click="toggle(s)">{{s.group?(s.enabled?'停止开放':'开放选用'):(s.enabled?'停用':'启用')}}</button>
      <button v-if="!s.group" @click="edit(s)">{{s.builtin?'复制为自定义':'编辑'}}</button>
      <button v-if="!s.builtin" class="error" @click="remove(s)">删除</button>
     </div>
    </article>
   </div>
  </template>
 </fieldset>
</details>
</template>
<style scoped>
.skills{margin-top:14px;border:1px solid #cfe6e0;border-radius:14px;padding:15px}
summary{cursor:pointer;color:#006953;font-weight:650}
summary svg{vertical-align:middle}
small{font-weight:400;color:#486966}
fieldset{padding:0;border:0;min-width:0;margin:0}
.row,.check,.targets label{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:10px}
select,input:not([type=checkbox]),textarea{border:1px solid #bbd6ce;background:white;padding:10px;font:inherit;border-radius:9px;width:100%;margin:6px 0 12px}
select{max-width:215px;margin:0}
input[type=checkbox]{width:18px;height:18px}
.list,.targets{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));margin-top:14px}
.targets{grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:6px}
.list{max-height:520px;overflow:auto}
article{background:#f2f8f7;padding:15px;border-radius:10px;min-width:0}
article p{margin:5px 0}
.steps{white-space:pre-wrap;font-size:14px;line-height:1.65}
button:not(.primary){background:white;border:1px solid #cfe6e0}
.error{color:#a82f25}
</style>
