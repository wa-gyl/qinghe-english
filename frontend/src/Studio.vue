<script setup lang="ts">
import CourseSkills,{type Option} from './CourseSkills.vue'
import {ref,watch,computed} from 'vue'
import {Library,NotebookPen} from 'lucide-vue-next'
const specialties=ref<string[]>([])
const props=defineProps<{options:Option[],room:string,admin:boolean,epoch:number,api:(url:string,body?:object,method?:string)=>Promise<any>}>()
type Grant={shared:boolean,student_safe:boolean,readers:string[]}
type Resource=Grant&{id:string,title:string,mine:boolean,chunks:number,vectors:number}
type Catalog={resources:Resource[],teachers:{id:string,name:string}[],lessons:{id:string,book:string,unit:string,title:string}[],embedding:boolean,pgvector:boolean,rerank:boolean}
type Plan={plan:string,slides?:{title:string,text:string,script:string}[],sources:string[]}
const catalog=ref<Catalog>(),busy=ref(false),notice=ref(''),failed=ref(false)
const question=ref(''),results=ref<{source:string,text:string}[]>()
const title=ref(''),text=ref(''),lesson=ref(''),share=ref<Grant>({shared:false,student_safe:false,readers:[]})
const current=ref(''),topic=ref(''),plan=ref<Plan>(),saved=ref(false)
const agent=ref(props.admin?'manage':'lesson')
const base=computed(()=>'classes/'+props.room+'/agents')
async function load(){catalog.value=await props.api('library')}
async function run(fn:()=>Promise<void>,message=''){
 if(busy.value)return
 busy.value=true;notice.value='';failed.value=false
 try{await fn();notice.value=message}catch(e){notice.value=(e as Error).message;failed.value=true}
 finally{busy.value=false}
}
watch(()=>props.epoch,()=>run(load),{immediate:true})
function clear(){
 current.value='';share.value={shared:false,student_safe:false,readers:[]}
 title.value=text.value=lesson.value=''
}
function edit(r:Resource){
 if(text.value&&!confirm('放弃尚未保存的资料？'))return
 clear();current.value=r.id;title.value=r.title
 share.value={shared:r.shared,student_safe:r.student_safe,readers:[...r.readers]}
}
function upload(e:Event){
 const el=e.target as HTMLInputElement,file=el.files?.[0];el.value=''
 if(!file||text.value&&!confirm('替换编辑区文字？'))return
 run(async()=>{
  const r=await props.api('library/extract?filename='+encodeURIComponent(file.name),file)
  text.value=r.text;title.value=file.name.slice(0,120)
 },'文字已提取，请核对后保存。')
}
function save(){
 run(async()=>{
  const body={...share.value,readers:share.value.shared?[]:share.value.readers}
  if(current.value)await props.api('library/'+current.value,body,'PUT')
  else await props.api('library',{title:title.value,text:text.value,lesson:lesson.value||null,...body})
  clear();results.value=undefined;await load()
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
 planning.value.querySelector('textarea')?.focus()
}
defineExpose({prepare})
</script>
<template>
<section class="studio" :class="{split:!admin&&room}">
 <aside v-if="busy||notice" role="status" :class="{error:failed}">{{busy?'处理中…':notice}}</aside>
 <details ref="planning" open v-if="room">
  <summary><NotebookPen/> {{admin?'班级教学分析':'AI 备课与教学分析'}}</summary>
  <fieldset :disabled="busy">
   <select v-if="!admin" aria-label="任务类型" v-model="agent" @change="plan=undefined;specialties=[]"><option value="lesson">教案与 PPT</option><option value="manage">班级教学分析</option></select>
   <CourseSkills v-if="agent==='lesson'" :options="options" v-model="specialties"/>
   <textarea v-model.trim="topic" maxlength="600" rows="3" placeholder="输入教学目标，例如用一般过去时设计一节 45 分钟的课，包含小组活动"/>
   <button class="primary" @click="generate" :disabled="!topic">生成草稿</button>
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
    <button :disabled="!question" @click="run(async()=>{results=await api('library/search',{original:question})})">检索</button></div>
   <p v-if="results&&!results.length">没有匹配资料</p>
   <details v-for="r in results" :key="r.source"><summary>{{r.source}}</summary><div class="prose">{{r.text}}</div></details>
   <div class="columns">
    <div>
     <h3>{{current?'调整授权 · '+title:'添加教学资料'}}</h3>
     <template v-if="!current">
      <input type="file" aria-label="知识库文件" accept=".docx,.ppt,.pptx,.pdf,.zip" @change="upload">
      <small>ZIP 按文件名合并 DOCX、PPT、PPTX 和文字版 PDF，忽略其他格式。最多 20 份文档，压缩包及解压后的文档均不超过 16 MB。核对后保存为一份资料。</small>
      <input placeholder="资料标题" maxlength="120" v-model.trim="title">
      <textarea placeholder="粘贴教材正文或核对提取结果，最多 6 万字" rows="6" maxlength="60000" v-model="text"/>
      <select v-if="!admin" v-model="lesson" aria-label="关联教材课次" @change="share.student_safe=false">
       <option value="">不关联课次</option><option v-for="l in catalog.lessons" :key="l.id" :value="l.id">{{l.book}} · {{l.unit}} · {{l.title}}</option>
      </select>
     </template>
     <label><input type="checkbox" v-model="share.shared">分享给本机构全体教师和管理员</label>
     <details v-if="!share.shared&&catalog.teachers.length"><summary>授权指定教师（{{share.readers.length}}）</summary>
      <label v-for="t in catalog.teachers" :key="t.id"><input type="checkbox" v-model="share.readers" :value="t.id">{{t.name}} · {{t.id.slice(0,6)}}</label>
     </details>
     <label v-if="!admin&&(lesson||current)"><input type="checkbox" v-model="share.student_safe">已核对无答案，允许助教在本课已授班级使用</label>
     <button class="primary" :disabled="!current&&(!title||!text.trim())" @click="save">{{current?'更新授权':'保存资料'}}</button>
     <button v-if="current" @click="clear">取消</button>
    </div>
    <div>
     <h3>可用资料</h3>
     <p v-if="!catalog.resources.length">添加第一份资料后即可检索。</p>
     <article v-for="r in catalog.resources" :key="r.id">
      <strong>{{r.title}}</strong>
      <p>{{r.shared?'机构共享':!r.mine?'已获授权':r.readers.length?'指定教师':'个人'}} · {{r.chunks}} 个片段{{r.student_safe?' · 已授权助教':''}}</p>
      <template v-if="r.mine">
       <button @click="edit(r)">调整授权</button>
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
