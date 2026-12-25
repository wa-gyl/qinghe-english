<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {FileText,Plus,ChevronRight} from 'lucide-vue-next'
const props=defineProps<{room:string,name:string,teacher:boolean,epoch:number,api:(path:string,body?:object,method?:string)=>Promise<any>}>()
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
const frozen=computed(()=>!!form.value.receipt||form.value.closed)
const photos=ref<{id:string,question:number}[]>([])
const photoURL=computed(()=>'classes/'+props.room+'/grading/'+id.value+'/photos')
const types={text:'文本题',choice:'单项选择',blank:'填空题',spelling:'单词拼写',translation:'翻译',essay:'英语作文',photo:'拍照题'}
function changeType(q:Q,e:Event){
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
let timer:number|undefined
let saving:Promise<void>|undefined
const time=(s:string)=>new Date(s).toLocaleString('zh-CN',{hour12:false})
function fail(e:unknown){error.value=e instanceof Error?e.message:'操作失败'}
async function list(){items.value=await props.api(base)}
watch(()=>props.epoch,()=>list().catch(fail),{immediate:true})
async function task(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value='';info.value=''
 try{await fn()}catch(e){fail(e)}finally{busy.value=false}
}
function start(){
 id.value=crypto.randomUUID();form.value=empty();preview.value=false;error.value=info.value=''
}
function open(p:Item){
 task(async()=>{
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
  Object.assign(form.value,r,{filename:file.name,title:form.value.title||file.name.split('.')[0]})
  if(!r.questions.length)form.value.questions=[blank()]
  dirty.value=true;info.value='本地提取完成。请核对题目、答案及缺失图片，未编号内容请手工补录。'
 })
}
async function ai(){
 if(!confirm('会把提取的文字（可能包含答案）发送至机构配置的模型，替换编辑区。请确认已获授权并已脱敏。'))return
 const r=await props.api(base+'/recognize',{original:form.value.original})
 form.value.questions=r.questions;dirty.value=true;info.value='模型已返回，请逐题确认。'
}
async function save(publish=false){
 const f=form.value
 if(!f.opens||!f.due)throw Error('请填写开放和截止时间')
 const v=await props.api(base+'/'+id.value,{...f,opens:new Date(f.opens).toISOString(),due:new Date(f.due).toISOString()},'PUT')
 f.revision=v.revision;dirty.value=false;info.value='草稿已保存'
 if(publish){
  const r=await props.api(base+'/'+id.value+'/publish',{revision:v.revision})
  f.published='yes';info.value='已发布给 '+r.count+' 名学生，答案保持隐藏。'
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
 const missing=form.value.questions.filter((q,i)=>q.kind==="photo"?!photos.value.some(x=>x.question===i):!answers.value[i]?.trim()).length
 if(!confirm('还有 '+missing+' 题未答。交卷后不可修改，确认提交？'))return
 await flush()
 if(dirty.value)return
 const r=await props.api(base+'/'+id.value+'/submit',{revision:form.value.revision})
 form.value.receipt=r.receipt
 const item=items.value.find(x=>x.id===id.value)
 if(item)item.submitted=new Date().toISOString()
}
function warn(e:BeforeUnloadEvent){if(dirty.value){e.preventDefault();e.returnValue=true}}
window.addEventListener('beforeunload',warn)
onBeforeUnmount(()=>{clearTimeout(timer);window.removeEventListener('beforeunload',warn)})
defineExpose({items,canLeave:()=>!dirty.value||confirm('有未保存的内容，确定离开？')})
</script>
<template>
<section class="papers">
<div class="line"><h3><FileText/> {{teacher?'作业管理':'我的作业'}}</h3>
<button v-if="id" :disabled="busy" @click="task(back)">返回列表</button>
<button v-else-if="teacher" class="green" @click="start"><Plus/>创建作业</button></div>
<template v-if="!id">
<p v-if="!items.length">本班暂无作业</p>
<button class="row" v-for="x in items" :key="x.id" :disabled="busy" @click="open(x)">
<span>{{x.title}}<small>{{x.category}} · {{time(x.due)}} 截止</small></span>
<em>{{teacher&&!x.published?'草稿':x.submitted?'已提交':Date.parse(x.due)<=Date.now()?'已截止':teacher?'已发布':'去作答'}}</em><ChevronRight/></button>
</template>
<fieldset v-else :disabled="busy">
<template v-if="teacher&&!preview">
<div @input="dirty=true" @change="dirty=true">
<div class="pair"><input placeholder="填写作业标题" v-model="form.title"><select v-model="form.category"><option v-for="v in categories">{{v}}</option></select></div>
<div class="pair"><label>开放时间<input type="datetime-local" v-model="form.opens"></label><label>截止时间<input type="datetime-local" v-model="form.due"></label></div>
<div class="editor">
<aside><h4>原卷文字</h4><input type="file" accept=".docx,.ppt,.pptx" @change="importPaper">
<p>{{form.filename||'可手动出题，或导入 DOCX、PPT、PPTX'}}</p>
<pre>{{form.original||'识别示例：\n1. How are you?\nA. Fine   B. Four\n2. Write about your day.'}}</pre>
<button :disabled="!form.original" @click="task(ai)">使用机构 AI 重新整理</button>
<p>仅提取文字，不保留版式。原件和参考答案不会发给学生。</p></aside>
<div><article v-for="(q,i) in form.questions" :key="i">
<div class="line"><b>第 {{i+1}} 题</b><button :disabled="form.questions.length===1" @click="form.questions.splice(i,1);dirty=true">移除</button></div>
<select :value="q.options.length?'choice':q.kind||'text'" @change="changeType(q,$event)"><option v-for="(v,k) in types" :value="k">{{v}}</option></select>
<p v-if="q.kind==='photo'">请在题干写明打印卷或练习册的页码和题号。</p>
<p v-if="q.kind==='blank'||q.kind==='spelling'">忽略首尾空格与大小写，多种答案用 | 隔开。</p>
<textarea placeholder="输入题目，不要包含答案" v-model="q.stem"/>
<div v-for="(_,j) in q.options" class="line">{{letters[j]}}<input v-model="q.options[j]" placeholder="选项"><button v-if="q.options.length>2" @click="q.options.splice(j,1);q.key='';dirty=true">删除</button></div>
<button v-if="q.options.length&&q.options.length<8" @click="q.options.push('');dirty=true">＋ 添加选项</button>
<div class="pair"><label>教师答案 · 可留空<input placeholder="留空转人工" v-model="q.key"></label><label>分值<input type="number" min="1" max="100" v-model.number="q.points"></label></div>
</article><button @click="form.questions.push(blank());dirty=true">＋ 添加题目</button></div>
</div></div>
<div class="line actions"><span>总分 {{total}}</span><button @click="task(()=>save())">保存草稿</button><button class="green" @click="preview=true">预览学生版</button></div>
</template>
<template v-else>
<h2>{{form.title}}</h2><p>{{form.category}} · {{total}} 分 · {{time(form.due)}} 截止</p>
<p v-if="form.receipt">已提交 · 回执 {{form.receipt}}</p><p v-else-if="form.closed">已截止，仅供查看</p>
<article v-for="(q,i) in form.questions" :key="i">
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
</article>
<div v-if="teacher&&!form.published" class="line"><button @click="preview=false">返回编辑</button><button class="green" @click="publish">确认并发布</button></div>
<div v-if="!teacher&&!frozen" class="line"><button @click="flush">保存进度</button><button class="green" @click="task(submit)">提交作业</button></div>
</template>
</fieldset>
<p role="status" v-if="busy||error||info">{{busy?'正在处理…':error||info}}</p>
</section></template>
<style scoped>
.papers{margin:18px 0;overflow-wrap:anywhere}.line,.row,h3{display:flex;align-items:center;gap:10px}.line{justify-content:space-between}.row{width:100%;border-top:1px solid #ddebe5;text-align:left;color:#123347;padding:16px 0}.row span{flex:1}small{display:block;font-size:13px;margin-top:6px}em{font-size:14px;font-style:normal;color:teal}h3{margin:0}.green{background:#00785f;color:white}fieldset{border:0;min-width:0;padding:0;margin:15px 0}
.pair,.editor{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}
aside,article{margin:16px 0;padding:18px;background:#f4f9f8;border-radius:14px;min-width:0}
aside{align-self:start;position:sticky;top:10px}pre,strong{white-space:pre-wrap;font:inherit;line-height:1.75}strong{font-weight:600}pre{max-height:410px;overflow:auto}
input:not([type=radio]),textarea,select{width:100%;min-width:0;padding:11px;border:1px solid #c5dad6;border-radius:9px;font:inherit;height:auto;margin:6px 0}
textarea{min-height:95px;resize:vertical}label{margin:8px 0}.opt{display:flex;align-items:center;gap:10px;background:white;padding:13px;border-radius:9px;font-size:16px}
.opt input{flex:none;accent-color:#00785f;width:18px;height:18px}.actions{flex-wrap:wrap}p[role=status]{background:#fff3d8;color:#764614;padding:12px;position:sticky;bottom:10px}
@media(max-width:700px){.editor,.pair{grid-template-columns:minmax(0,1fr);gap:0}aside{position:static}pre{max-height:180px}.papers{padding:14px}article{padding:12px}}
</style>
