<script setup lang="ts">
import {useReadiness} from './readiness'
const missing=useReadiness()
defineEmits<{ai:[mode:'generate'|'import']}>()
import CoachPanel from './CoachPanel.vue'
import FoxBuddy from './FoxBuddy.vue'
import CourseSkills,{type Option} from './CourseSkills.vue'
import {h,nextTick,computed,ref,watch,onBeforeUnmount} from 'vue'
import {FileText,Plus,ChevronRight} from 'lucide-vue-next'
const specialties=ref<string[]>([])
const props=defineProps<{options:Option[],room:string,name:string,teacher:boolean,epoch:number,api:(path:string,body?:object,method?:string)=>Promise<any>}>()
const base='classes/'+props.room+'/papers'
const categories=['课堂测试','课后作业','预习作业','单元测试','期中测试','期末测试']
type Q={kind?:string,stem:string,options:string[],key:string,points:number}
type Item={id:string,title:string,category:string,due:string,opens:string,published:string,submitted:string}
const blank=():Q=>({stem:'',options:[],key:'',points:5})
function local(d:Date){
 return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)
}
const empty=()=>({title:'',category:categories[1],original:'',filename:'',revision:0,questions:[blank()],
 opens:local(new Date()),due:local(new Date(Date.now()+86400000)),published:'',closed:false,receipt:''})
const form=ref(empty()),items=ref<Item[]>([]),id=ref(''),preview=ref(false),busy=ref(false)
const answers=ref<Record<number,string>>({}),info=ref(''),error=ref(''),dirty=ref(false)
const filter=ref('全部'),clock=ref(Date.now())
const ticker=window.setInterval(()=>clock.value=Date.now(),30000)
onBeforeUnmount(()=>clearInterval(ticker))
const filters=props.teacher?['全部','草稿','已发布','已截止']:['全部','待完成','已提交','已截止']
function state(x:Item){
 if(props.teacher&&!x.published)return '草稿'
 if(x.submitted)return '已提交'
 if(Date.parse(x.due)<=clock.value)return '已截止'
 return props.teacher?'已发布':'待完成'
}
const visible=computed(()=>items.value.filter(x=>filter.value==='全部'||state(x)===filter.value))
const frozen=computed(()=>!!form.value.receipt||form.value.closed)
const photos=ref<{id:string,question:number}[]>([])
const photoURL=computed(()=>'classes/'+props.room+'/grading/'+id.value+'/photos')
const types={text:'文本题',choice:'单项选择',blank:'填空题',spelling:'单词拼写',translation:'翻译',essay:'英语作文',photo:'拍照题'}
function changeType(q:Q,e:Event){
 server.value={}
 q.kind=(e.target as HTMLSelectElement).value
 q.options=q.kind==='choice'?['','']:[]
 q.key=''
}
function upload(e:Event,index:number){
 const input=e.target as HTMLInputElement
 const files=Array.from(input.files??[])
 input.value=''
 task(async()=>{
  for(const file of files)photos.value.push(await props.api(photoURL.value+'/'+index,file,'POST'))
  info.value='照片已保存'
 })
}
function removePhoto(key:string){
 task(async()=>{
  await props.api(photoURL.value+'/'+key,undefined,'DELETE')
  photos.value=photos.value.filter(x=>x.id!==key)
 })
}
const total=computed(()=>form.value.questions.reduce((s,x)=>s+Number(x.points),0))
const letters='ABCDEFGH'
const editor=ref<HTMLElement>()
const checked=ref(false),cutoff=ref(0),server=ref<Record<string,string>>({})
const issues=computed(()=>{
 const fields:Record<string,string>={...server.value}
 if(!checked.value)return fields
 const f=form.value
 if(!f.title.trim())fields.title='请填写作业标题'
 else if(f.title.length>100)fields.title='作业标题最多 100 字'
 if(!categories.includes(f.category))fields.category='请选择作业分类'
 const opens=Date.parse(f.opens),due=Date.parse(f.due)
 if(!Number.isFinite(opens))fields.opens='请填写开放时间'
 if(!Number.isFinite(due))fields.due='请填写截止时间'
 else if(due<=opens)fields.due='截止时间必须晚于开放时间'
 else if(cutoff.value&&due<=cutoff.value)fields.due='截止时间已过，请选择以后的时间'
 if(!f.questions.length||f.questions.length>150)fields.questions='请保留 1 至 150 道题'
 f.questions.forEach((q,i)=>{
  const path='questions.'+i+'.'
  if(!q.stem.trim())fields[path+'stem']='请填写第 '+(i+1)+' 题的题干'
  else if(q.stem.length>6000)fields[path+'stem']='题干最多 6000 字'
  if(!Number.isInteger(q.points)||q.points<1||q.points>100)fields[path+'points']='请输入 1 至 100 的整数'
  if(q.key.length>3000)fields[path+'key']='教师答案最多 3000 字'
  if(q.options.length||q.kind==='choice'){
   if(q.options.length<2||q.options.length>8)fields[path+'kind']='选择题需要 2 至 8 个选项'
   q.options.forEach((v,j)=>{if(!v.trim())fields[path+'options.'+j]='请填写选项 '+letters[j]})
   const key=q.key.trim()
   if(key&&(key.length!==1||!letters.slice(0,q.options.length).includes(key)))
    fields[path+'key']='请填写一个选项字母 A 至 '+letters[q.options.length-1]+'，或留空'
  }
 })
 return fields
})
const issueCount=computed(()=>Object.keys(issues.value).length)
function field(name:string){
 return {name,'aria-invalid':!!issues.value[name],'aria-describedby':issues.value[name]?'err-'+name:undefined}
}
function Hint({name}:{name:string}){
 return issues.value[name]?h('span',{class:'hint',id:'err-'+name},issues.value[name]):null
}
function resetChecks(){
 checked.value=false;server.value={}
}
function edit(e:Event){
 dirty.value=true
 delete server.value[(e.target as HTMLInputElement).name]
}
async function locate(){
 preview.value=false
 await nextTick()
 const input=editor.value?.querySelector<HTMLElement>('[aria-invalid=true]')
 input?.focus({preventScroll:true})
 const target=input??editor.value
 target?.scrollIntoView({block:'center'})
}
function validate(publish:boolean){
 const f=form.value
 for(const q of f.questions)if(q.options.length)q.key=q.key.trim().toUpperCase()
 cutoff.value=publish?Date.now():0
 checked.value=true
 if(issueCount.value){
  locate()
  return false
 }
 return true
}
function showPreview(){
 error.value=info.value=''
 if(validate(true))preview.value=true
}
let timer:number|undefined
let saving:Promise<void>|undefined
const time=(s:string)=>new Date(s).toLocaleString('zh-CN',{hour12:false})
function fail(e:unknown){error.value=e instanceof Error?e.message:'操作失败'}
async function list(){items.value=await props.api(base)}
watch(()=>props.epoch,()=>list().catch(fail),{immediate:true})
async function task(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value='';info.value=''
 try{await fn()}catch(e){
  const fields=(e as {fields?:Record<string,string>}).fields
  if(props.teacher&&fields&&Object.keys(fields).length){server.value=fields;locate()}
  else fail(e)
 }finally{busy.value=false}
}
function start(){
 identify.value=false
 specialties.value=[];topic.value=''
 resetChecks()
 id.value=crypto.randomUUID();form.value=empty();preview.value=false;error.value=info.value=''
}
const position=ref(0),whole=ref(true),sheet=ref(false)
const phone=window.matchMedia('(max-width: 699px)')
const narrow=ref(phone.matches)
function resize(){narrow.value=phone.matches}
phone.addEventListener('change',resize)
onBeforeUnmount(()=>phone.removeEventListener('change',resize))
const single=computed(()=>!props.teacher&&(narrow.value||!whole.value))
function answered(i:number){
 return form.value.questions[i].kind==='photo'?photos.value.some(x=>x.question===i):!!answers.value[i]?.trim()
}
const completed=computed(()=>form.value.questions.filter((_,i)=>answered(i)).length)
function jump(i:number){
 position.value=i
 sheet.value=false
 nextTick(()=>document.getElementById('question-'+i)?.scrollIntoView({block:'start'}))
}
function open(p:Item){
 identify.value=false
 position.value=0;sheet.value=false
 specialties.value=[];topic.value=''
 resetChecks()
 task(async()=>{
  if(!props.teacher&&dirty.value){
   await flush()
   if(dirty.value)return
  }
  const v=await props.api(base+'/'+p.id)
  if(props.teacher){
   v.questions.forEach((q:Q,i:number)=>q.key=v.keys[i])
   v.opens=local(new Date(v.opens));v.due=local(new Date(v.due))
   }else {
   answers.value=v.answers
   photos.value=v.questions.some((q:Q)=>q.kind==='photo')?await props.api('classes/'+props.room+'/grading/'+p.id+'/photos'):[]
  }
  form.value=v;id.value=p.id;dirty.value=false;preview.value=!!v.published
 })
}
async function back(){
 if(!props.teacher&&dirty.value)await flush()
 if(dirty.value&&!confirm('尚未保存，确定放弃当前修改？'))return
 dirty.value=false;id.value='';preview.value=false;await list()
}
function importPaper(e:Event){
 const input=e.target as HTMLInputElement,file=input.files?.[0]
 input.value=''
 if(!file || (form.value.questions.some(q=>q.stem)&&!confirm('重新导入将替换当前题目，继续？')))return
 task(async()=>{
  const r=await props.api(base+'/extract?filename='+encodeURIComponent(file.name),file,'POST')
  resetChecks()
  Object.assign(form.value,r,{filename:file.name,title:form.value.title||file.name.split('.')[0]})
  if(!r.questions.length)form.value.questions=[blank()]
  dirty.value=true;info.value='本地提取完成。请核对题目、答案及缺失图片，未编号内容请手工补录。'
 })
}
const topic=ref(''),count=ref(5)
async function generate(){
 if(!confirm('将发送主题、匹配的资料、教学进度与匿名统计。请确认已获授权。生成结果会替换当前题目，是否继续？'))return
 const r=await props.api('classes/'+props.room+'/agents',{agent:'generate',topic:topic.value,count:count.value,specialties:specialties.value})
 resetChecks()
 form.value.questions=r.questions;dirty.value=true
 specialties.value=[]
 info.value='已生成待审核题目。'+(r.sources.length?'检索来源 · '+r.sources.join(' / '):'未匹配教材，请核实范围。')
}
async function ai(){
 if(!confirm('会把提取的文字（可能包含答案）发送至机构配置的模型，替换编辑区。请确认已获授权并已脱敏。'))return
 const r=await props.api(base+'/recognize',{original:form.value.original})
 resetChecks()
 form.value.questions=r.questions;dirty.value=true;info.value='模型已返回，请逐题确认。'
}
const identify=ref(false)
async function save(publish=false){
 const f=form.value
 if(!validate(publish))return
 const v=await props.api(base+'/'+id.value,{...f,opens:new Date(f.opens).toISOString(),due:new Date(f.due).toISOString()},'PUT')
 f.revision=v.revision;dirty.value=false;info.value='草稿已保存'
 if(publish){
  const r=await props.api(base+'/'+id.value+'/publish',{revision:v.revision})
  f.published='yes';info.value='已发布给 '+r.count+' 名学生，答案保持隐藏。'
  if(identify.value&&!missing('parse')){
   identify.value=false
   try{
    const tags=await props.api('classes/'+props.room+'/insights/recognize/'+id.value,{})
    info.value+='小禾已标注 '+tags.count+' 题，剩余 '+tags.remaining+' 题。'
   }catch(e){info.value+='知识点识别未完成，可在学情报告重试。'+(e as Error).message}
  }
 }
 await list()
}
function publish(){
 if(confirm('已检查题面无答案，确认向「'+props.name+'」发布？发布后题目锁定。'))task(()=>save(true))
}
function queue(){
 dirty.value=true;info.value='等待同步';clearTimeout(timer)
 timer=window.setTimeout(flush,550)
}
async function flush(){
 clearTimeout(timer)
 if(saving)await saving
 if(!dirty.value||saving)return
 const sent=JSON.stringify(answers.value)
 saving=(async()=>{
  try{
   const r=await props.api(base+'/'+id.value+'/draft',{revision:form.value.revision,answers:JSON.parse(sent)},'PUT')
   form.value.revision=r.revision;dirty.value=sent!==JSON.stringify(answers.value)
   error.value='';info.value=dirty.value?'等待同步':'已保存 · '+time(r.saved)
  }catch(e){info.value='未同步';fail(e)}
 })()
 await saving;saving=undefined
}
async function submit(){
 const missing=form.value.questions.length-completed.value
 if(!confirm('还有 '+missing+' 题未答。交卷后不可修改，确认提交？'))return
 await flush()
 if(dirty.value)return
 const r=await props.api(base+'/'+id.value+'/submit',{revision:form.value.revision})
 form.value.receipt=r.receipt
 await nextTick()
 document.querySelector('.papers .receipt')?.scrollIntoView({block:'center'})
 const item=items.value.find(x=>x.id===id.value)
 if(item)item.submitted=new Date().toISOString()
}
function warn(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=true}}
window.addEventListener('beforeunload',warn)
onBeforeUnmount(()=>{clearTimeout(timer);window.removeEventListener('beforeunload',warn)})
async function author(mode:'generate'|'import'){
 if(busy.value)return false
 if(!id.value||form.value.published)start()
 preview.value=false
 await nextTick()
 const field=editor.value?.querySelector<HTMLElement>(mode==='generate'?'aside textarea':'aside input[type=file]')
 field?.focus({preventScroll:true})
 field?.scrollIntoView({block:'center'})
 return !!field
}
function fromHome(key:string){
 if(busy.value||id.value===key)return
 if(props.teacher&&dirty.value&&!confirm('放弃尚未保存的作业修改？'))return false
 if(key==='new'){start();dirty.value=false;return}
 const item=items.value.find(x=>x.id===key)
 if(item)open(item)
}
defineExpose({items,author,fromHome,canLeave:()=>!dirty.value||confirm('有未保存的内容，确定离开？')})
</script>
<template>
<section class="papers">
<div class="line"><h3><FileText/> {{teacher?'作业管理':'我的作业'}}</h3>
<button v-if="id" :disabled="busy" @click="task(back)">返回列表</button>
<button v-else-if="teacher" class="green" @click="start"><Plus/>创建作业</button></div>
<template v-if="!id">
<div v-if="teacher" class="line">
 <button :disabled="busy||!!missing('generate')" :title="missing('generate')" @click="$emit('ai','generate')">AI 出题</button>
 <button :disabled="busy||!!missing('parse')" :title="missing('parse')" @click="$emit('ai','import')">AI 试卷解析</button>
</div>
<small class="aiReason" v-if="teacher&&missing('generate')">出题 · {{missing('generate')}}</small>
<small class="aiReason" v-if="teacher&&missing('parse')">解析 · {{missing('parse')}}</small>
<div class="segments" aria-label="作业状态"><button v-for="f in filters" :key="f" :aria-pressed="filter===f" @click="filter=f">{{f}}</button></div>
<p v-if="!visible.length" class="empty">{{items.length?'没有符合条件的作业':'本班暂无作业'}}</p>
<button class="row" v-for="x in visible" :key="x.id" :disabled="busy" @click="open(x)">
<FileText/><span>{{x.title}}<small>{{x.category}} · {{time(x.due)}} 截止</small></span>
<em :class="{muted:state(x)==='已截止'}">{{state(x)==='待完成'?'去作答':state(x)}}</em><ChevronRight/></button>
</template>
<fieldset v-else :disabled="busy">
<template v-if="teacher&&!preview">
<div ref="editor" @input="edit" @change="edit">
<p v-if="issueCount" class="problem" role="alert">有 {{issueCount}} 处需要修改，请检查标红的字段。</p>
<Hint name="questions"/><Hint name="original"/><Hint name="filename"/>
<div class="pair">
<label>作业标题 *<input v-bind="field('title')" placeholder="填写作业标题" v-model="form.title"><Hint name="title"/></label>
<label>作业分类 *<select v-bind="field('category')" v-model="form.category"><option v-for="v in categories">{{v}}</option></select><Hint name="category"/></label>
</div>
<div class="pair">
<label>开放时间 *<input v-bind="field('opens')" type="datetime-local" v-model="form.opens"><Hint name="opens"/></label>
<label>截止时间 *<input v-bind="field('due')" type="datetime-local" v-model="form.due"><Hint name="due"/></label>
</div>
<div class="editor">
<aside><h4>AI 出题</h4>
<CourseSkills :options="options" v-model="specialties"/>
<textarea v-model.trim="topic" maxlength="600" placeholder="出题范围、题型和难度，例如一般过去时单选题"/>
<label>题数（1～15）<input v-model.number="count" type="number" min="1" max="15"></label>
<button :title="missing('generate')" :disabled="!!missing('generate')||!topic||!Number.isInteger(count)||count<1||count>15" @click="task(generate)">生成题目草稿</button><small class="aiReason">{{missing('generate')}}</small>
<h4>原卷文字</h4><input type="file" accept=".docx,.ppt,.pptx" @change="importPaper">
<p>{{form.filename||'可手动出题，或导入 DOCX、PPT、PPTX'}}</p>
<pre>{{form.original||'识别示例：\n1. How are you?\nA. Fine   B. Four\n2. Write about your day.'}}</pre>
<button :title="missing('parse')" :disabled="!!missing('parse')||!form.original" @click="task(ai)">使用机构 AI 重新整理</button><small class="aiReason">{{missing('parse')}}</small>
<p>仅提取文字，不保留版式。原件和参考答案不会发给学生。</p></aside>
<div><article v-for="(q,i) in form.questions" :key="i">
<div class="line"><b>第 {{i+1}} 题</b><button :disabled="form.questions.length===1" @click="form.questions.splice(i,1);dirty=true;server={}">移除</button></div>
<select v-bind="field('questions.'+i+'.kind')" :value="q.options.length?'choice':q.kind||'text'" @change="changeType(q,$event)"><option v-for="(v,k) in types" :value="k">{{v}}</option></select><Hint :name="'questions.'+i+'.kind'"/>
<p v-if="q.kind==='photo'">请在题干写明打印卷或练习册的页码和题号。</p>
<p v-if="q.kind==='blank'||q.kind==='spelling'">忽略首尾空格与大小写，多种答案用 | 隔开。</p>
<textarea v-bind="field('questions.'+i+'.stem')" placeholder="输入题目，不要包含答案" v-model="q.stem"/>
<Hint :name="'questions.'+i+'.stem'"/>
<div v-for="(_,j) in q.options">
<div class="line">{{letters[j]}}<input v-bind="field('questions.'+i+'.options.'+j)" v-model="q.options[j]" placeholder="选项"><button v-if="q.options.length>2" @click="q.options.splice(j,1);q.key='';dirty=true;server={}">删除</button></div>
<Hint :name="'questions.'+i+'.options.'+j"/>
</div>
<button v-if="q.options.length&&q.options.length<8" @click="q.options.push('');dirty=true">＋ 添加选项</button>
<div class="pair">
<label>教师答案 · 可留空<input v-bind="field('questions.'+i+'.key')" :placeholder="q.options.length?'填写选项字母或留空':'留空转人工'" v-model="q.key"><Hint :name="'questions.'+i+'.key'"/></label>
<label>分值 *<input v-bind="field('questions.'+i+'.points')" type="number" min="1" max="100" v-model.number="q.points"><Hint :name="'questions.'+i+'.points'"/></label>
</div>
</article><button @click="form.questions.push(blank());dirty=true">＋ 添加题目</button></div>
</div></div>
<div class="line actions"><span>总分 {{total}}</span><button @click="task(()=>save())">保存草稿</button><button class="green" @click="showPreview">预览学生版</button></div>
</template>
<template v-else>
<h2>{{form.title}}</h2><p v-if="teacher">发布班级 · {{name}}</p><p>{{form.category}} · {{total}} 分 · {{time(form.due)}} 截止</p>
<div v-if="form.receipt" class="receipt"><FoxBuddy v-if="!teacher" mode="success"/><small>已提交 · 回执 {{form.receipt}}</small></div><p v-else-if="form.closed">已截止，仅供查看</p>
<div v-if="!teacher" class="line controls">
<b>{{single?'第 '+(position+1)+' / '+form.questions.length+' 题':'已答 '+completed+' / '+form.questions.length}}</b>
<button v-if="!narrow" :class="{green:single}" @click="whole=false">单题</button>
<button v-if="!narrow" :class="{green:!single}" @click="whole=true">整卷</button>
<button v-if="single" @click="sheet=!sheet" :aria-expanded="sheet">答题卡</button>
</div>
<progress v-if="!teacher" :value="completed" :max="form.questions.length" aria-label="答题进度"/>
<div :class="{exam:!teacher&&!single}">
<div v-if="!teacher&&(!single||sheet)" class="sheet">
<button v-for="(_,i) in form.questions" :key="i" :class="{done:answered(i),current:i===position}" :aria-label="'第'+(i+1)+'题'+(answered(i)?'已答':'未答')" @click="jump(i)">{{i+1}}</button>
</div>
<div>
<article v-for="(q,i) in form.questions" :key="i" v-show="!single||position===i" :id="'question-'+i">
<strong>{{i+1}}. {{q.stem}}</strong>　<small>{{q.points}} 分</small>
<label class="opt" v-for="(opt,j) in q.options"><input type="radio" :name="'q'+i" :disabled="teacher||frozen" :value="letters[j]" v-model="answers[i]" @change="queue">{{letters[j]}}. {{opt}}</label>
<div v-if="q.kind==='photo'">
<p>每题最多 5 张，单张 8 MB，支持 JPEG 和 PNG。请裁去姓名及人脸。</p>
<template v-if="!teacher&&!frozen">
<label>拍照<input type="file" accept="image/jpeg,image/png" capture="environment" @change="upload($event,i)"></label>
<label>从相册选择<input type="file" accept="image/jpeg,image/png" multiple @change="upload($event,i)"></label>
</template>
<div v-for="photo in photos.filter(x=>x.question===i)" :key="photo.id">
<img :src="'/api/v1/'+photoURL+'/'+photo.id" style="max-width:100%;max-height:260px" alt="已保存的作业照片">
<button v-if="!frozen" @click="removePhoto(photo.id)">移除照片</button></div>
</div>
<textarea v-else-if="!q.options.length" placeholder="在这里输入回答" maxlength="6000" :disabled="teacher||frozen" v-model="answers[i]" @input="queue"/>
<details class="help" v-if="!teacher&&!frozen&&['课后作业','预习作业'].includes(form.category)" :key="id+'-'+i">
<summary>求助小禾 · 第 {{i+1}} 题</summary>
<CoachPanel homework :skills="[]" :send="(text,_,conversation)=>api('classes/'+room+'/decks/homework/'+id+'/'+i+'/ask',{text,conversation})"/>
</details>
</article>
</div></div>
<div v-if="single" class="line">
<button :disabled="!position" @click="jump(position-1)">上一题</button>
<span>已答 {{completed}} / {{form.questions.length}}</span>
<button v-if="position+1<form.questions.length" class="green" @click="jump(position+1)">下一题</button>
</div>
<label v-if="teacher&&!form.published" class="line"><input style="width:auto" type="checkbox" :disabled="!!missing('parse')" v-model="identify" :title="missing('parse')" >发布后自动识别知识点 · 同意发送脱敏题干和选项至机构模型 <small class="aiReason">{{missing('parse')}}</small></label>
<div v-if="teacher&&!form.published"  class="line"><button @click="preview=false">返回编辑</button><button class="green" @click="publish">确认并发布</button></div>
<div v-if="!teacher&&!frozen" class="line"><button @click="flush">保存进度</button><button v-if="!single||position+1===form.questions.length" class="green" @click="task(submit)">提交作业</button></div>
</template>
</fieldset>
<p role="status" :class="{problem:error}" v-if="busy||error||info">{{busy?'正在处理…':error||info}}</p>
</section></template>
<style scoped>
.help{margin-top:14px;background:white;border:1px solid var(--edge);border-radius:14px;padding:0 12px}
.help summary{cursor:pointer;color:var(--brand);font-weight:650;padding:13px 0}
.help[open]{padding-bottom:14px}

progress{width:100%;height:8px;accent-color:#007e65}
.exam{display:grid;grid-template-columns:106px minmax(0,1fr);gap:14px;align-items:start}
.sheet{display:flex;gap:6px;flex-wrap:wrap;position:sticky;top:90px;max-height:60vh;overflow:auto;padding:3px;background:white}
.sheet button{width:44px;height:44px;background:#f2f7f6}
.sheet .done{background:#c9f7e6}
.sheet .current{outline:2px solid #007e65}
.papers article{scroll-margin-top:145px}
.exam .opt{display:inline-flex;min-width:46%;margin-right:2%}
.papers .opt:has(:checked){background:#dcf8ee;outline:1px solid #007e65}
@media(max-width:699px){.papers .opt{min-height:52px}.sheet{position:static}.papers article{scroll-margin-top:105px}}

.papers{margin:18px 0;overflow-wrap:anywhere}.line,.row,h3{display:flex;align-items:center;gap:10px}.line{justify-content:space-between}.row{width:100%;border-top:1px solid #ddebe5;text-align:left;color:#123347;padding:16px 0}.row span{flex:1}small{display:block;font-size:13px;margin-top:6px}em{font-size:14px;font-style:normal;color:teal}h3{margin:0}.green{background:#00785f;color:white}fieldset{border:0;min-width:0;padding:0;margin:15px 0}
.pair,.editor{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
aside,article{margin:16px 0;padding:18px;background:#f4f9f8;border-radius:14px;min-width:0}
aside{align-self:start;position:sticky;top:10px}pre,strong{white-space:pre-wrap;font:inherit;line-height:1.75}strong{font-weight:600}pre{max-height:410px;overflow:auto}
input:not([type=radio]),textarea,select{width:100%;min-width:0;padding:11px;border:1px solid #c5dad6;border-radius:9px;font:inherit;height:auto;margin:6px 0}
textarea{min-height:95px;resize:vertical}label{margin:8px 0}.opt{display:flex;align-items:center;gap:10px;background:white;padding:13px;border-radius:9px;font-size:16px}
.opt input{flex:none;accent-color:#00785f;width:18px;height:18px}.actions{flex-wrap:wrap}p[role=status]{background:#fff3d8;color:#764614;padding:12px;position:sticky;bottom:10px}
@media(max-width:700px){.editor,.pair{grid-template-columns:minmax(0,1fr);gap:0}aside{position:static}pre{max-height:180px}.papers{padding:14px}article{padding:12px}}
[aria-invalid=true]{border-color:#c32231!important;background:#fff3f3;box-shadow:0 0 0 1px #c32231}
.papers :deep(.hint){display:block;color:#b2182b;font-size:14px;margin:2px 0 8px}
.papers p.problem{background:#fff0f0;color:#a61325;border-left:4px solid #c32231;padding:12px}
</style>
