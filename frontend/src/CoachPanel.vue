<script setup lang="ts">
import {ref,nextTick,watch,onMounted,onBeforeUnmount,computed} from 'vue'
import MarkdownIt from 'markdown-it'
import {ArrowUp,ChevronLeft,History,SquarePen,Plus,Mic,Volume2,RotateCcw,Lightbulb,BookOpen,Ellipsis,Trash2,Pencil,Square,X,Headphones,House,Sparkles,Copy,RefreshCw} from 'lucide-vue-next'
import FoxBuddy from './FoxBuddy.vue'
type Memory={revision:string,stage:string,skill:string,note:string,pending:boolean,updated:string}
type Reply={sources?:string[],stage?:string,practice_hint?:boolean,conversation?:string,source:string,text:string,follow_up?:string,reason?:string,citation?:number,blocked?:boolean,
 examples?:{en:string,zh:string}[],quiz?:{stem:string,options:string[]}}
type Turn={question:string,page?:number,reply:Reply,picked?:number}
type Thread={id:string,title:string}
const props=defineProps<{skills:{id:string,name:string}[],disabled?:boolean,page?:number,homework?:boolean,full?:boolean,active?:boolean,recommendation?:string,studentName?:string,
 memoryUrl?:string,base?:string,api?:(path:string,body?:object,method?:string)=>Promise<any>,
 send:(text:string,skill:string,conversation:string,redo?:boolean,signal?:AbortSignal)=>Promise<Reply>}>()
const emit=defineEmits<{home:[],library:[]}>()
const md=new MarkdownIt({html:false,breaks:true,linkify:false}).disable(['link','image','autolink','html_block','html_inline'])
const question=ref(''),skill=ref(''),error=ref(''),pending=ref(false),waiting=ref('')
const turns=ref<Turn[]>([]),log=ref<HTMLElement>(),field=ref<HTMLTextAreaElement>()
const panel=ref(''),threads=ref<Thread[]>([]),thread=ref(''),remember=ref(false),saving=ref(false)
const memory=ref<Memory>(),tracking=ref(false)
const root=ref<HTMLElement>()
const practiceIndex=computed(()=>{
 const end=turns.value.length-1
 for(let i=end;i>=0&&i>end-6;i--){
  const turn=turns.value[i]
  if((turn.page??undefined)!==props.page||turn.reply.blocked)return -1
  if(!turn.reply.practice_hint)return turn.reply.quiz?i:-1
 }
 return -1
})
const activeQuiz=computed(()=>turns.value[practiceIndex.value]?.reply.quiz)
function shownQuiz(i:number){
 if(i===turns.value.length-1&&activeQuiz.value)return activeQuiz.value
 if(i!==practiceIndex.value)return turns.value[i].reply.quiz
}
let token='',version=0,controller:AbortController|undefined,utterance:SpeechSynthesisUtterance|undefined
const menu=(id:string)=>panel.value=panel.value===id?'':id
function stop(){controller?.abort();controller=undefined;pending.value=false;waiting.value=''}
function clear(){
 stop();tracking.value=false;remember.value=false;turns.value=[];token='';error.value='';question.value='';skill.value='';thread.value='';version=0;panel.value=''
 nextTick(resize)
}
watch(()=>props.page,()=>{question.value='';error.value=''})
function resize(){
 const el=field.value
 if(el){el.style.height='auto';el.style.height=Math.min(124,el.scrollHeight)+'px'}
}
async function scroll(newReply=false){
 await nextTick()
 const box=log.value
 if(box){
  box.scrollTop=box.scrollHeight
  const start=newReply?box.querySelector('.exchange:last-child .responseBlock'):null
  if(start)box.scrollTop+=Math.min(0,start.getBoundingClientRect().top-box.getBoundingClientRect().top-12)
 }
 resize()
}
async function list(){
 if(props.api&&props.base)threads.value=await props.api(props.base)
}
async function memoryAction(action:'load'|'resume'|'forget'|'save'){
 const api=props.api,url=props.memoryUrl
 if(!api||!url||pending.value||saving.value)return
 const previous=memory.value
 saving.value=true
 try{
  if(action==='load'){
   const data=await api(url)
   memory.value=data.revision?data:undefined
  }else if(action==='resume'&&previous){
   const data=await api(url+'/resume?revision='+previous.revision,{},'POST')
   clear()
   token=data.conversation
   tracking.value=true
   turns.value=[{question:data.turn.question,reply:{...data.turn,text:data.turn.reply}}]
   await scroll()
  }else if(action==='forget'&&previous){
   if(!confirm('清除本班学习记忆？当前对话和单独保存的历史仍会保留。如需完全重新开始，请再点新对话。'))return
   await api(url+'?revision='+previous.revision,undefined,'DELETE')
   memory.value=undefined
   tracking.value=false
   panel.value=''
  }else if(action==='save'&&token){
   memory.value=await api(url,{conversation:token,revision:previous?.revision},'PUT')
  }
 }catch(e){
  tracking.value=false
  error.value='学习记忆未同步。'+(e as Error).message
 }finally{saving.value=false}
}
function toggleMemory(event:Event){
 if(tracking.value){
  tracking.value=false
  return
 }
 if(memory.value&&!confirm('用本次学习进度替换本班上次的记忆？')){(event.target as HTMLInputElement).checked=false;return}
 tracking.value=true
 if(turns.value.at(-1)?.reply.source==='小禾 AI 讲解')memoryAction('save')
}
async function manage(action:string,id=thread.value){
 if(!props.api||!props.base||saving.value||pending.value)return
 const url=props.base+'/'+id
 saving.value=true;error.value=''
 try{
  if(action==='open'){
   const data=await props.api(url)
   clear();thread.value=id;remember.value=true;token=data.conversation;version=data.version
   turns.value=data.turns.map((x:Reply&{question:string,reply:string})=>({question:x.question,reply:{...x,text:x.reply}}))
   await scroll()
  }else if(action==='rename'){
   const title=prompt('对话名称',threads.value.find(x=>x.id===id)?.title)?.trim()
   if(!title)return
   if(title.length>48)throw Error('名称最多 48 个字')
   await props.api(url,{title},'PUT')
  }else if(action==='delete'){
   if(!confirm('永久删除这组对话？'))return
   await props.api(url,undefined,'DELETE')
   if(id===thread.value)clear()
  }
  await list()
 }catch(e){error.value=(e as Error).message}
 finally{saving.value=false}
}
async function ask(text=question.value,method=skill.value,redo=false){
 const sent=text.trim()
 if(!sent||props.disabled||saving.value||pending.value)return
 const request=new AbortController()
 const timer=window.setTimeout(()=>{
  if(controller!==request||!pending.value)return
  stop()
  error.value='等待回复超时，请稍后重试。'
  if(!redo)question.value=sent
  nextTick(resize)
 },90000)
 controller=request;pending.value=true;error.value='';panel.value='';waiting.value=sent;question.value=''
 scroll()
 try{
  const reply=await props.send(sent,method,token,redo,request.signal)
  if(request.signal.aborted)return
  token=reply.conversation||''
  if(redo)turns.value.pop()
  turns.value.push({question:sent,page:props.page,reply})
  waiting.value='';pending.value=false
  if(tracking.value&&reply.source==='小禾 AI 讲解')await memoryAction('save')
  await scroll(true)
  if(remember.value&&props.api&&props.base&&!reply.blocked){
   saving.value=true
   try{
    const saved=await props.api(props.base,{thread:thread.value||null,version,conversation:token,replace:redo})
    thread.value=saved.id;version=saved.version
    await list()
   }catch(e){error.value='历史同步失败，请重新打开对话。'+(e as Error).message}
   finally{saving.value=false}
  }
 }catch(e){
  if(!request.signal.aborted){
   error.value=e instanceof TypeError?'网络连接中断，请检查网络后重试。':e instanceof SyntaxError?'服务响应异常，请稍后重试。':(e as Error).message
   if(!redo)question.value=sent
  }
 }finally{window.clearTimeout(timer);if(controller===request){stop();resize()}}
}
function exampleHtml(text:string,first:string){
 const html=md.renderInline(text)
 return html.replace(/<strong>([a-z]+?)(es|s|ed|ing)<\/strong>/gi,(match,base,ending)=>
  first.includes('**'+base+'**')?`<strong>${base}<mark>${ending}</mark></strong>`:match)
}
function speak(text:string){
 if(!window.speechSynthesis){error.value='当前设备不支持英文朗读';return}
 speechSynthesis.cancel()
 utterance=new SpeechSynthesisUtterance(text.replace(/\*/g,''));utterance.lang='en-US';utterance.rate=.88
 utterance.onerror=e=>{if(!['interrupted','canceled'].includes(e.error))error.value='请检查设备的英文语音'}
 speechSynthesis.speak(utterance)
}
async function copy(text:string){
 try{await navigator.clipboard.writeText(text)}catch{error.value='请长按文字复制'}
}
function viewport(){
 if(!root.value||!props.full)return
 const v=window.visualViewport
 root.value.style.height=(v?.height||window.innerHeight)+'px'
 root.value.style.top=(v?.offsetTop||0)+'px'
}
function activate(){
 if(!props.full)return
 const app=document.getElementById('app')
 if(app)app.inert=!!props.active
 if(props.active){viewport();scroll()}else{stop();panel.value=''}
}
watch(()=>props.active,activate)
onMounted(()=>{
 if(!props.full)return
 activate();manage('list').then(()=>memoryAction('load'))
 window.visualViewport?.addEventListener('resize',viewport)
 window.visualViewport?.addEventListener('scroll',viewport)
})
onBeforeUnmount(()=>{
 stop()
 if(utterance)window.speechSynthesis?.cancel()
 if(!props.full)return
 const app=document.getElementById('app')
 if(app)app.inert=false
 window.visualViewport?.removeEventListener('resize',viewport)
 window.visualViewport?.removeEventListener('scroll',viewport)
})
defineExpose({ask})
</script>
<template>
<div ref="root" class="coach" :class="{immersive:full,compact:!full,showHistory:panel==='history'}" @keydown.esc="panel=''">
 <button v-if="panel==='history'" class="shade" aria-label="收起历史" @click="panel=''"/>
 <div v-if="full" class="shelf">
  <button class="brand" @click="emit('home')"><img src="/sprout.svg" alt="">青禾英语</button>
  <button class="new" :disabled="saving" @click="clear"><Plus/>新对话</button>
  <div class="caption"><History/>历史对话<button aria-label="收起历史" @click="panel=''"><X/></button></div>
  <div class="historyList">
   <p v-if="!threads.length">还没有保存的对话</p>
   <div v-for="t in threads" :key="t.id" :class="{chosen:t.id===thread}">
    <button class="thread" @click="manage('open',t.id)">{{t.title}}</button>
    <button aria-label="重命名" @click="manage('rename',t.id)"><Pencil/></button>
    <button aria-label="删除" @click="manage('delete',t.id)"><Trash2/></button>
   </div>
  </div>
  <button class="library" @click="emit('library')"><BookOpen/>班级课件与口语</button>
  <button class="person" @click="emit('home')"><House/>{{studentName}} · 返回首页</button>
 </div>
 <div v-if="full" class="mini">
  <img src="/sprout.svg" alt="青禾英语">
  <button aria-label="首页" @click="emit('home')"><House/></button>
  <button aria-label="课件" @click="emit('library')"><BookOpen/></button>
  <button class="selected" aria-label="小禾 AI"><Headphones/></button>
  <button aria-label="历史对话" @click="menu('history')"><History/></button>
 </div>
 <div class="chatMain">
  <div class="chatTop">
   <button v-if="full" class="back" aria-label="返回首页" @click="emit('home')"><ChevronLeft/></button>
   <strong>{{homework?'小禾 · 解题思路':page?'小禾 · 第 '+page+' 页':'小禾 AI'}}</strong>
   <small class="memoryStatus" v-if="full&&tracking">记忆已开启</small>
   <button v-if="full" class="historyBtn" aria-label="历史对话" @click="menu('history')"><History/></button>
   <button :disabled="saving" aria-label="新对话" class="newBtn" @click="clear"><SquarePen/><span>新对话</span></button>
   <button aria-label="更多" @click="menu('tools')"><Ellipsis/></button>
  </div>
  <div ref="log" class="stream" role="log" aria-label="与小禾的对话">
   <div class="column">
    <div v-if="!turns.length&&!pending" class="welcomeFox">
     <FoxBuddy v-if="full"/><strong>{{homework?'卡在哪一步了？':page?'这页有什么想问的？':'今天想学点什么？'}}</strong>
     <div class="resumeCard" v-if="full&&recommendation">
      <b>今日到期 · {{recommendation}}</b>
      <p>试着用一个新例句，检查自己还记不记得。</p>
      <button @click="ask('请用一道新题带我复习「'+recommendation+'」，让我先试，不要给答案。')">跟小禾复习</button>
     </div>
     <div class="resumeCard" v-if="full&&memory">
      <b>{{memory.skill}} · {{memory.pending?'有一道待完成练习':memory.stage}}</b>
      <p>{{memory.note}}</p>
      <button :disabled="saving" @click="memoryAction('resume')">接着上次学 <ArrowUp/></button>
      <small>续学时会将摘要用于 AI 讲解并更新进度，可在「更多」中关闭。</small>
     </div>
     <div class="actions">
      <button v-if="full" @click="emit('library')"><BookOpen/>学课文 · 练口语</button>
      <button v-for="q in (homework?['从哪里入手？','怎么检查？']:page?['讲讲这一页','带我跟读']:['怎样判断时态？','怎么记住单词？'])" @click="ask(q)">{{q}}</button>
     </div>
    </div>
    <div v-for="({question:sent,page:at,reply:r,picked},i) in turns" :key="i" class="exchange">
     <div class="sent">{{at?'第 '+at+' 页 · ':''}}{{sent}}</div>
     <div class="responseBlock">
      <div class="avatar"><FoxBuddy/></div>
      <div class="bodyText">
       <strong class="foxName">小禾</strong>
       <div class="prose" v-html="md.render(r.text)"/>
       <div v-if="r.examples?.length" class="examples">
        <div v-for="e in r.examples">
         <div><div lang="en" v-html="exampleHtml(e.en,r.examples[0].en)"/><small v-html="md.renderInline(e.zh)"/></div>
         <button :aria-label="'朗读 '+e.en" @click="speak(e.en)"><Volume2/></button>
        </div>
       </div>
       <p v-if="r.follow_up">{{r.follow_up}}</p>
       <div v-if="shownQuiz(i)" class="quiz">
        <strong><Sparkles/>{{r.practice_hint?'回到这道题':'试一试'}}</strong><p>{{shownQuiz(i)?.stem}}</p>
        <div class="options"><button v-for="(o,j) in shownQuiz(i)?.options" :disabled="pending||saving||i!==turns.length-1||!activeQuiz" :class="{picked:picked===j||turns[i+1]?.question==='我想试试：'+o}"
         @click="turns[i].picked=j;ask('我想试试：'+o)">{{'ABC'[j]}}　{{o}}</button></div>
       </div>
       <small class="origin" v-if="r.sources?.length">本轮查阅 · {{r.sources.join('、')}}</small>
       <small v-if="r.reason||r.citation||r.source!=='小禾 AI 讲解'" class="origin">{{r.citation?'参考授权资料 · '+r.citation:r.source}}{{r.reason?' · '+r.reason:''}}</small>
       <div v-if="i===turns.length-1&&!pending" class="actions">
        <button @click="ask(activeQuiz?'再来一道':'换个方式讲')"><RefreshCw/>{{activeQuiz?'再来一道':'换个方式讲'}}</button>
        <button @click="ask(activeQuiz?(r.practice_hint?'再给点提示':'给我提示'):homework?'下一步呢？':'来一道练习')"><Lightbulb/>{{activeQuiz?(r.practice_hint?'再给点提示':'给我提示'):homework?'下一步呢？':'来一道练习'}}</button>
        <button v-if="!homework&&!r.blocked&&!activeQuiz" @click="ask('下一步呢？')">下一步</button>
        <button v-if="!homework&&!r.blocked&&(at??undefined)===page" aria-label="重新回答" @click="ask(sent,skill,true)"><RotateCcw/></button>
        <button aria-label="复制" @click="copy(r.text)"><Copy/></button>
       </div>
      </div>
     </div>
    </div>
    <template v-if="waiting"><div class="sent">{{waiting}}</div><div class="thinking"><FoxBuddy mode="think"/>小禾正在思考…</div></template>
   </div>
  </div>
  <div class="composeArea column">
   <div v-if="panel==='tools'" class="toolsBox">
    <button v-if="full" @click="emit('library')"><BookOpen/>班级课件与口语陪练</button>
    <label v-if="!homework">学习方法<select v-model="skill"><option value="">自动选择</option><option v-for="s in skills" :value="s.id">{{s.name}}</option></select></label>
    <template v-if="full">
     <label><input type="checkbox" :checked="tracking" :disabled="pending||saving" @change="toggleMemory">记住学习进度</label>
     <small>本班仅保留最新一份学习摘要和待做练习，90 天未更新自动过期。关闭后停止更新。新对话需主动选择续学。</small>
     <button v-if="memory" :disabled="pending||saving" @click="memoryAction('forget')">清除本班学习记忆</button>
    </template>
    <label v-if="full"><input type="checkbox" v-model="remember" :disabled="!!thread||pending||saving">保存本次对话</label>
    <small v-if="full">开启后从下一次回复开始保存，包含最近上下文。仅本人可查看，保留最近 50 轮，停止更新 30 天后过期。新建对话可切换保存方式。</small>
    <small>请勿输入个人信息。小禾会讲解方法，不代答。</small>
   </div>
   <div v-if="error" role="alert">{{error}}<button v-if="question.trim()&&!pending&&!saving" @click="ask()">重新发送</button><button @click="error=''">关闭</button></div>
   <div class="composer">
    <button aria-label="学习工具" @click="menu('tools')"><Plus/></button>
    <textarea ref="field" v-model="question" rows="1" maxlength="400" aria-label="向小禾提问" :placeholder="skill?skills.find(s=>s.id===skill)?.name+'…':'问问小禾…'" @input="resize"
     @keydown.enter.exact="e=>{if(!e.isComposing){e.preventDefault();ask()}}"/>
    <button v-if="full" aria-label="口语陪练" @click="emit('library')"><Mic/></button>
    <button v-if="pending" class="send" aria-label="停止等待" @click="stop"><Square/></button>
    <button v-else class="send" :disabled="disabled||saving||!question.trim()" aria-label="发送" @click="ask()"><ArrowUp/></button>
   </div>
  </div>
 </div>
</div>
</template>
<style scoped>
:global(body:has(#app[inert])){overflow:hidden}
.coach{--pine:#00785d;--ink:#152824;--mist:#edf9f5;--edge:#dcece7;color:var(--ink);background:white;overflow-wrap:anywhere;line-height:1.65;container-type:inline-size}
.immersive{position:fixed;inset:0;z-index:100;display:flex;height:100dvh;overscroll-behavior:none}
.compact{border:1px solid var(--edge);border-radius:18px;min-width:0}
.coach button{font:inherit;line-height:1.4;background:transparent;color:var(--pine);min-height:42px;min-width:40px;gap:8px;padding:8px;border:0;margin:0;cursor:pointer}
.coach button:hover:not(:disabled){background:#e7f6ef;filter:none}
.coach button:focus-visible{outline:3px solid #71c9ad;outline-offset:-2px}
.coach button:disabled{cursor:default}
.coach button svg{width:21px;height:21px;flex:none;color:inherit}
.coach p,.coach small,.coach label{font:inherit;color:inherit;letter-spacing:normal;margin:0}
.coach small{display:block;font-size:14px;color:#546b65}
.shelf,.mini{display:flex;flex-direction:column;background:linear-gradient(160deg,#eef9f5,#e6f5ef);padding:24px 18px 18px;width:clamp(250px,21vw,310px);gap:14px}
.shelf button{justify-content:flex-start;color:#173d33}
.shelf .brand{font-size:22px;font-weight:750;margin-bottom:10px}
.brand img,.mini img{width:36px}
.shelf .new{border:1px solid #128469;background:#ffffff80;font-weight:650;color:var(--pine);padding-left:16px}
.caption,.historyList>div,.chatTop,.actions,.options,.composer,.quiz strong,.thinking,.sent,.examples>div,.responseBlock{display:flex;align-items:center;gap:10px}
.caption{padding:10px 8px 0;font-size:14px;color:#516d63}
.caption button,.mini,.back,.historyBtn,.newBtn,.shade{display:none}
.historyList{overflow:auto;flex:1}
.historyList p{color:#68857b;font-size:14px;padding:0 8px}
.historyList>div{border-radius:12px;margin-bottom:5px;gap:0}
.historyList .chosen{background:#cdeee1}
.historyList .thread{flex:1;display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;text-align:left;font-size:15px}
.historyList button:not(.thread){min-width:30px;padding:5px}
.historyList button:not(.thread) svg{width:16px}
.person{border-top:1px solid #c5dfd6!important;border-radius:0;padding-top:14px!important}
.chatMain{display:flex;flex:1;min-width:0;flex-direction:column;position:relative;min-height:0}
.chatTop{padding:10px 28px;min-height:62px;gap:5px}
.chatTop strong{margin-right:auto;font-size:21px}
.chatTop button svg{width:23px;height:23px}
.stream{overflow-y:auto;scrollbar-width:thin;overscroll-behavior:contain;flex:1;min-height:0}
.column{width:min(100%,920px);margin:auto;padding:0 32px}
.welcomeFox{display:grid;justify-items:center;gap:20px;margin:clamp(20px,15vh,150px) auto 24px;text-align:center}
.resumeCard{background:#f0faf6;border:1px solid #cae9df;border-radius:18px;padding:16px;text-align:left;width:min(100%,420px);box-sizing:border-box;overflow-wrap:anywhere}
.resumeCard b,.memoryStatus{color:var(--pine)}
.resumeCard p{margin:6px 0 12px;line-height:1.55}
.resumeCard button{background:var(--pine);color:white;border-radius:12px;padding:10px 16px;min-height:44px}
.resumeCard button svg{transform:rotate(90deg)}
.resumeCard small{display:block;margin-top:10px}
.memoryStatus{font-size:12px;white-space:nowrap}
.welcomeFox strong{font-size:clamp(21px,3vw,30px);letter-spacing:.02em}
.welcomeFox .actions{justify-content:center}
.sent{margin:14px 0 26px auto;padding:10px 18px;background:#e0f6ef;max-width:82%;width:fit-content;border-radius:20px 20px 5px 20px;display:block;white-space:pre-wrap}
.exchange{font-size:17px;margin:0 auto 28px}
.responseBlock{align-items:flex-start;gap:14px}
.avatar{width:56px;height:44px;overflow:hidden;pointer-events:none;flex:none}
.avatar :deep(.buddy button),.thinking :deep(.buddy button){width:59px!important;max-width:none;padding:0}
.avatar :deep(.tail){display:none}
.bodyText{min-width:0;flex:1}
.foxName{font-size:18px}
.bodyText p,.prose :deep(p){margin:8px 0;font-size:inherit;color:inherit;line-height:1.75}
.prose :deep(ul),.prose :deep(ol){padding-left:24px}
.prose :deep(h1),.prose :deep(h2),.prose :deep(h3){font-size:1.12em;margin:12px 0}
.prose :deep(table){border-collapse:collapse;table-layout:fixed;width:100%;margin:12px 0;font-size:.95em}
.prose :deep(th),.prose :deep(td){border:1px solid var(--edge);text-align:left;padding:7px 10px}
.prose :deep(th){background:var(--mist)}
.prose :deep(pre){white-space:pre-wrap}
.prose :deep(strong),.examples :deep(strong){color:var(--pine)}
.examples{border-left:4px solid #0b956e;padding:2px 10px 2px 18px;background:linear-gradient(110deg,#ebfaf4,#f2faf7);border-radius:6px 15px 15px 6px;margin:14px 0}
.examples>div{padding:12px 0;justify-content:space-between}
.examples>div+div{border-top:1px solid #d9ece5}
.examples [lang]{font-size:1.18em;font-weight:500}
.examples :deep(mark){background:none;color:#bf5008;text-decoration:underline;text-underline-offset:3px}
.examples small{font-size:.9em}
.quiz{margin:19px 0 14px}
.quiz strong{font-size:1.06em}
.quiz strong svg{fill:#ffb634;color:#ffb634}
.quiz p{font-size:1.12em}
.options,.actions{flex-wrap:wrap}
.options button{border:1px solid #4f9a83;border-radius:13px;color:var(--ink);min-height:46px;flex:1 1 25%;white-space:pre-wrap}
.options .picked,.mini .selected{background:var(--pine);color:white;opacity:1}
.actions{margin-top:16px;gap:7px}
.actions button{border-radius:24px;font-size:14px;min-height:38px}
.actions button:not([aria-label]){background:var(--mist);padding:8px 14px}
.actions button svg{width:17px;height:17px}
.thinking{color:var(--pine);padding-bottom:14px}
.composeArea{margin:0 auto;padding-top:10px;padding-bottom:max(22px,env(safe-area-inset-bottom));position:relative}
.composer{border:1px solid #c4ded5;box-shadow:0 4px 18px #1b574317;border-radius:27px;padding:6px 9px;gap:4px}
.composer:focus-within{border-color:#40a68b}
.composer textarea{flex:1;min-width:0;resize:none;padding:8px 5px;line-height:24px;font-size:16px;border:0;outline:0;background:transparent;min-height:40px;margin:0;box-shadow:none;font-family:inherit}
.composer .send{border-radius:50%;background:var(--pine);color:white;width:42px;height:42px}
.composer .send:hover:not(:disabled){background:#00624c}
.composer .send:disabled{opacity:.83}
.toolsBox{position:absolute;bottom:100%;left:16px;right:16px;max-width:380px;background:white;box-shadow:0 6px 22px #18352f21;border:1px solid var(--edge);border-radius:16px;z-index:1;max-height:60vh;overflow:auto;padding:16px}
.toolsBox label{display:flex;align-items:center;gap:10px;margin:8px 0}
.toolsBox select{margin:0;flex:1;min-width:0;height:40px}
.toolsBox input{flex:none;width:18px;accent-color:var(--pine)}
[role=alert]{color:#a33c27;font-size:14px}
.compact .stream{max-height:53vh;flex:auto}
.compact .welcomeFox{margin:12px 0}
.compact .newBtn{display:flex}
.compact .chatTop{padding:4px 10px}
.compact .column{padding:0 12px 10px}
@media(max-width:1100px){
 .shelf{display:none}
 .showHistory .shelf{display:flex;position:absolute;inset:0 auto 0 0;z-index:4;width:min(88%,320px)}
 .showHistory .shade{display:block;position:absolute;inset:0;background:#14302a44;z-index:3;width:100%;height:100%;border-radius:0}
 .caption button{display:flex;margin-left:auto}
 .mini{display:flex;width:76px;padding:22px 10px;align-items:center}
 .mini img{margin-bottom:22px}
 .mini button{width:48px;height:48px}
 .mini button svg{width:25px;height:25px}
 .newBtn{display:flex}
 .column{padding-inline:22px}
}
@media(max-width:680px){
 .mini{display:none}
 .back,.historyBtn{display:flex}
 .newBtn span{display:none}
}
@container (max-width:650px){
 .column{padding-inline:16px}
 .chatTop{padding:5px 8px;min-height:54px;gap:0}
 .chatTop strong{font-size:19px}
 .exchange{font-size:16px;margin-bottom:12px}
 .sent{max-width:90%;margin:10px 0 20px auto;padding:10px 14px}
 .responseBlock{display:block;position:relative}
 .avatar{position:absolute;left:0;top:0;width:44px;height:34px}
 .avatar :deep(.buddy button){width:45px!important}
 .foxName{display:block;padding-left:52px;line-height:34px}
 .examples{padding:0 6px 0 12px}
 .examples>div{gap:4px;padding:9px 0}
 .examples [lang]{font-size:1.1em}
 .actions{gap:4px}
 .actions button:not([aria-label]){padding:8px 11px}
 .options{gap:7px}
 .options button{padding:8px 4px;font-size:15px}
 .composeArea{padding:8px 12px max(12px,env(safe-area-inset-bottom))}
 .composer{gap:0;padding:3px 5px}
 .composer .send{width:38px;height:38px;min-height:38px}
}
@container(max-width:350px){
 .options button{flex-basis:100%}
 .chatTop strong{font-size:16px}
 .composer button{min-width:34px}
}
</style>
