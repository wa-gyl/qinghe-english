<script setup lang="ts">
import PracticeSet from './PracticeSet.vue'
import {ref,watch,computed} from 'vue'
import {ClipboardCheck} from 'lucide-vue-next'
type Row={id:string,title:string,student:string,name:string,submitted:string,show_keys:boolean,version:number,total:number,maximum:number,released:string}
type Q={stem:string,options:string[],points:number,kind:string}
type Paper={tags:{position:number,id:string,name:string,skill:string}[],id:string,title:string,questions:Q[],answers:Record<number,string>,keys:string[],scores:number[]|null}
type Review=Paper & {automatic:(number|null)[],history:{scores:number[],version:number,total:number,note:string,created:string}[],photos:{id:string,question:number}[]}
const emit=defineEmits<{practiced:[]}>()
const props=defineProps<{room:string,roomName:string,role:string,rights:string[],api:(path:string,body?:object,method?:string)=>Promise<any>,epoch:number}>()
const base='classes/'+props.room+'/grading'
const rows=ref<Row[]>([]),papers=ref<Paper[]>([]),selected=ref<Row>(),detail=ref<Review>()
const scores=ref<(number|string|null)[]>([]),note=ref(''),busy=ref(false),msg=ref(''),wrong=ref(true)
const hints=ref<Record<number,{transcription:string,comment:string,score:number|null}>>({})
const stage=ref('全部')
function state(r:Row){
 return !r.submitted?'未交':!r.version?'待复核':r.released?'已公布':'待公布'
}
const filteredRows=computed(()=>rows.value.filter(r=>stage.value==='全部'||state(r)===stage.value))
const incomplete=computed(()=>scores.value.some(x=>x===null||x===''))
const total=computed(()=>scores.value.reduce<number>((v,x)=>v+Number(x),0))
const path=(r:Row)=>base+'/'+r.id+'/reviews/'+r.student
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{await fn()}catch(e){msg.value=(e as Error).message}finally{busy.value=false}
}
const topic=ref(''),pendingOnly=ref(false)
const corrections=ref<{paper:string,position:number,content:string,created:string}[]>([])
const notes=ref<Record<string,string>>({})
const correctionURL='classes/'+props.room+'/insights/corrections'
async function correct(id:string,i:number){
 const key=id+':'+i
 const record=await props.api(correctionURL+'/'+id+'/'+i,{content:notes.value[key]})
 corrections.value.unshift(record);notes.value[key]='';msg.value='复习记录已保存，原成绩不变'
}
async function load(){
 topic.value='';rows.value=[];papers.value=[]
 rows.value=await props.api(base)
 if(props.role==='student'){
  papers.value=await props.api(base+'/answers')
  corrections.value=await props.api(correctionURL)
 }
}
watch(()=>props.epoch,()=>{papers.value=[];rows.value=[];detail.value=undefined;run(load)},{immediate:true})
async function review(r:Row){
 const data:Review=await props.api(path(r))
 selected.value=r;detail.value=data;note.value='';hints.value={}
 scores.value=[...(data.history[0]?.scores??data.automatic)]
}
async function save(){
 if(!detail.value||!selected.value)return
 if(scores.value.some(v=>v===null||v===''))throw Error('请逐题核对并填完分数')
 const r=await props.api(path(selected.value),{version:detail.value.history[0]?.version??0,scores:scores.value,note:note.value},'PUT')
 detail.value=undefined;msg.value='成绩已登记，共 '+r.total+' 分，尚未公布。'
 await load()
}
async function visibility(r:Row){
 if(!confirm((r.show_keys?'撤回':'公布')+'全班《'+r.title+'》的教师答案？仅交卷学生可查，已查看内容无法收回。'))return
 await props.api(base+'/'+r.id+'/visibility?visible='+!r.show_keys,{},'PUT')
 await load()
}
async function release(r:Row){
 if(!confirm('向'+r.name+'及绑定家长公布 '+r.total+' 分？答案状态不变。'))return
 await props.api(path(r)+'/release?version='+r.version,{})
 await load()
}
async function ai(i:number){
 if(!selected.value||!confirm('确认已取得授权并完成脱敏？本题及学生作答（含照片）将发送给机构配置的模型。'))return
 hints.value[i]=await props.api(path(selected.value)+'/ai/'+i,{})
}
const mistakes=computed(()=>papers.value.flatMap(p=>p.questions.flatMap((q,i)=>
 p.scores&&p.scores[i]<q.points?[{p,i,tags:p.tags.filter(t=>t.position===i)}]:[])))
const tags=computed(()=>new Map(mistakes.value.flatMap(x=>x.tags.map(t=>[t.id,t.name] as const))))
function revised(p:Paper,i:number){return corrections.value.some(c=>c.paper===p.id&&c.position===i)}
function visible(p:Paper,i:number){
 return !wrong.value||!!(p.scores&&p.scores[i]<p.questions[i].points&&(!pendingOnly.value||!revised(p,i))
   &&(!topic.value||p.tags.some(t=>t.position===i&&t.id===topic.value)))
}
defineExpose({rows})
</script>
<template>
<section class="grading">
<div class="bar"><h3><ClipboardCheck/> {{role==='teacher'?'批改与成绩':'已公布成绩'}}</h3>
<button v-if="detail" :disabled="busy" @click="detail=undefined;msg=''">返回名单</button>
<button v-else :disabled="busy" @click="run(load)">刷新成绩</button></div>
<p class="scope">当前班级 · {{roomName}}</p>
<fieldset :disabled="busy">
<template v-if="detail&&selected">
<h4>{{selected.title}} · {{selected.name}}</h4>
<article v-for="(q,i) in detail.questions">
<strong>{{i+1}}. {{q.stem}}</strong>
<p v-if="q.options.length">{{q.options.map((v,j)=>'ABCDEFGH'[j]+'. '+v).join('　')}}</p>
<p>参考答案　{{detail.keys[i]||'未设置'}}</p>
<div v-if="q.kind==='photo'">
<a v-for="pic in detail.photos.filter(x=>x.question===i)" :href="'/api/v1/'+base+'/'+selected.id+'/photos/'+pic.id" target="_blank" rel="noopener"><img :src="'/api/v1/'+base+'/'+selected.id+'/photos/'+pic.id" alt="查看作业照片"></a>
</div>
<div v-else class="response">{{detail.answers[i]||'未作答'}}</div>
<p v-if="detail.automatic[i]!=null">自动判分　{{detail.automatic[i]}} 分</p>
<button v-else @click="run(()=>ai(i))">{{q.kind==='photo'?'识别手写并建议评分':'AI 辅助批改'}}</button>
<p v-if="hints[i]">{{hints[i].transcription}}　{{hints[i].comment}}　建议分：{{hints[i].score??'需人工判断'}}</p>
<label>确认得分 <input type="number" min="0" :max="q.points" v-model.number="scores[i]"> / {{q.points}}</label>
</article>
<details v-if="detail.history.length"><summary>历史成绩 · {{detail.history.length}} 个版本</summary>
<p v-for="h in detail.history">V{{h.version}} · {{h.total}} 分 · {{new Date(h.created).toLocaleString()}} · {{h.note}}</p></details>
<template v-if="rights.includes(detail.history.length?'edit':'record')">
<textarea v-model="note" :placeholder="detail.history.length?'改分原因（必填）':'复核备注（仅教师可见）'"/>
<button class="primary" :disabled="incomplete" @click="run(save)">{{incomplete?'请先填写全部题目分数':'确认登记 · '+total+' 分'}}</button></template>
<p v-else>无登记或修改成绩权限</p>
</template>
<template v-else>
<div v-if="role==='teacher'" class="segments" aria-label="批改状态">
<button v-for="s in ['全部','待复核','待公布','已公布','未交']" :key="s" :aria-pressed="stage===s" @click="stage=s">{{s}}</button></div>
<p v-if="!filteredRows.length" class="empty">{{rows.length?'没有符合条件的作业':'本班暂无成绩记录'}}</p>
<template v-for="(r,i) in filteredRows">
<div v-if="role==='teacher'&&r.id!==filteredRows[i-1]?.id" class="bar group"><b>{{r.title}}</b>
<button v-if="rights.includes('publish')" @click="run(()=>visibility(r))">{{r.show_keys?'撤回答案':'公布答案'}}</button></div>
<div class="bar record"><span class="studentName">{{r.name}} <small v-if="role!=='teacher'"> · {{r.title}}</small></span>
<template v-if="role==='teacher'"><span>{{!r.submitted?'未交':!r.version?'待复核':r.total+' 分 · '+(r.released?'已公布':'待公布')}}</span>
<button v-if="r.submitted" @click="run(()=>review(r))">{{r.version?'查看记录':'批改'}}</button>
<button v-if="r.version&&!r.released&&rights.includes('record')" @click="run(()=>release(r))">公布成绩</button></template>
<strong v-else>{{r.total}} / {{r.maximum}} 分</strong></div>
</template>
</template>
<template v-if="role==='student'">
<div class="bar"><h4>{{wrong?'错题本':'教师答案区'}}</h4><button @click="wrong=!wrong">{{wrong?'查看教师答案':'仅看错题'}}</button></div>
<div v-if="wrong&&mistakes.length" class="notebook">
 <b>共 {{mistakes.length}} 题 · {{mistakes.filter(x=>!revised(x.p,x.i)).length}} 题待订正</b>
 <select v-model="topic" aria-label="按知识点筛选"><option value="">全部知识点</option><option v-for="[id,name] in tags" :value="id">{{name}}</option></select>
 <button :aria-pressed="pendingOnly" @click="pendingOnly=!pendingOnly">{{pendingOnly?'显示全部':'只看待订正'}}</button>
</div>
<p v-if="wrong&&papers.length&&!mistakes.some(x=>visible(x.p,x.i))">当前没有符合条件的错题。</p>
<p v-if="!papers.length">暂无可查看的教师答案。</p>
<p>仅显示已交卷且教师已授权的题目。错题还需公布成绩。</p>
<template v-for="p in papers"><template v-for="(q,i) in p.questions"><article v-if="visible(p,i)" :key="p.id+i">
<small>{{p.title}} · 第 {{i+1}} 题</small>
<h4>{{q.stem}}</h4><p>{{q.options.map((v,j)=>'ABCDEFGH'[j]+'. '+v).join('　')}}</p>
<p>我的作答　{{p.answers[i]||(q.kind==='photo'?'见原答卷照片':'未作答')}}</p>
<b>教师答案　{{p.keys[i]||'未提供'}}</b>
<div v-if="wrong">
<b>{{revised(p,i)?'已订正':'待订正'}} · {{p.scores?.[i]}} / {{q.points}} 分</b>
<div v-for="tag in p.tags.filter(t=>t.position===i)" :key="tag.id" class="tagPractice">
 <small>{{tag.skill}} · {{tag.name}}</small>
 <PracticeSet @finished="emit('practiced')" :base="'classes/'+room+'/insights'" :days="0" :topic="tag.id" :api="api"/>
</div>
<p v-for="r in corrections.filter(x=>x.paper===p.id&&x.position===i)">{{new Date(r.created).toLocaleString()}} · {{r.content}}</p>
<textarea v-model="notes[p.id+':'+i]" maxlength="1500" placeholder="写下订正答案或复习心得"/>
<button :disabled="!notes[p.id+':'+i]?.trim()" @click="run(()=>correct(p.id,i))">保存订正</button>
</div></article></template></template>
</template>
</fieldset>
<p v-if="busy||msg" role="status">{{busy?'正在处理…':msg}}</p>
</section>
</template>
<style scoped>
.notebook{display:flex;gap:10px;flex-wrap:wrap;align-items:center;background:var(--tint);padding:14px;border-radius:14px}
.notebook select{width:auto;max-width:100%;margin:0}
.notebook [aria-pressed=true]{background:var(--brand);color:white}
.tagPractice{padding:12px;margin:12px 0;background:white;border-radius:14px}

.scope{border-left:3px solid #00785f;padding-left:10px;color:#00785f}.grading{margin:18px 0;overflow-wrap:anywhere}.bar,h3{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.bar{justify-content:space-between}h3{margin:0}fieldset{margin:0;border:0;padding:0;min-width:0}
.group,article{padding:14px;background:#eef9f5;border-radius:12px;margin:14px 0}.record{padding:10px 0;border-bottom:1px solid #e3eeeb}img{max-width:100%;max-height:340px}input,textarea,.response{border:1px solid #cadbd5;border-radius:10px;padding:10px;background:white;white-space:pre-wrap}input{width:80px}textarea{width:100%;margin-top:15px;font:inherit}p[role=status]{position:sticky;bottom:12px;padding:12px;background:#fff0cf;color:#754200}button{font-size:14px}strong{white-space:pre-wrap}
</style>
