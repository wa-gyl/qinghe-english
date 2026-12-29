<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import {AudioLines,Mic,Volume2,Square} from 'lucide-vue-next'
import FoxBuddy from './FoxBuddy.vue'
type Scene={id:string,title:string,prompt:string}
type Report={total:number,accuracy:number,fluency:number,complete:number,words:{word:string,score:number,tip:string}[]}
const props=defineProps<{api:(path:string,body?:object)=>Promise<any>,base:string,accent:string,voice:string,speed:number,disabled:boolean,lesson?:{text:string,id:string,page:number,revision:number}}>()
const emit=defineEmits<{active:[boolean]}>()
const expanded=ref(!props.lesson)
const options=ref<{scenes:Scene[],samples:string[],talk:boolean,rate:boolean}>()
const mode=ref<'talk'|'rate'>(props.lesson?'rate':'talk'),scene=ref('school'),sentence=ref(0)
const state=ref<'idle'|'listen'|'think'|'talk'>('idle'),active=computed(()=>state.value!=='idle')
const note=ref(''),report=ref<Report>(),turns=ref<{text:string,reply:string,adaptive:boolean}[]>([])
const prompt=computed(()=>options.value?.scenes.find(x=>x.id===scene.value)?.prompt||'')
const lines=computed(()=>props.lesson?props.lesson.text.split(/[.!?。！？\n]+/).map(x=>x.trim())
 .filter(x=>/^[A-Za-z’',;: -]{1,180}$/.test(x)&&/[A-Za-z]/.test(x)):options.value?.samples||[])
let run=0,stream:MediaStream|undefined,context:AudioContext|undefined,timer:number|undefined,conversation=''
onMounted(async()=>{
 try{
  options.value=await props.api(props.base+'/voice/options')
  if(!options.value?.talk)mode.value='rate'
 }catch(e){note.value=(e as Error).message}
})
function reset(){
 note.value='';report.value=undefined;turns.value=[];conversation=''
}
function stop(message=''){
 run++;clearTimeout(timer)
 stream?.getTracks().forEach(t=>t.stop());stream=undefined
 if(context)void context.close()
 context=undefined
 if(state.value==='talk')window.speechSynthesis?.cancel()
 state.value='idle';emit('active',false);note.value=message
}
function hidden(){if(document.hidden&&active.value)stop('页面已隐藏，练习已暂停。')}
document.addEventListener('visibilitychange',hidden)
onBeforeUnmount(()=>{document.removeEventListener('visibilitychange',hidden);stop()})
function speak(text:string,next=false){
 const id=run
 if(!window.speechSynthesis){stop('这台设备不支持朗读，请换用支持语音的浏览器。');return}
 state.value='talk';emit('active',true)
 const u=new SpeechSynthesisUtterance(text)
 u.lang=props.accent;u.rate=props.speed
 u.voice=speechSynthesis.getVoices().find(v=>v.voiceURI===props.voice&&v.lang.replace('_','-')===props.accent)??null
 u.onend=()=>{if(id===run){clearTimeout(timer);if(next)listen(id);else stop()}}
 u.onerror=()=>{if(id===run)stop('无法播放，请检查设备英文声线。')}
 timer=window.setTimeout(()=>stop('朗读超时，请重试。'),30000)
 speechSynthesis.speak(u)
}
async function start(){
 reset()
 const id=++run
 state.value='think';emit('active',true)
 try{
  context=new AudioContext({sampleRate:16000})
  await context.resume()
  if(id!==run)return
  if(context.sampleRate!==16000)throw Error()
  await context.audioWorklet.addModule('/voice-capture.js')
  if(id!==run)return
  const mic=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}})
  if(id!==run){mic.getTracks().forEach(t=>t.stop());return}
  stream=mic
  if(mode.value==='talk'){
   mic.getAudioTracks()[0].enabled=false
   speak(prompt.value,true)
  }else listen(id)
 }catch{if(id===run)stop('请检查麦克风权限，并使用支持音频采集的 HTTPS 浏览器。')}
}
function listen(id:number){
 const ctx=context!,mic=stream!
 state.value='listen';mic.getAudioTracks()[0].enabled=true
 const node=new AudioWorkletNode(ctx,'qinghe-utterance')
 const input=ctx.createMediaStreamSource(mic)
 input.connect(node).connect(ctx.destination)
 timer=window.setTimeout(()=>stop('录音超时，请重试。'),23000)
 node.port.onmessage=async({data})=>{
  if(id!==run)return
  clearTimeout(timer);input.disconnect();node.disconnect()
  mic.getAudioTracks()[0].enabled=false
  if(!data){stop('没有听到声音，请靠近麦克风再试。');return}
  state.value='think'
  try{
   const bytes=new Uint8Array(data)
   let raw=''
   for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192))
   const d=props.lesson
   const query=d?'?deck='+d.id+'&revision='+d.revision+'&page='+d.page:''
   timer=window.setTimeout(()=>stop('语音处理超时，请重试。'),45000)
   const r=await props.api(props.base+'/voice/'+mode.value+query,{pcm:btoa(raw),scene:scene.value,accent:props.accent,sentence:sentence.value,conversation})
   if(id!==run)return
   clearTimeout(timer)
   if(mode.value==='rate'){report.value=r;stop();return}
   turns.value.push(r);conversation=r.conversation
   speak(r.reply,!r.done)
  }catch(e){if(id===run)stop((e as Error).message)}
 }
}
</script>
<template>
<small v-if="options&&!lesson&&!options.talk&&!options.rate">云端语音暂未开放，仍可在课件中录音试听。</small>
<div v-if="note&&!options" role="alert">{{note}}</div>
<section class="voiceLab" v-if="options&&(lesson?options.rate&&lines.length:options.talk||options.rate)">
 <button v-if="lesson" :aria-expanded="expanded" :disabled="active" @click="expanded=!expanded"><AudioLines/>本页发音评测 {{expanded?'−':'＋'}}</button>
 <template v-if="expanded">
 <b v-if="!lesson"><AudioLines/>小禾口语练习室</b>
 <div v-if="!lesson" class="modes">
  <button v-if="options.talk" :aria-pressed="mode==='talk'" :disabled="active" @click="mode='talk';reset()">语音对话</button>
  <button v-if="options.rate" :aria-pressed="mode==='rate'" :disabled="active" @click="mode='rate';reset()">发音评测</button>
 </div>
 <select v-if="mode==='talk'" aria-label="口语场景" v-model="scene" :disabled="active" @change="reset">
  <option v-for="s in options.scenes" :key="s.id" :value="s.id">{{s.title}}</option>
 </select>
 <select v-else aria-label="评测原句" v-model="sentence" :disabled="active" @change="reset">
  <option v-for="(line,i) in lines" :key="i" :value="i">{{line}}</option>
 </select>
 <div class="guide"><FoxBuddy v-if="!lesson" :mode="state"/><strong>{{mode==='talk'?turns.at(-1)?.reply||prompt:lines[sentence]}}</strong></div>
 <div v-if="turns.length" class="history">
  <div v-for="(t,i) in turns" :key="i"><small>我</small> {{t.text}}<br><small>小禾 · {{i===4?'完成':t.adaptive?'AI 追问':'场景练习'}}</small> {{t.reply}}</div>
 </div>
 <p role="status">{{note||(state==='listen'?'正在听，请说英语。停顿后自动发送。':state==='think'?'正在准备或处理语音…':state==='talk'?'小禾正在朗读…':'录音发送至 Azure Speech，不在本系统保存。请勿说出个人信息。')}}</p>
 <div class="modes">
  <button v-if="active" class="stop" @click="stop()"><Square/>结束</button>
  <template v-else>
   <button class="start" :disabled="disabled" @click="start"><Mic/>{{mode==='talk'?'开始对话':'开始评测'}}</button>
   <button v-if="mode==='rate'" :disabled="disabled" @click="speak(lines[sentence])"><Volume2/>听示范</button>
  </template>
 </div>
 <div v-if="report" class="result" aria-live="polite">
  <b>综合 {{report.total}} 分</b>
  <p>准确度 {{report.accuracy}} · 流利度 {{report.fluency}} · 完整度 {{report.complete}}</p>
  <div v-for="(w,i) in report.words" :key="i">
   <button :class="{weak:w.tip}" :disabled="active||disabled" @click="speak(w.word)"><Volume2/>{{w.word}} · {{w.score}}</button>
   <small>{{w.tip}}</small>
  </div>
 </div>
</template>
</section>
</template>
<style scoped>
.voiceLab{padding:16px;background:linear-gradient(130deg,#e6f6ff,#e2f9ef);border:1px solid #cfece2;border-radius:18px;overflow-wrap:anywhere;margin:14px 0;color:var(--ink);min-width:0}
.voiceLab select{max-width:100%;margin:12px 0;display:block;width:100%;text-overflow:ellipsis}
.voiceLab b{font-size:18px}
.guide,.modes,.result>div{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.guide strong{flex:1;min-width:100px;font-size:20px;line-height:1.5}
.modes{margin-top:12px}
.voiceLab button{background:white;color:var(--brand);min-height:44px;padding:10px 14px}
.voiceLab button[aria-pressed=true],.voiceLab .start{color:white;background:var(--brand)}
.voiceLab .stop{color:white;background:#ab353d}
.voiceLab p,small{font-size:14px;line-height:1.65;color:#405f58}
.result,.history{padding:14px;background:white;border-radius:14px;margin-top:12px}
.result>div,.history>div{padding:8px 0;border-top:1px solid var(--edge);line-height:1.6}
.result .weak{color:#94471a;background:#fff1da}
</style>
