<script setup lang="ts">
import SpeechSettings from './SpeechSettings.vue'
import SkillLibrary from './SkillLibrary.vue'
import {ref,onMounted,computed} from 'vue'
import {Bot} from 'lucide-vue-next'
const props=defineProps<{api:(path:string,body?:object,method?:string)=>Promise<any>}>()
type Version={id:number,prompt:string,enabled:boolean,created:string}
type Settings={coach?:Record<string,string>,ready:boolean,custom:boolean,enabled:boolean,has_key:boolean,endpoint:string,model:string,vision:string,tutor:boolean,agents:Record<string,string>,active:boolean,override:boolean,prompt:string,default_prompt:string,history:Version[]}
const saved=ref<Settings>(),form=ref<Settings>(),key=ref(''),agent=ref('default')
const msg=ref(''),busy=ref(false),error=ref(false),dirty=ref(false)
const main=computed(()=>agent.value==='default'),vector=computed(()=>agent.value==='embedding')
const names=ref<Record<string,string>>({})
const ranker=computed(()=>agent.value==='rerank')
const service=computed(()=>vector.value||ranker.value)
const custom=computed(()=>main.value||saved.value?.override)
async function run(action:'load'|'save'|'test'|'inherit'|'preferences'|'tutor'|'speaking'|'continuous'){
 if(busy.value)return
 busy.value=true;msg.value='';error.value=false
 const suffix='?agent='+agent.value
 try{
  if(action==='continuous'){
   const r=await props.api('admin/ai/coach-test?agent=tutor&continuous=true',{})
   error.value=r.rounds.length!==2||r.source!=='小禾 AI 讲解'
   msg.value=r.model+' · '+r.rounds.map((x:{text:string,follow_up?:string,source:string},i:number)=>
     '第 '+(i+1)+' 轮 · '+x.source+' · '+x.text+' '+(x.follow_up||'')).join(' / ')+(r.diagnosis?' · '+r.diagnosis:'')
   return
  }
  if(action==='tutor'||action==='speaking'){
   const r=await props.api('admin/ai/coach-test?agent='+action,{})
   error.value=r.source!=='小禾 AI 讲解'
   msg.value=r.model+' · '+r.source+' · '+(r.source==='小禾 AI 讲解'?r.text+' '+(r.follow_up||''):r.diagnosis||r.reason||'未生成合格讲解，请检查助手提示词或任务日志。')
   return
  }
  if(action==='test'){
   await props.api('admin/ai/test'+suffix,{})
   msg.value=ranker.value?'重排序服务连接成功。':vector.value?'连接成功，已取得向量。':'连接成功，文本模型已返回有效 JSON。'
   return
  }
  if(action==='preferences'&&form.value){
   await props.api('admin/agents/'+agent.value,{prompt:form.value.prompt,enabled:form.value.active},'PUT')
   msg.value='教学偏好和启用状态已保存。'
  }
  if(action==='inherit'){
   if(!confirm('移除该助手的独立配置和密钥？'+(service.value?'该检索服务将暂停。':'将改用机构默认模型。')))return
   await props.api('admin/agents/'+agent.value+'/model',undefined,'DELETE')
   msg.value='独立配置已移除。'
  }
  if(action==='save'&&form.value){
   const {endpoint,model,vision,enabled,tutor}=form.value
   await props.api('admin/ai'+suffix,{endpoint,model,vision,enabled,tutor,key:key.value},'PUT')
   msg.value=enabled?'配置已保存，请测试连接。':'已停用并保留配置。'
  }
  key.value=''
  const data:Settings=await props.api('admin/ai'+suffix)
  names.value=data.agents
  saved.value=data
  form.value=!main.value&&!data.override?{...data,endpoint:'',model:'',vision:'',enabled:true}:{...data}
  dirty.value=false
 }catch(e){msg.value=(e as Error).message;error.value=true}
 finally{busy.value=false}
}
function switchAgent(e:Event){
 const el=e.target as HTMLSelectElement
 if((dirty.value||changed.value)&&!confirm('放弃当前未保存的修改？')){el.value=agent.value;return}
 agent.value=el.value;form.value=saved.value=undefined;key.value='';run('load')
}
const changed=computed(()=>form.value?.prompt!==saved.value?.prompt||form.value?.active!==saved.value?.active)
onMounted(()=>run('load'))
</script>
<template>
<section class="ai">
 <SpeechSettings :api="api"/>
 <details open>
  <summary><Bot/> AI 管理中心 · 模型、提示词与技能 <span>{{saved?.ready?'模型已配置':'未启用或使用本地功能'}}</span></summary>
  <label>配置范围<select :value="agent" :disabled="busy" @change="switchAgent">
   <option value="default">机构默认模型与学生授权</option>
   <option v-for="(name,id) in names" :key="id" :value="id">{{name}}</option>
  </select></label>
  <template v-if="form&&saved">
   <SkillLibrary v-if="!service" :key="agent" :api="api" :agent="agent"/>
   <fieldset :disabled="busy">
    <div v-if="main&&saved.coach" class="coachTests">
     <b>小禾学生问答</b>
     <div v-for="key in (['tutor','speaking'] as const)" :key="key">
      <button type="button" :disabled="dirty||!!saved.coach[key]" @click="run(key)">实测{{names[key]}}</button>
      <small>{{saved.coach[key]||'配置就绪，尚需实测'}}</small>
     </div>
     <button type="button" :disabled="dirty||!!saved.coach.tutor" @click="run('continuous')">实测连续教学 · 两轮</button>
     <small>两轮通常调用四次模型，可能产生费用。使用固定示例，分别测试讲解和复核，遇到 JSON 模式不兼容时可能重试，不读取学生资料。</small>
    </div>
    <fieldset v-if="!main" class="prefs" :disabled="dirty">
     <label class="toggle"><input type="checkbox" v-model="form.active">启用{{names[agent]}}</label>
     <template v-if="!service">
      <label>教学提示词<textarea rows="7" maxlength="2000" v-model="form.prompt"/></label>
      <small>仅调整教学方法和表达习惯。身份、工具权限、输出格式与学生防泄题规则由系统控制。</small>
      <div class="actions">
       <button @click="form.prompt=saved.default_prompt">恢复默认提示词</button>
       <select v-if="saved.history.length" aria-label="载入历史提示词" @change="e=>{const el=e.target as HTMLSelectElement;form!.prompt=saved!.history[+el.value].prompt;el.value=''}">
        <option value="" disabled selected>载入历史版本</option>
        <option v-for="(v,i) in saved.history" :key="v.id" :value="i">#{{v.id}} · {{new Date(v.created).toLocaleString()}}</option>
       </select>
      </div>
     </template>
     <button class="primary" :disabled="!changed||dirty" @click="run('preferences')">保存助手设置</button>
    </fieldset>
    <p v-if="main">兼容 OpenAI Chat Completions。关闭默认模型总开关会暂停全部外部调用，包括独立模型。</p>
    <p v-else-if="ranker">独立配置兼容 /rerank 的接口。查询与最多 20 个授权片段将发给该服务。异常时沿用本地排序。</p>
    <p v-else-if="vector">需要独立配置兼容 OpenAI Embeddings 的接口。更换模型后请重新为资料生成向量。未配置时使用关键词检索。</p>
    <p v-else>{{saved.override?'已指定独立服务商。':'当前沿用机构默认模型。如需单独指定服务商，请填写下方配置。'}}</p>
    <form @submit.prevent="run('save')" @input="dirty=true"><fieldset :disabled="changed">
     <label>API 接口地址<input required type="url" v-model.trim="form.endpoint" :placeholder="ranker?'https://api.example.com/v1/rerank':vector?'https://api.example.com/v1/embeddings':'https://api.example.com/v1/chat/completions'"></label>
     <small>填写完整公网 HTTPS 地址，默认端口。首次单独配置或更换地址须填写密钥。</small>
     <small v-if="!service">DeepSeek 官方接口填写 https://api.deepseek.com/chat/completions，文本模型可用 deepseek-v4-flash。</small>
     <label>API Key<input type="password" autocomplete="new-password" :required="!custom||!saved.has_key||form.endpoint!==saved.endpoint" v-model.trim="key" :placeholder="custom&&saved.has_key?'已加密保存，留空保留原密钥':'不含 Bearer 前缀'"></label>
     <div class="models">
      <label>{{ranker?'重排序模型':vector?'向量模型':'文本模型'}}<input required maxlength="90" v-model.trim="form.model" placeholder="服务商提供的模型 ID"></label>
      <label v-if="main||agent==='grade'">视觉模型（选填）<input maxlength="90" v-model.trim="form.vision" placeholder="照片批改使用，留空沿用文本模型"></label>
     </div>
     <label class="toggle"><input type="checkbox" v-model="form.enabled">{{main?'启用本机构外部模型':'启用该独立接口'}}</label>
     <template v-if="main">
      <label class="toggle"><input type="checkbox" v-model="form.tutor" :disabled="!form.enabled">允许小禾使用 AI 讲解和学习提示</label>
      <small>开启后，问题、最近六轮对话、当前及上次讨论的课文、作业题干与已审核的教材片段可能发送至助教、口语、向量和重排序服务。普通问题可显示经复核的讲解和追问，作业只给提示。请先确认数据授权。</small>
     </template>
     <div class="actions">
      <button class="primary" :disabled="!dirty||changed">保存配置</button>
      <button type="button" :disabled="dirty||changed||!saved.ready" @click="run('test')">{{ranker?'测试重排序':vector?'测试向量模型':'测试文本模型'}}</button>
      <button type="button" v-if="!main&&saved.override" @click="run('inherit')">{{service?'移除接口配置':'改用机构默认模型'}}</button>
     </div>
    </fieldset></form>
    <small>测试只发送固定示例，可能产生费用。{{busy?'正在处理…':''}}</small>
   </fieldset>
  </template>
  <button v-else-if="!busy" @click="run('load')">重新加载</button>
  <p v-if="msg" role="status" :class="{error}">{{msg}}</p>
 </details>
</section>
</template>
<style scoped>
.coachTests{background:var(--wash);padding:16px;border-radius:14px;margin:12px 0}
.coachTests div{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:10px 0}
.coachTests button{background:var(--tint);color:var(--brand)}

.ai{margin:14px 0;padding:18px;overflow-wrap:anywhere}
summary{cursor:pointer;font-weight:600;color:#006953}
summary svg{vertical-align:middle;margin-right:5px}
summary span{display:inline-block;border-radius:14px;background:#e1f6ed;font-size:13px;padding:4px 10px;margin-left:6px}
fieldset,form{min-width:0;margin:0;padding:0;border:0}
.prefs{background:#f3f8f7;padding:12px;border-radius:12px;margin-top:12px}
label{display:block;margin:12px 0 5px}
input:not([type=checkbox]),select,textarea{display:block;width:100%;padding:12px;border:1px solid #c8dcd6;border-radius:9px;font:inherit;margin-top:6px}
.models{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:0 14px}
.toggle,.actions{display:flex;align-items:center;gap:8px}
.toggle input{width:18px;height:18px;flex:none}
.actions{flex-wrap:wrap;margin:16px 0 8px}
button:not(.primary){background:#e1f6ed}
.error{color:#af2525}
</style>
