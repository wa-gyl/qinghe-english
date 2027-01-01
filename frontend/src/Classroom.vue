<script setup lang="ts">
import {useReadiness} from './readiness'
const missing=useReadiness()
import VoiceLab from './VoiceLab.vue'
import CoachPanel from './CoachPanel.vue'
import FoxBuddy from './FoxBuddy.vue'
import ReadCheck from "./ReadCheck.vue"
import {computed,ref,onBeforeUnmount,watch} from 'vue'
import {Volume2,Mic,Pause,ChevronLeft,ChevronRight,Upload,BookOpen} from 'lucide-vue-next'
type Item={id:string,filename:string,published:boolean,revision:number,position:number|null}
type Deck=Item & {title:string,pages:{text:string,script:string,approved:boolean}[],source:{text:string,restricted:boolean}[],voice:string,accent:string,speed:number,offset_char:number}
const chat=ref(true)
defineEmits<{home:[]}>()
const props=defineProps<{recommendation?:string,studentName:string,initial?:string,room:string,teacher:boolean,api:(url:string,body?:object,method?:string,signal?:AbortSignal)=>Promise<any>,epoch:number}>()
const coach=ref<InstanceType<typeof CoachPanel>>()
const skills=ref<{id:string,name:string}[]>([])
const live=ref(false)
const base='classes/'+props.room+'/decks'
const list=ref<Item[]>([]),deck=ref<Deck>(),idx=ref(0),page=computed(()=>deck.value?.pages[idx.value])
const busy=ref(false),msg=ref(''),dirty=ref(false),status=ref('准备好了')
const accent=ref('en-US'),voice=ref(''),speed=ref(1),offset=ref(0),voices=ref<SpeechSynthesisVoice[]>([])
const synth=window.speechSynthesis
const choices=computed(()=>voices.value.filter(v=>v.lang.replace('_','-').toLowerCase()===accent.value.toLowerCase()))
const speaking=ref(false),paused=ref(false),recording=ref(false),clip=ref(''),asking=ref(false)
let utterance:SpeechSynthesisUtterance|undefined, recorder:MediaRecorder|undefined, timeout:number|undefined
let session=0
function updateVoices(){voices.value=synth?.getVoices()??[]}
updateVoices()
synth?.addEventListener('voiceschanged',updateVoices)
function stopSpeech(){
 utterance=undefined
 synth?.cancel();speaking.value=paused.value=false
 status.value='准备好了'
}
function stopRecord(){
 clearTimeout(timeout)
 if(recorder?.state==='recording')recorder.stop()
 recorder?.stream.getTracks().forEach(t=>t.stop())
 recording.value=false;status.value='准备好了'
}
function reset(){
 session++
 stopSpeech();stopRecord()
 if(clip.value)URL.revokeObjectURL(clip.value)
 clip.value='';offset.value=0
}
function close(){
 reset();deck.value=undefined;dirty.value=false
}
function leave(){return !dirty.value||confirm('有未保存的课件修改，确认离开？')}
defineExpose({leave})
function warn(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=true}}
window.addEventListener('beforeunload',warn)
onBeforeUnmount(()=>{reset();synth?.removeEventListener('voiceschanged',updateVoices);window.removeEventListener('beforeunload',warn);clearInterval(poll)})
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{await fn()}catch(e){msg.value=(e as Error).message}finally{busy.value=false}
}
async function refresh(){
 const data:Item[]=await props.api(base)
 list.value=data
 const d=deck.value
 if(!props.teacher&&d&&!data.some(x=>x.id===d.id&&x.revision===d.revision)){
  close();msg.value='课件已更新或撤回，请重新选择。'
 }
}
watch(()=>props.epoch,(_,previous)=>run(async()=>{
 await refresh()
 if(!props.teacher)skills.value=await props.api(base+'/coach/skills')
 if(previous===undefined&&props.initial&&list.value.some(x=>x.id===props.initial))await open(props.initial)
}),{immediate:true})
const poll=window.setInterval(()=>{
 if(!props.teacher&&deck.value&&!busy.value)refresh().catch(()=>{close();msg.value='暂时无法核验权限，请重新打开。'})
},15000)
async function open(id:string){
 const d:Deck=await props.api(base+'/'+id)
 reset();deck.value=d;idx.value=d.position??0;dirty.value=false
 offset.value=d.offset_char??0;voice.value=d.voice||'';accent.value=d.accent||'en-US';speed.value=d.speed||1
}
function upload(e:Event){
 const input=e.target as HTMLInputElement,file=input.files?.[0]
 input.value=''
 if(!file)return
 run(async()=>{
  const r=await props.api(base+'?filename='+encodeURIComponent(file.name),file)
  await refresh();await open(r.id)
 })
}
async function publish(value:boolean){
 const d=deck.value!
 if(value&&!confirm('已核对所有勾选页、标题和讲稿，不含答案或隐私信息？发布后学生从新版第一页学习。'))return
 if(!value&&d.published&&!confirm('此操作将撤回本班学生版，确认继续？'))return
 const result=await props.api(base+'/'+d.id,{title:d.title,revision:d.revision,pages:d.pages,publish:value},'PUT')
 d.published=value;d.revision=result.revision;dirty.value=false
 msg.value=value?'学生版已发布':'草稿已保存，学生不可见'
 await refresh()
}
async function draft(){
 const p=page.value!
 if(!confirm('确认材料已脱敏？如已配置模型，将发送本页文字生成讲稿，替换现有讲稿。'))return
 const r=await props.api(base+'/'+deck.value!.id+'/script',{text:p.text})
 p.script=r.script;msg.value=r.source;dirty.value=true
}
async function save(){
 const d=deck.value
 if(!d||props.teacher)return
 await props.api(base+'/'+d.id+'/position',{revision:d.revision,page:idx.value,offset:offset.value,
   accent:accent.value,voice:voice.value,speed:speed.value},'PUT')
}
async function turn(next:number){
 reset();idx.value=next
 await save()
}
function speak(script=false){
 if(!synth){msg.value='当前设备不支持语音合成，请使用文字学习。';return}
 stopSpeech();msg.value=''
 const value=script?page.value!.script:page.value!.text.slice(offset.value)
 const u=new SpeechSynthesisUtterance(value)
 utterance=u
 u.lang=script&&/[一-龥]/.test(value)?'zh-CN':accent.value
 if(u.lang===accent.value)u.voice=choices.value.find(v=>v.voiceURI===voice.value)??null
 u.rate=speed.value
 const start=offset.value
 u.onboundary=e=>{if(utterance===u&&!script)offset.value=start+e.charIndex}
 u.onend=()=>{if(utterance===u){stopSpeech();if(!script){offset.value=0;run(save)}}}
 u.onerror=()=>{if(utterance===u){stopSpeech();msg.value='当前设备无法朗读，请安装对应语音包或切换声线。'}}
 speaking.value=true;status.value=script?'正在讲解':'正在朗读';synth.speak(u)
}
function pause(){
 if(paused.value){synth.resume();paused.value=false;status.value='正在朗读'}
 else{synth.pause();paused.value=true;status.value='暂停中';run(save)}
}
async function record(){
 if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('请使用支持录音的浏览器，通过 HTTPS 或 localhost 访问。')
 stopSpeech()
 const token=session
 let stream:MediaStream
 try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}catch{throw Error('未获得麦克风权限，可继续文字学习。')}
 if(token!==session){stream.getTracks().forEach(t=>t.stop());return}
 const chunks:Blob[]=[]
 try{
  const r=new MediaRecorder(stream);recorder=r
  r.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
  r.onstop=()=>{
   stream.getTracks().forEach(t=>t.stop())
   if(token!==session)return
   recording.value=false;status.value='准备好了'
   if(!chunks.length){msg.value='没有录到声音，请重试';return}
   if(clip.value)URL.revokeObjectURL(clip.value)
   clip.value=URL.createObjectURL(new Blob(chunks,{type:r.mimeType}))
  }
  r.onerror=()=>{stopRecord();msg.value='录音失败，请重试'}
  r.start();recording.value=true;status.value='正在倾听'
  timeout=window.setTimeout(stopRecord,60000)
 }catch{stream.getTracks().forEach(t=>t.stop());throw Error('无法启动录音')}
}
async function ask(text:string,skill:string,conversation:string,redo=false,signal?:AbortSignal){
 const d=deck.value
 asking.value=true;status.value='思考中'
 try{
  return d?await props.api(base+'/'+d.id+'/ask',{revision:d.revision,page:idx.value,text,skill,conversation,redo},'POST',signal)
          :await props.api(base+'/coach',{text,skill,conversation,redo},'POST',signal)
 }finally{asking.value=false;status.value='准备好了'}
}
</script>
<template>
<Teleport to="body" v-if="!teacher&&!deck">
<CoachPanel :recommendation="recommendation" v-show="chat" full :active="chat" :student-name="studentName" :base="base+'/coach/history'" :api="api"
 :memory-url="base+'/coach/memory'" :skills="skills" :send="ask" @library="chat=false" @home="$emit('home')"/>
</Teleport>
<section v-show="teacher||deck||!chat" class="lesson">
<button v-if="!teacher&&!deck" :disabled="live" @click="chat=true">返回小禾对话</button>
<div class="line"><h3><BookOpen/> {{teacher?'教学课件':'小禾 AI 课堂'}}</h3>
<button v-if="deck" :disabled="busy" @click="leave()&&run(async()=>{await save();close();await refresh()})">返回课件列表</button>
<button v-else @click="run(refresh)">刷新</button></div>
<p v-if="busy||msg" role="status">{{busy?'正在处理…':msg}}</p>
<VoiceLab v-if="!teacher&&(!deck?!chat:page)" :key="(deck?.id||'home')+idx" :api="api" :base="base"
 :lesson="deck&&page?{id:deck.id,revision:deck.revision,page:idx,text:page.text}:undefined"
 :accent="accent" :voice="voice" :speed="speed" :disabled="busy||asking||recording||speaking" @active="live=$event"/>
<fieldset :disabled="busy||asking||live">
<template v-if="!deck">
<h3 v-if="!teacher">班级课件</h3>
<label class="upload" v-if="teacher"><Upload/> 上传 PPT 或 PPTX · 最大 32 MB<input type="file" accept=".ppt,.pptx" @change="upload"></label>
<p v-if="!list.length">当前班级暂无课件。</p>
<button v-for="d in list" class="entry" :key="d.id" @click="run(()=>open(d.id))">
<BookOpen/><span>{{d.filename}}</span><small>{{teacher?(d.published?'已发布':'私有草稿'):d.position===null?'开始学习':'继续第 '+(d.position+1)+' 页'}}</small><ChevronRight/></button>
</template>
<template v-else-if="page">
<div v-if="teacher" @input="dirty=true">
<div class="line"><strong>{{deck.filename}}</strong><a :href="'/api/v1/'+base+'/'+deck.id+'/original'">下载原件 · PowerPoint 播放</a></div>
<label>学生版标题<input maxlength="80" v-model="deck.title"></label>
<p>教学原件和教师备注不发给学生。仅发布勾选页的文字与讲稿，图片与动画请在原件中查看。</p>
<div class="line"><button v-for="(s,i) in deck.source" :class="{active:i===idx}" @click="idx=i">{{i+1}}{{deck.pages[i].approved?' ✓':s.restricted?' !':''}}</button></div>
<div class="columns">
<div class="slide"><progress class="reading-track" :max="deck.pages.length" :value="idx+1" aria-label="当前课件页码"/><small>原件文字 · 第 {{idx+1}} 页</small><p v-if="deck.source[idx].restricted">旧版、隐藏或疑似答案页，默认隔离。请仅手工录入安全内容。</p>
<pre>{{deck.source[idx].text||'没有可提取文字'}}</pre></div>
<div>
<label>学生可见文字<textarea maxlength="4000" v-model="page.text" @input="page.approved=false"/></label>
<button :disabled="!page.text.trim()||!!missing('lesson')" :title="missing('lesson')"  @click="page.approved=false;run(draft)">生成本页讲稿</button><small class="aiReason">{{missing('lesson')}}</small>
<label>讲稿<textarea maxlength="2500" v-model="page.script" @input="page.approved=false"/></label>
<label class="check"><input type="checkbox" v-model="page.approved">已核对本页，允许发布</label>
</div></div>
<div class="line"><button @click="run(()=>publish(false))">{{deck.published?'撤回并保存草稿':'保存草稿'}}</button>
<button class="green" @click="run(()=>publish(true))">发布 {{deck.pages.filter(x=>x.approved).length}} 页</button></div>
</div>
<template v-else>
<div class="line"><h2>{{deck.filename}}</h2><small>{{idx+1}} / {{deck.pages.length}}</small></div>
<div class="columns">
<div>
<div class="slide"><small>READ ALONG　/　{{accent}}</small>
<pre>{{page.text}}</pre>
<button class="green" :disabled="recording" @click="speak()"><Volume2/>{{offset?'继续朗读':'朗读本页'}}</button>
<button v-if="speaking" @click="pause"><Pause/>{{paused?'继续':'暂停'}}</button>
<button :disabled="recording" @click="offset=0;speak()">重读</button></div>
<div class="line controls">
<select aria-label="口音" v-model="accent" @change="voice='';stopSpeech();run(save)"><option value="en-GB">英式</option><option value="en-US">美式</option></select>
<select aria-label="声线" v-model="voice" @change="stopSpeech();run(save)"><option value="">系统默认声线</option><option v-for="v in choices" :value="v.voiceURI">{{v.name}}</option></select>
<select aria-label="语速" v-model.number="speed" @change="stopSpeech();run(save)"><option v-for="s in [0.5,0.75,1,1.25,1.5]" :value="s">{{s}} ×</option></select></div>
<p v-if="!choices.length">未检测到该口音的设备声线，可安装语音包后重试。</p>
<div class="line"><button :disabled="recording||!idx" @click="run(()=>turn(idx-1))"><ChevronLeft/>上一页</button>
<button :disabled="recording||idx+1===deck.pages.length" @click="run(()=>turn(idx+1))">下一页<ChevronRight/></button></div>
<ReadCheck v-if="!live&&!recording&&!speaking" :key="idx+accent" :text="page.text" :accent="accent"/>
</div>
<aside><div class="line"><FoxBuddy :mode="recording?'listen':asking?'think':speaking&&!paused?'talk':'idle'"/><b>小禾老师</b><small>{{status}}</small></div>
<div class="practice"><strong>跟读练习</strong><p>限 60 秒，录音仅本页试听，不发送给模型。翻页或离开会清除录音。</p>
<button v-if="!recording" @click="run(record)"><Mic/>{{clip?'重新录制':'开始录音'}}</button>
<button v-else @click="stopRecord">停止录音</button>
<audio v-if="clip&&!recording" :src="clip" controls/>
<button :disabled="recording||speaking" @click="coach?.ask('请根据本页课文给我一个跟读练习方法','pronunciation_coach')">小禾口语陪练</button>
</div>
<p class="script">{{page.script||'听一遍，再试着自己读一遍吧。'}}</p>
<button v-if="page.script" :disabled="recording" @click="speak(true)">听讲解</button>
<CoachPanel ref="coach" :key="deck.id" :page="idx+1" :skills="skills" :send="ask" :disabled="recording||speaking"/></aside></div>
</template>
</template>
</fieldset>
</section>
</template>
<style scoped>
.lesson aside .coach{margin-top:18px}
.lesson{overflow-wrap:anywhere}fieldset{border:0;margin:0;padding:0;min-width:0}.line,.controls,.entry,h3,.check,.upload{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.line{justify-content:space-between;margin:10px 0}h3{margin:0}button,a{font-size:15px;color:#00745c}button{display:inline-flex;margin:4px 0}.green,.active{background:#00765e;color:white}.entry{width:100%;text-align:left;border-bottom:1px solid #d9eae4;padding:18px 5px}.entry span{flex:1}.upload,.practice,.script{background:#f2f7f6;border-radius:12px;padding:16px}.upload{margin-bottom:16px}.columns{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:22px}.slide{background:#dbf6ec;padding:26px;border-radius:18px;align-self:start;margin-top:14px}pre,.script{white-space:pre-wrap;line-height:1.7}.slide pre{font:600 22px/1.65 system-ui;max-height:405px;overflow:auto}.script{font-size:16px;color:#193b43}textarea,input:not([type=checkbox]),select{display:block;border:1px solid #cfdfda;border-radius:10px;font:inherit;width:100%;padding:10px;margin-top:7px}textarea{min-height:112px}input[type=checkbox]{flex:none;accent-color:teal;width:20px;height:20px}.controls select{width:auto;max-width:100%;flex:1;min-width:79px}.controls select:nth-child(2){flex:2}audio{width:100%}p[role=status]{color:#805115;background:#fff6de;padding:12px}@media(max-width:730px){.lesson{padding:14px}.columns{grid-template-columns:minmax(0,1fr)}.slide{padding:16px}.slide pre{font-size:19px}.controls select{font-size:13px;padding:6px}}
</style>
