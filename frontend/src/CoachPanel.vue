<script setup lang="ts">
import {ref} from 'vue'
import {Send, Sparkles} from 'lucide-vue-next'
type Reply={source:string,text:string,skill:string,materials:number}
const props=defineProps<{skills:{id:string,name:string}[],disabled?:boolean,send:(text:string,skill:string)=>Promise<Reply>}>()
const question=ref(''),skill=ref(''),reply=ref<Reply>(),error=ref(''),pending=ref(false)
const examples=['怎样判断时态？','怎么记住单词？','如何复习错题？']
async function ask(text=question.value,method=skill.value){
 if(!text.trim()||props.disabled||pending.value)return
 pending.value=true;error.value='';reply.value=undefined
 try{reply.value=await props.send(text.trim(),method)}
 catch(e){error.value=(e as Error).message}
 finally{pending.value=false}
}
defineExpose({ask})
</script>
<template>
<div class="coach">
 <div class="heading"><b><Sparkles/>问小禾</b>
 <select aria-label="学习方法" v-model="skill" :disabled="pending">
  <option value="">自动选择方法</option>
  <option v-for="s in skills" :key="s.id" :value="s.id">{{s.name}}</option>
 </select></div>
 <div class="examples" v-if="!skill">
  <button v-for="q in examples" :key="q" @click="question=q;reply=undefined;error=''">{{q}}</button>
 </div>
 <textarea aria-label="向小禾提问" v-model="question" :disabled="pending" maxlength="400" rows="2" placeholder="说说你卡在哪一步…" @input="reply=undefined;error=''"/>
 <small>只提示学习方法，不给答案。请勿填写个人信息。</small>
 <button class="green" :disabled="disabled||pending||!question.trim()" @click="ask()"><Send/>{{pending?'正在思考…':'发送问题'}}</button>
 <p v-if="error" role="alert">{{error}}</p>
 <div v-if="reply" role="status" class="answer">
  <b>{{reply.skill}}</b><p>{{reply.text}}</p>
  <small>{{reply.source}}<template v-if="reply.materials"> · 检索到 {{reply.materials}} 段已授资料</template></small>
 </div>
</div>
</template>
<style scoped>
.coach{display:grid;gap:12px;min-width:0;color:var(--ink)}
.heading,.examples{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.heading{justify-content:space-between}
.heading b{color:var(--brand);font-size:18px}
.coach select{width:auto;max-width:100%;margin:0;padding:9px;font-size:14px}
.examples button{background:white;color:var(--brand);border:1px solid var(--edge);font-size:14px;padding:9px;min-height:42px}
.coach textarea{margin:0;min-height:78px;resize:vertical;font:inherit;background:white}
.coach small{color:#49665d;line-height:1.6}
.coach .green{background:var(--brand);color:white;min-height:46px}
.answer{border-radius:14px;padding:15px;background:white;border:1px solid var(--edge);line-height:1.65}
.answer p{margin:6px 0}
[role=alert]{color:#ad2734;margin:0}
</style>
