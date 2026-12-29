<script setup lang="ts">
import {ref,nextTick,watch} from 'vue'
import {Send, Sparkles} from 'lucide-vue-next'
type Reply={conversation:string,source:string,text:string,skill:string,materials:number,follow_up?:string,reason?:string,citation?:number}
const props=defineProps<{skills:{id:string,name:string}[],disabled?:boolean,page?:number,homework?:boolean,send:(text:string,skill:string,conversation:string)=>Promise<Reply>}>()
const question=ref(''),skill=ref(''),error=ref(''),pending=ref(false)
const turns=ref<{question:string,page?:number,reply:Reply}[]>([])
const log=ref<HTMLElement>()
let token=''
function clear(){
 turns.value=[];token='';error.value='';question.value='';skill.value=''
}
watch(()=>props.page,()=>{question.value='';error.value=''})
async function ask(text=question.value,method=skill.value){
 if(!text.trim()||props.disabled||pending.value)return
 pending.value=true;error.value=''
 try{
  const reply=await props.send(text.trim(),method,token)
  token=reply.conversation
  turns.value.push({question:text.trim(),page:props.page,reply})
  if(turns.value.length>6)turns.value.shift()
  question.value=''
  await nextTick()
  if(log.value)log.value.scrollTop=log.value.scrollHeight
 }catch(e){error.value=(e as Error).message}
 finally{pending.value=false}
}
defineExpose({ask})
</script>
<template>
<div class="coach">
 <div class="heading"><b><Sparkles/>问小禾</b>
 <select v-if="!homework" aria-label="学习方法" v-model="skill" :disabled="pending">
  <option value="">自动选择方法</option>
  <option v-for="s in skills" :key="s.id" :value="s.id">{{s.name}}</option>
 </select></div>
 <div v-if="turns.length" class="heading"><small>最近 {{turns.length}} 轮 · 仅本次学习</small>
  <button :disabled="pending" @click="clear">清空对话</button>
 </div>
 <div v-if="turns.length" ref="log" class="dialog" role="log" aria-label="与小禾的对话" tabindex="0">
 <div v-for="({question:sent,page:at,reply},i) in turns" :key="i">
  <p class="sent"><span v-if="at">第 {{at}} 页 · </span>{{sent}}</p>
 <div class="answer">
  <b>{{reply.skill}}</b><p>{{reply.text}}</p>
  <p v-if="reply.follow_up" class="follow">{{reply.follow_up}}</p>
  <small>{{reply.source}}<template v-if="reply.citation"> · 参考本次检索的第 {{reply.citation}} 段已授资料</template><template v-else-if="reply.materials"> · 检索到 {{reply.materials}} 段已授资料</template></small>
  <small v-if="reply.reason" class="reason">{{reply.reason}}，这次先用本地提示。</small>
 </div>
 </div></div>
 <div class="examples" v-if="!skill">
  <button v-for="q in (turns.length?['换个方式讲','下一步呢？']:homework?['从哪里入手？','怎么检查？']:page?['讲讲这一页','带我跟读']:['怎样判断时态？','怎么记住单词？','如何复习错题？'])" :key="q" :disabled="pending" @click="question=q;error=''">{{q}}</button>
 </div>
 <textarea aria-label="向小禾提问" v-model="question" :disabled="pending" maxlength="400" rows="2" :placeholder="turns.length?'说说你的想法，或接着问…':'说说你卡在哪一步…'" @input="error=''"/>
 <small>小禾讲方法，不代答。请勿填写个人信息。</small>
 <button class="green" :disabled="disabled||pending||!question.trim()" @click="ask()"><Send/>{{pending?'正在思考…':turns.length?'继续对话':'发送问题'}}</button>
 <p v-if="error" role="alert">{{error}}</p>
</div>
</template>
<style scoped>
.dialog{max-height:min(46vh,440px);overflow:auto;overflow-wrap:anywhere;padding-right:4px}
.sent{max-width:90%;margin:12px 0 8px auto;width:fit-content;background:var(--brand);color:white;padding:10px 14px;border-radius:16px 16px 3px 16px;line-height:1.55}
.coach{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;min-width:0;color:var(--ink)}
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
.answer .follow{background:var(--wash);padding:12px;border-radius:12px;color:var(--brand);font-weight:600}
.answer .reason{display:block;color:#855716}
[role=alert]{color:#ad2734;margin:0}
</style>
