<script setup lang="ts">
import {ref} from 'vue'
import {useReadiness} from './readiness'
const props=defineProps<{room:string,api:(path:string,body?:object)=>Promise<any>}>()
const missing=useReadiness()
const agent=ref('tutor'),busy=ref(false),reply=ref(''),error=ref('')
type Task={kind:string,status:string,diagnosis:string,started:string}
const tasks=ref<Task[]>(),taskError=ref('')
const status:Record<string,string>={success:'完成',failed:'失败',fallback:'已降级',running:'执行中',blocked:'已拦截'}
async function load(){
 taskError.value=''
 try{tasks.value=await props.api('ai/my-tasks')}catch(e){taskError.value=(e as Error).message}
}
async function preview(){
 busy.value=true;reply.value=error.value=''
 try{
  const r=await props.api('ai/coach-preview',{agent:agent.value,room:props.room})
  reply.value=r.text
 }catch(e){error.value=(e as Error).message}
 finally{busy.value=false;if(tasks.value)load()}
}
</script>
<template>
<div class="teacherTools">
<details>
 <summary>小禾实测 · 固定示例</summary>
 <p>使用当前班级权限，仅测试文字回复，可能产生模型费用。不会读取学生资料或保存学生对话。</p>
 <div class="actions">
  <select aria-label="小禾测试场景" v-model="agent" :disabled="busy" @change="reply=error=''">
   <option value="tutor">英语助教 · 怎样判断时态？</option>
   <option value="speaking">口语陪练 · 怎么练习重音？</option>
  </select>
  <button class="primary" :disabled="busy||!room||!!missing(agent)" @click="preview">{{busy?'实测中…':'开始实测'}}</button>
 </div>
 <p class="aiReason" v-if="!room||missing(agent)">{{!room?'请联系管理员安排任教班级':missing(agent)}}</p>
 <p role="alert" v-if="error">{{error}}</p>
 <p v-if="reply" role="status">{{reply}}</p>
</details>
<details @toggle="($event.target as HTMLDetailsElement).open&&load()">
 <summary>我的 AI 任务 · 最近 10 条</summary>
 <button @click="load">刷新记录</button>
 <p role="alert" v-if="taskError">{{taskError}}</p>
 <p v-else-if="tasks&&!tasks.length">暂无任务</p>
 <article v-for="(item,i) in tasks" :key="i">
  <strong>{{item.kind}} · {{status[item.status]||item.status}}</strong>
  <small>{{new Date(item.started).toLocaleString()}}</small>
  <p class="aiReason" v-if="item.diagnosis">{{item.diagnosis}}</p>
 </article>
</details>
</div>
</template>
<style scoped>
.teacherTools{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:12px;margin-bottom:16px;align-items:start}
details{border:1px solid #dbe9e4;background:white;border-radius:16px;padding:16px}
summary{cursor:pointer;color:#08745e;font-weight:650}
.actions{display:flex;flex-wrap:wrap;gap:10px}
select{flex:1;min-width:0}
article{border-top:1px solid #e6efec;padding:10px 0}
small{display:block;margin-top:4px}
p{font-size:14px;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere}
</style>
