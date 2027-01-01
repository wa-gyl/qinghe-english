<script setup lang="ts">
import {useReadiness} from './readiness'
const missing=useReadiness()
import CourseSkills,{type Option} from './CourseSkills.vue'
import {ref,watch,computed} from 'vue'
import {Library,NotebookPen} from 'lucide-vue-next'
const specialties=ref<string[]>([])
const props=defineProps<{publish:boolean,options:Option[],room:string,admin:boolean,epoch:number,api:(url:string,body?:object,method?:string)=>Promise<any>}>()
type Grant={shared:boolean,student_safe:boolean,readers:string[]}
type Resource=Grant&{room:string|null,preview:number,lesson:string|null,keywords:string,id:string,title:string,mine:boolean,chunks:number,vectors:number}
type Catalog={rooms:{id:string,name:string}[],resources:Resource[],teachers:{id:string,name:string}[],lessons:{rooms:string[],id:string,book:string,unit:string,title:string}[],embedding:boolean,pgvector:boolean,rerank:boolean}
type Plan={plan:string,slides?:{title:string,text:string,script:string}[],sources:string[]}
const catalog=ref<Catalog>(),busy=ref(false),notice=ref(''),failed=ref(false)
const question=ref(''),results=ref<{source:string,text:string}[]>()
const title=ref(''),text=ref(''),lesson=ref(''),share=ref<Grant>({shared:false,student_safe:false,readers:[]})
type Extract={text:string,sections:{heading:string,text:string}[]}
const fileTitle=ref('')
const extracted=ref<Extract>(),section=ref(-1),keywords=ref(''),scope=ref('private'),preview=ref(1)
const available=computed(()=>catalog.value?.lessons.filter(l=>scope.value!=='class'||l.rooms.includes(props.room)))
function changeScope(){
 share.value={shared:scope.value==='org',student_safe:false,readers:[]}
 if(!current.value&&!available.value?.some(l=>l.id===lesson.value))lesson.value=''
}
function choose(){
 const bundle=extracted.value!
 const part=bundle.sections[section.value]
 text.value=part?.text??bundle.text
 keywords.value='';share.value.student_safe=false
 title.value=(part?.heading||fileTitle.value).slice(0,120)
}
async function recording(file:File){
 const context=new OfflineAudioContext(1,1,16000)
 const decoded=await context.decodeAudioData(await file.arrayBuffer())
 if(decoded.duration>20||decoded.duration<.2)throw Error('请选择 0.2 到 20 秒的英语短音频')
 const audio=new OfflineAudioContext(1,decoded.length,16000)
 const src=audio.createBufferSource()
 src.buffer=decoded;src.connect(audio.destination);src.start()
 const samples=(await audio.startRendering()).getChannelData(0)
 let bytes=''
 for(const v of samples){
  const n=Math.round(Math.max(-1,Math.min(v,1))*32767)
  bytes+=String.fromCharCode(n&255,(n>>8)&255)
 }
 return props.api('library/audio',{pcm:btoa(bytes)})
}
const current=ref(''),topic=ref(''),plan=ref<Plan>(),saved=ref(false)
const agent=ref(props.admin?'manage':'lesson')
const base=computed(()=>'classes/'+props.room+'/agents')
const roomQuery=props.room?'?room='+props.room:''
const review=ref<{heading:string,body:string}[]>([])
async function load(){catalog.value=await props.api('library'+roomQuery)}
async function run(fn:()=>Promise<void>,message=''){
 if(busy.value)return
 busy.value=true;notice.value='';failed.value=false
 try{await fn();notice.value=message}catch(e){notice.value=(e as Error).message;failed.value=true}
 finally{busy.value=false}
}
watch(()=>props.epoch,()=>run(load),{immediate:true})
function clear(){
 current.value='';share.value={shared:false,student_safe:false,readers:[]}
 title.value=text.value=lesson.value=keywords.value=''
 review.value=[];scope.value='private';preview.value=1;section.value=-1;extracted.value=undefined
}
function edit(r:Resource){
 if(text.value&&!confirm('放弃尚未保存的资料？'))return
 run(async()=>{
 const passages=await props.api('library/'+r.id+'/review')
 clear();review.value=passages;scope.value=r.room?'class':r.shared?'org':'private'
 lesson.value=r.lesson??'';preview.value=r.preview;keywords.value=r.keywords
 current.value=r.id;title.value=r.title
 share.value={shared:r.shared,student_safe:r.student_safe,readers:[...r.readers]}
 })
}
const originals=ref<{id:string,title:string,edition:string,filename:string}[]>([])
function listOriginals(){
 run(async()=>{
  originals.value=(await props.api('books')).filter((b:{filename?:string})=>b.filename)
  if(!originals.value.length)throw Error('请先在「我的教材」上传原件')
 })
}
function readOriginal(id:string){
 const book=originals.value.find(b=>b.id===id)
 if(!book)return
 run(async()=>{
  const response=await fetch('/api/v1/books/'+id+'/file')
  if(!response.ok)throw Error('教材原件读取失败，请刷新重试')
  await extract(new File([await response.blob()],book.filename))
 })
}
function upload(e:Event){
 const el=e.target as HTMLInputElement,file=el.files?.[0];el.value=''
 if(file)run(()=>extract(file))
}
async function extract(file:File){
 const reason=/\.(mp3|wav)$/i.test(file.name)?missing('speech'):/\.(png|jpe?g)$/i.test(file.name)?missing('parse',true):''
 if(reason)throw Error(reason)
 if(text.value&&!confirm('替换编辑区文字？'))return
 if(file.size>16*1024**2)throw Error('文件不能超过 16 MB')
 if(/\.(mp3|wav|png|jpe?g)$/i.test(file.name)&&!confirm('将发送至机构的语音或视觉服务，请确认文件已脱敏并获得授权。'))return
 const r=/\.(mp3|wav)$/i.test(file.name)?await recording(file):await props.api('library/extract?filename='+encodeURIComponent(file.name),file)
 clear();fileTitle.value=file.name;extracted.value=r;choose();await load()
}
function save(){
 run(async()=>{
  const body={...share.value,room:scope.value==='class'?props.room:null,preview:preview.value,readers:share.value.shared?[]:share.value.readers}
  if(current.value)await props.api('library/'+current.value,body,'PUT')
  else await props.api('library',{title:title.value,keywords:keywords.value,text:text.value,lesson:lesson.value||null,...body})
  const remaining=section.value>=0?extracted.value:undefined
  clear();extracted.value=remaining;if(remaining)section.value=-2;results.value=undefined;await load()
 },'资料与共享范围已保存。')
}
function remove(r:Resource){
 if(confirm('删除资料及全部检索片段？'))run(async()=>{
  await props.api('library/'+r.id,undefined,'DELETE')
  if(current.value===r.id)clear()
  results.value=undefined;await load()
 },'已删除')
}
function index(r:Resource){
 if(confirm('将把这份资料的文字发送到机构向量服务，确认已获授权且完成脱敏？'))run(async()=>{
  await props.api('library/'+r.id+'/index',{});await load()
 },'向量已更新。')
}
function generate(){
 if(!confirm('将向已配置的模型发送要求、匹配的资料片段、班级进度及匿名汇总数据。确认已获得授权？'))return
 run(async()=>{
  plan.value=await props.api(base.value,{agent:agent.value,topic:topic.value,specialties:specialties.value})
  specialties.value=[];saved.value=false
 },'仅为草稿，请核实内容和引用。')
}
const planning=ref<HTMLDetailsElement>()
function prepare(){
 if(!planning.value)return
 planning.value.open=true
 if(agent.value!=='lesson'){agent.value='lesson';plan.value=undefined;specialties.value=[]}
 planning.value.querySelector('textarea')?.focus({preventScroll:true})
 planning.value.scrollIntoView({block:'center'})
}
defineExpose({prepare})
</script>
<template>
<section class="studio" :class="{split:!admin&&room}">
 <aside v-if="busy||notice" role="status" :class="{error:failed}">{{busy?'处理中…':notice}}</aside>
 <details ref="planning" open v-if="room">
  <summary><NotebookPen/> {{admin?'班级教学分析':'AI 备课与教学分析'}}</summary>
  <fieldset :disabled="busy||(!admin&&!publish)">
   <select v-if="!admin" aria-label="任务类型" v-model="agent" @change="plan=undefined;specialties=[]"><option value="lesson">教案与 PPT</option><option value="manage">班级教学分析</option></select>
   <CourseSkills v-if="agent==='lesson'" :options="options" v-model="specialties"/>
   <textarea v-model.trim="topic" maxlength="600" rows="3" placeholder="输入教学目标，例如用一般过去时设计一节 45 分钟的课，包含小组活动"/>
   <button class="primary" @click="generate" :disabled="!topic||!!missing(agent)" :title="missing(agent)">生成草稿</button>
   <small class="aiReason" v-if="missing(agent)">{{missing(agent)}}</small>
   <article v-if="plan">
    <p>{{plan.sources.length?'检索来源 · '+plan.sources.join(' / '):'未命中资料，生成内容请对照教材核实。'}}</p>
    <div class="prose">{{plan.plan}}</div>
    <template v-if="plan.slides">
     <div v-for="(s,i) in plan.slides" :key="i" class="slide">
      <strong>第 {{i+1}} 页</strong>
      <input v-model="s.title" maxlength="45" aria-label="标题">
      <textarea rows="3" v-model="s.text" maxlength="260" aria-label="幻灯片内容"/>
      <textarea rows="3" v-model="s.script" maxlength="1800" aria-label="教师讲稿"/>
     </div>
     <button class="primary" :disabled="saved" @click="run(async()=>{await api(base+'/deck',plan!);saved=true},'已保存到课件与讲稿，请逐页审核后再发布。')">{{saved?'已存入课件与讲稿':'保存 PPT 草稿'}}</button>
    </template>
   </article>
  </fieldset>
 </details>
 <details :open="!admin">
  <summary><Library/> 教材知识库 <small>{{catalog?.resources.length||0}} 份资料</small></summary>
  <fieldset v-if="catalog" :disabled="busy">
   <p>{{catalog.embedding?(catalog.pgvector?'pgvector 混合检索':'向量与关键词检索'):'关键词检索'}}{{catalog.rerank?' + 模型重排序':''}} · 默认仅本人可见。授权后，资料片段可能随教学任务发送给已配置的模型。</p>
   <div class="line"><input v-model.trim="question" placeholder="检索词汇、语法或课文" maxlength="600">
    <button :disabled="!question" @click="run(async()=>{results=await api('library/search'+roomQuery,{original:question})})">检索</button></div>
   <p v-if="results&&!results.length">没有匹配资料</p>
   <details v-for="r in results" :key="r.source"><summary>{{r.source}}</summary><div class="prose">{{r.text}}</div></details>
   <div class="columns">
    <div>
     <h3>{{current?'调整授权 · '+title:'添加教学资料'}}</h3>
     <details v-if="current" open><summary>核对已入库的 {{review.length}} 个片段</summary>
      <div class="excerpt"><div v-for="(part,i) in review" :key="i" class="prose"><b>{{part.heading}}</b><p>{{part.body}}</p></div></div>
     </details>
     <template v-if="!current">
      <template v-if="!admin">
       <button @click="listOriginals">从我的教材导入</button>
       <select v-if="originals.length" aria-label="选择教材原件" @change="e=>{const el=e.target as HTMLSelectElement;readOriginal(el.value);el.value=''}">
        <option value="">选择已上传的原件</option>
        <option v-for="b in originals" :value="b.id" :key="b.id">{{b.title}} · {{b.edition}} · {{b.filename}}</option>
       </select>
      </template>
      <input type="file" aria-label="知识库文件" :accept="'.docx,.ppt,.pptx,.pdf,.zip,.txt,.md'+(missing('parse',true)?'':',.jpg,.jpeg,.png')+(missing('speech')?'':',.mp3,.wav')" @change="upload">
      <small>文字版 PDF、DOCX、PPT / PPTX、UTF-8 文本或 Markdown。ZIP 最多 20 份上述文档，解压后合计 16 MB。图片需视觉模型，MP3 / WAV 需语音服务，限 20 秒英文。</small>
      <small v-if="missing('parse',true)" class="aiReason">图片 · {{missing('parse',true)}}</small>
      <small v-if="missing('speech')" class="aiReason">音频 · {{missing('speech')}}</small>
      <div class="slide" v-if="extracted&&extracted.sections.length>1">
       <strong>识别到 {{extracted.sections.length}} 个段落</strong>
       <select v-model="section" @change="choose" aria-label="选择教材片段">
        <option v-if="section===-2" :value="-2">已保存，可继续选择片段</option>
        <option :value="-1">完整正文</option>
        <option v-for="(part,i) in extracted.sections" :key="i" :value="i">{{i+1}} · {{part.heading||part.text.slice(0,30)}}</option>
       </select>
       <small>切换将替换下方编辑内容。保存后可继续选择下一段。</small>
      </div>
      <input placeholder="资料标题" maxlength="120" v-model.trim="title">
      <textarea placeholder="粘贴教材正文或核对提取结果，最多 6 万字" rows="6" maxlength="60000" v-model="text"/>
      <input placeholder="知识点与难度，例如 A1、天气、一般现在时" v-model.trim="keywords" maxlength="240">
      <button :disabled="!text.trim()||!!missing('lesson')" :title="missing('lesson')" @click="run(async()=>{keywords=(await api('library/analyze',{original:text})).keywords;share.student_safe=false},'已生成知识点，请核对后保存。')">AI 提取知识点</button><small class="aiReason">{{missing('lesson')}}</small>
      <small>发送前 1.2 万字至机构备课模型</small>
      <select v-if="!admin" v-model="lesson" aria-label="关联教材课次" @change="share.student_safe=false">
       <option value="">不关联课次</option><option v-for="l in available" :key="l.id" :value="l.id">{{l.book}} · {{l.unit}} · {{l.title}}</option>
      </select>
     </template>
     <div class="slide">
      <strong>资料范围</strong>
      <select aria-label="资料范围" v-model="scope" @change="changeScope">
       <option value="private">个人资料 · 默认仅本人</option>
       <option value="org">机构公共 · 全体教师和管理员</option>
       <option value="class" v-if="!admin&&room">班级 · {{catalog.rooms.find(x=>x.id===room)?.name}}</option>
      </select>
      <details v-if="scope==='private'&&catalog.teachers.length"><summary>授权指定教师（{{share.readers.length}}）</summary>
       <label v-for="t in catalog.teachers" :key="t.id"><input type="checkbox" v-model="share.readers" :value="t.id">{{t.name}} · {{t.id.slice(0,6)}}</label>
      </details>
      <template v-if="scope==='class'">
       <small v-if="!lesson">当前仅任课教师可检索。请先关联本班教材课次，再授权学生助教。</small>
       <label v-else><input type="checkbox" v-model="share.student_safe">已核对无答案，允许本班学生助教使用</label>
       <select v-if="share.student_safe" aria-label="预习范围" v-model="preview">
        <option :value="0">仅已授课次</option>
        <option v-for="n in 5" :key="n" :value="n">已授课次 + 后续 {{n}} 个单元</option>
       </select>
      </template>
     </div>
     <button class="primary" :disabled="!current&&(!title||!text.trim())" @click="save">{{current?'更新授权':'保存资料'}}</button>
     <button v-if="current" @click="clear">取消</button>
    </div>
    <div>
     <h3>可用资料</h3>
     <p v-if="!catalog.resources.length">添加第一份资料后即可检索。</p>
     <article v-for="r in catalog.resources" :key="r.id">
      <strong>{{r.title}}</strong>
      <p>{{r.room?'本班':r.shared?'机构共享':!r.mine?'已获授权':r.readers.length?'指定教师':'个人'}} · {{r.chunks}} 个片段{{r.student_safe?' · 已授权助教':''}}</p>
      <small v-if="r.keywords">{{r.keywords}}</small>
      <template v-if="r.mine">
       <button @click="edit(r)">查看与授权</button>
       <button v-if="catalog.embedding" @click="index(r)">{{r.vectors?'重新生成向量':'生成向量'}}</button>
       <button class="error" @click="remove(r)">删除</button>
      </template>
     </article>
    </div>
   </div>
  </fieldset>
 </details>
</section>
</template>
<style scoped>
@media(min-width:1180px){
 .studio.split{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:18px;padding:0;align-items:start;background:transparent}
 .split>aside{grid-column:1/-1}
 .split>details{min-width:0;overflow-wrap:anywhere}
}

.studio{margin:14px 0;padding:4px 18px}
.excerpt{max-height:260px;overflow:auto;overflow-wrap:anywhere;background:#f0f8f6;border-radius:12px;padding:14px}
summary{cursor:pointer;color:#006953;font-weight:600;padding:14px 0}
summary svg{vertical-align:middle;margin-right:6px}
summary small{margin-left:8px;color:#577572}
fieldset{padding:0 0 15px;border:0;min-width:0;margin:0}
.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,335px),1fr));gap:22px}
.columns>div{min-width:0}
.line,label{display:flex;align-items:center;gap:8px}
label{margin:10px 0;font-size:14px}
input:not([type=checkbox]),select,textarea{font:inherit;background:white;border:1px solid #c8dcd6;border-radius:9px;padding:11px;min-width:0;width:100%;margin:6px 0}
input[type=checkbox]{width:18px;height:18px;flex:none}
button{display:inline-flex;margin:5px 6px 5px 0;flex:none}
button:not(.primary){background:#e1f6ed}
article,details+details{border-top:1px solid #e3efeb;padding-top:4px}
article{padding:12px 0}
.prose{white-space:pre-wrap;line-height:1.75}
.slide,aside{background:#f0f8f6;padding:14px;border-radius:12px;margin:12px 0}
aside{position:sticky;top:10px;z-index:2;color:#006953}
.error{color:#a82822}
</style>
