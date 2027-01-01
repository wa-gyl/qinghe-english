<script setup lang="ts">
import {useReadiness} from './readiness'
const missing=useReadiness()
import ReviewPlan,{type ReviewTopic} from './ReviewPlan.vue'
import {ref,computed,watch} from 'vue'
import {ChartNoAxesCombined,Download,Sparkles} from 'lucide-vue-next'
type Metric={name:string,skill:string,rate:number|null,n:number,status:string}
type Point=Metric & {id:string,missed:number,affected:number,guidance:string,practice?:{rounds:number,attempted:number,passed:number,learners:number}}
type Entry={title:string,category:string,opens:string,assigned:number,submitted:number,graded:number,average:number|null,correct?:(number|null)[]}
type Report={discussion?:{name:string,count:number,action:string}[],week?:{rounds:number,perfect:number,previous:number},review:ReviewTopic[],group:boolean,name:string,room:string,period:string,scope:string,completion:number|null,accuracy:number|null,average:number|null,submitted:number,assigned:number,graded:number,skills:Metric[],errors:number,untagged:number,topics:Point[],trend:Entry[],tip:string,lessons:{lesson:string,unit:string,book:string,title:string,completed:string|null}[]}
type Catalog={topics:{name:string,skill:string,id:string,mine:boolean,archived:boolean}[],papers:{id:string,title:string,published:string|null,questions:{stem:string}[]}[],tags:{paper:string,position:number,topic:string}[]}
const props=defineProps<{room:string,role:string,uid:string,members:{member?:string,name:string,role:string}[],rights:string[],epoch:number,api:(url:string,body?:object,method?:string)=>Promise<any>}>()
const base='classes/'+props.room+'/insights'
const teacher=props.role==='teacher'
const students=computed(()=>props.members.filter(x=>x.role==='student'))
const target=ref(''),days=ref(props.role==='parent'?7:28),data=ref<Report>(),msg=ref(''),busy=ref(false)
type Plan={degraded:boolean,reason:string,source:string,text:string,steps?:[string,string][],days?:number,skill?:string}
const suggestion=ref<Plan>(),planning=ref(false)
const planName=computed(()=>teacher?(target.value?'个人辅导':'班级讲评'):'家庭陪练')
const catalog=ref<Catalog>(),name=ref(''),skill=ref('语法'),paper=ref(''),position=ref(0),selected=ref<string[]>([])
const skills=['词汇','语法','听力','口语','阅读','写作']
const search=computed(()=>'?days='+days.value+(target.value?'&student='+target.value:''))
const active=computed(()=>catalog.value?.papers.find(x=>x.id===paper.value))
const priority=computed(()=>data.value?.topics.filter(t=>t.status==='重点复习')??[])
async function refreshPractice(){
 const current=data.value
 const result=await props.api(base+search.value)
 if(current&&current===data.value){current.topics=result.topics;current.review=result.review}
}
const chart=computed(()=>data.value?.trend.filter(t=>t.average!==null).slice(-10)??[])
const coords=computed(()=>chart.value.map((r,i)=>({x:chart.value.length===1?250:28+444*i/(chart.value.length-1),y:124-Number(r.average)})))
function percent(value:number|null){return value===null?'—':value+'%'}
async function run(fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{await fn()}catch(e){msg.value=(e as Error).message}finally{busy.value=false}
}
async function load(){
 data.value=undefined;suggestion.value=undefined
 if(teacher?!props.rights.includes('grade'):!target.value)return
 data.value=await props.api(base+search.value)
}
watch(()=>props.epoch,()=>{
 target.value=teacher?'':props.role==='student'?props.uid:students.value[0]?.member??''
 run(load)
},{immediate:true})
function syncTags(){
 selected.value=catalog.value?.tags.filter(t=>t.paper===paper.value&&t.position===position.value).map(t=>t.topic)??[]
}
async function refreshTags(){
 const c:Catalog=await props.api(base+'/catalog')
 catalog.value=c
 if(!active.value){paper.value=c.papers[0]?.id??'';position.value=0}
 syncTags()
}
async function recognize(){
 if(!confirm('确认题面已脱敏？将未标注的题干与选项发送至机构模型，已有标签保留。'))return
 const r=await props.api(base+'/recognize/'+paper.value,{})
 await refreshTags();await load()
 msg.value='已标注 '+r.count+' 题，剩余 '+r.remaining+' 题。请核对标签。'
}
async function newTopic(){
 await props.api(base+'/topics',{name:name.value,skill:skill.value})
 name.value='';await refreshTags()
}
async function saveTags(){
 await props.api(base+'/tags/'+paper.value+'/'+position.value,selected.value,'PUT')
 await refreshTags();await load();msg.value='已更新本题标签和学情统计'
}
async function plan(statistics=false){
 const scope=search.value
 planning.value=true
 try{
  const result=await props.api(base+'/plan'+scope+(statistics?'&statistics=true':''),{})
  if(scope===search.value)suggestion.value=result
 }finally{planning.value=false}
}
async function mark(id:string,done:boolean){
 await props.api(base+'/study/'+id+'?done='+done,{},'PUT')
 await load()
}
const planBox=ref<HTMLElement>()
function focusPlan(){
 planBox.value?.focus({preventScroll:true})
 planBox.value?.scrollIntoView({block:'center'})
}
defineExpose({data,focusPlan,refreshPractice:()=>run(refreshPractice)})
</script>
<template>
<section class="insight" v-if="!teacher||rights.includes('grade')||rights.includes('publish')">
<div class="flex"><h3><ChartNoAxesCombined/> 学情分析</h3>
<button :disabled="busy" @click="run(load)">刷新报告</button></div>
<fieldset :disabled="busy">
<div class="flex" v-if="!teacher||rights.includes('grade')">
<select aria-label="报告对象" v-if="role!=='student'" v-model="target" @change="run(load)">
<option v-if="teacher" value="">班级整体</option>
<option v-for="x in students" :value="x.member">{{x.name}} · {{x.member?.slice(0,5)}}</option>
</select>
<select aria-label="统计周期" v-model="days" @change="run(load)"><option v-for="n in [7,28,90,0]" :value="n">{{n?'近 '+n+' 天':'全部时间'}}</option></select>
</div>
<section ref="planBox" tabindex="-1" v-if="teacher||role==='parent'" class="coachPlan" :class="{family:!teacher}" :aria-busy="planning">
 <div class="flex"><b><Sparkles :size="19"/> 小禾 AI · {{planName}}</b>
 <button :disabled="teacher&&!!missing('insight')" :title="teacher?missing('insight'):''" @click="run(plan)">{{planning?'正在分析…':suggestion?'更新计划':'生成'+planName+'计划'}}</button></div>
 <div v-if="teacher&&missing('insight')" class="flex">
  <small class="aiReason">{{missing('insight')}}</small>
  <button @click="run(()=>plan(true))">查看统计建议</button>
 </div>
 <div aria-live="polite">
 <template v-if="suggestion">
  <p role="status" class="statWarning" v-if="suggestion.degraded||suggestion.source.includes('统计建议')">本次未使用 AI（{{suggestion.reason||'模型不可用'}}），以下为系统统计建议。启用 AI 请联系管理员。</p>
  <small>{{suggestion.source}} · {{data?.period||'近 28 天'}}</small>
  <p>{{suggestion.text}}</p>
  <div class="planSteps" v-if="suggestion.steps">
   <article v-for="([label,action],i) in suggestion.steps" :key="label">
    <strong>{{i+1}}　{{label}}</strong><p>{{action}}</p>
   </article>
  </div>
 </template>
 <p v-else>{{teacher?'结合当前报告，安排示范、巩固和复测。':'今晚用 5 分钟，陪孩子练一项英语能力。'}}</p>
 </div>
</section>
<template v-if="data">
<p>{{data.room}} · {{data.name}}　{{data.scope}}</p>
<div class="tiles">
<div>作业完成率<b>{{percent(data.completion)}}</b><small>已交 {{data.submitted}} / {{data.assigned}}</small></div>
<div>平均分<b>{{data.average??'—'}}</b><small>百分制 · {{data.graded}} 份</small></div>
<div>满分题占比<b>{{percent(data.accuracy)}}</b><small>按有效作答统计</small></div>
</div>
<section class="coachPlan family" v-if="data.week">
 <b><Sparkles :size="18"/> 家庭学习周报 · 近 7 天</b>
 <p>专项练习 {{data.week.rounds}} 组，全部答对 {{data.week.perfect}} 组。前 7 天完成 {{data.week.previous}} 组。</p>
 <p v-if="data.review.some(t=>t.ready)">今晚可以陪孩子复习「{{data.review.find(t=>t.ready)?.name}}」，请孩子解释一个例句，再换个情境试一试。</p>
 <p v-else>今天没有到期复习。请孩子分享这周记住的一句话。</p>
</section>
<section class="coachPlan" v-if="data.discussion?.length">
 <b><Sparkles :size="18"/> 优先讲评 · 按失分人数排序</b>
 <p v-for="d in data.discussion" :key="d.name">{{d.name}} · {{d.count}} 人失分。{{d.action}}。</p>
</section>
<ReviewPlan v-if="data.review.length" :key="target" :base="base" :api="api" :role="role" :group="data.group" :items="data.review" @finished="run(refreshPractice)"/>
<div class="focus">
 <b>{{teacher?(target?'个人讲评建议':'班级讲评重点'):role==='parent'?'陪孩子复习':'小禾复习建议'}}</b>
 <p>{{data.errors}} 次失分 · {{priority.length}} 个重点复习知识点</p>
 <p v-if="priority.length">{{teacher?'优先讲解':role==='parent'?'请孩子用自己的话讲讲':'先练一练'}}「{{priority[0].name}}」 · {{priority[0].guidance}}。</p>
 <p v-else>{{data.errors?'先看失分题，暂不判定为薄弱点。':'本周期暂无已统计的失分题。'}}</p>
 <small v-if="data.untagged">{{data.untagged}} 次失分尚未标注。{{teacher?'请在下方标注知识点后再分析。':'等待老师标注知识点后再分析。'}}</small>
</div>
<h4>知识点掌握度</h4>
<p>按正式成绩得分率统计。少于 5 次暂不判断，低于 70% 重点复习，达到 85% 视为掌握良好。</p>
<p v-if="!data.topics.length">还没有带知识点标签的有效成绩。</p>
<div class="points">
 <section v-for="t in data.topics" :key="t.id" class="point">
  <div class="flex"><b>{{t.name}}</b><small>{{t.skill}}</small><strong :class="{weak:t.status==='重点复习'}">{{t.status}}</strong></div>
  <div class="meter"><progress max="100" :value="t.rate??0"/><b>{{percent(t.rate)}}</b></div>
  <small>{{t.n}} 次作答 · {{t.missed}} 次失分<template v-if="teacher&&!target"> · 涉及 {{t.affected}} 人</template></small>
  <p v-if="t.practice">专项练习 · {{t.practice.rounds}} 组 · 答对 {{t.practice.passed}} / {{t.practice.attempted}}<template v-if="teacher&&!target"> · {{t.practice.learners}} 人参与</template></p>
  <p v-else-if="t.missed">{{role==='parent'?'可以陪孩子一起练习。':t.guidance+'。'}}</p>

 </section>
</div>
<div class="split">
<div><h4>成绩变化 · 最近 10 次</h4>
<svg v-if="chart.length" viewBox="0 0 500 157" class="chart" role="img" aria-label="按作业开放顺序的百分制成绩">
<line v-for="y in [24,74,124]" x1="10" x2="491" :y1="y" :y2="y" stroke="#c6ddd8"/>
<polyline :points="coords.map(v=>v.x+','+v.y).join(' ')" fill="none" stroke="#03846d" stroke-width="3"/>
<g v-for="(v,i) in coords"><circle :cx="v.x" :cy="v.y" r="5" fill="#03846d"/>
<text :x="v.x" :y="v.y-10">{{chart[i].average}}</text><text :x="v.x" y="150">{{chart[i].opens.slice(5,10)}}</text></g>
</svg>
<p v-else>暂无可统计的成绩。</p>
<p>按作业开放时间排列，未交及待复核不计零分。</p>
</div>
<div><h4>六项能力 · 得分率</h4>
<div class="metric" v-for="s in data.skills"><span>{{s.name}}</span><progress max="100" :value="s.rate??0"/><span>{{percent(s.rate)}}</span><small>{{s.n}} 次</small></div></div>
</div>
<div v-if="role==='student'" class="advice"><b>复习建议</b><p>{{data.tip}}</p>
<button @click="run(plan)">获取练习计划</button><p v-if="suggestion">{{suggestion.source}} · {{suggestion.text}}</p></div>
<details open><summary>累计授课 {{data.lessons.length}} 课 <span v-if="target"> · 自报已学 {{data.lessons.filter(x=>x.completed).length}} 课</span></summary>
<div v-for="l in data.lessons" class="topic"><span>{{l.book}} · {{l.unit}} · {{l.title}}</span>
<button v-if="role==='student'" @click="run(()=>mark(l.lesson,!l.completed))">{{l.completed?'已学完 · 撤销':'标记已学'}}</button>
<small v-else-if="target">{{l.completed?'已学':'未标记'}}</small></div></details>
<details><summary>作业明细 · {{data.trend.length}} 项</summary>
<div v-for="t in [...data.trend].reverse()"><h4>{{t.title}} · {{t.category}}</h4>
<p>{{t.opens}}　提交 {{t.submitted}} / {{t.assigned}}　百分制 {{t.average??'—'}}</p>
<p v-if="t.correct">各题正确率　{{t.correct.map((v,i)=>(i+1)+'. '+percent(v)).join('　')}}</p></div></details>
<div class="flex">
<a v-if="!teacher||rights.includes('export')" :href="'/api/v1/'+base+search+'&output=pdf'" download><Download/> PDF 学习报告</a>
<a v-if="teacher&&rights.includes('export')" :href="'/api/v1/'+base+search+'&output=xlsx'" download><Download/> Excel 成绩表</a>
</div>
</template>
<details v-if="teacher&&rights.includes('publish')" @toggle="($event.target as HTMLDetailsElement).open&&run(refreshTags)">
<summary>知识点管理与试题标注</summary>
<template v-if="catalog">
<div class="flex"><select aria-label="能力" v-model="skill"><option v-for="k in skills">{{k}}</option></select>
<input v-model.trim="name" maxlength="36" placeholder="新知识点名称">
<button :disabled="!name" @click="run(newTopic)">添加知识点</button></div>
<p>先保存作业，再选择题目并勾选标签。调整标签会重新统计历史成绩，不改变分数。</p>
<select aria-label="作业" v-model="paper" @change="position=0;syncTags()"><option v-for="p in catalog.papers" :value="p.id">{{p.title}} · {{p.id.slice(0,5)}}</option></select>
<button v-if="active?.published" :disabled="!!missing('parse')" :title="missing('parse')" @click="run(recognize)" >小禾 AI · 补齐未标注题目</button><small v-if="active?.published" class="aiReason">{{missing('parse')}}</small>
<select aria-label="题号" v-model="position" @change="syncTags"><option v-for="(q,i) in active?.questions" :value="i">{{i+1}}. {{q.stem.slice(0,40)}}</option></select>
<div v-for="t in catalog.topics" class="topic">
<label><input type="checkbox" :disabled="!paper||(t.archived&&!selected.includes(t.id))" v-model="selected" :value="t.id">{{t.skill}} · {{t.name}}{{t.archived?'（归档）':''}}</label>
<button v-if="t.mine" @click="run(async()=>{await api(base+'/topics/'+t.id+'?archived='+!t.archived,{},'PUT');await refreshTags()})">{{t.archived?'恢复':'归档'}}</button></div>
<button class="primary" :disabled="!active" @click="run(saveTags)">保存本题标签</button>
</template></details>
</fieldset>
<p role="status" v-if="busy||msg">{{busy?'加载中…':msg}}</p>
</section></template>
<style scoped>
.coachPlan{--ink:#086757;--wash:#edf9f5;background:var(--wash);padding:18px;border-radius:18px;margin:16px 0}
.coachPlan.family{--ink:#484e96;--wash:#f2f3ff}
.coachPlan .flex{justify-content:space-between;margin-bottom:8px}
.coachPlan b{display:flex;align-items:center;gap:7px;color:var(--ink)}
.coachPlan button{background:var(--ink);color:white;min-height:44px;border-radius:12px;padding:8px 14px}
.coachPlan p{margin:6px 0;line-height:1.65}
.statWarning{padding:12px;background:#fff3cd;color:#774904;border-radius:10px}
.planSteps{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,205px),1fr));gap:10px;margin-top:12px}
.planSteps article{background:white;border-radius:12px;padding:14px}
.planSteps strong{color:var(--ink)}

.focus{background:linear-gradient(105deg,var(--tint),var(--wash));padding:18px;border-radius:18px;margin:18px 0}
.focus b,.point strong{color:var(--brand)}
.focus p,.point p{margin:8px 0;line-height:1.55}
.points{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));align-items:start;gap:14px}
.point{border:1px solid var(--edge);border-radius:16px;padding:15px;min-width:0}
.point strong{margin-left:auto;font-size:14px}.point strong.weak{color:#984819}
.meter{display:flex;align-items:center;gap:10px;margin:10px 0}
.meter progress{min-width:0;flex:1;width:auto;height:10px;accent-color:var(--brand)}

.insight{margin:18px 0;overflow-wrap:anywhere}fieldset{border:0;margin:0;padding:0;min-width:0}.flex,.topic,h3,a{display:flex;align-items:center;gap:9px;flex-wrap:wrap}.flex,.topic{justify-content:space-between}select,input:not([type=checkbox]){min-width:0;max-width:100%;width:100%;border:1px solid #c4dcd8;border-radius:10px;padding:10px;font:inherit;margin:5px 0}.flex select{flex:1;min-width:125px}.flex input{flex:1;min-width:130px}h3{margin:0}.tiles,.split{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.tiles div,.advice{padding:18px;background:#e6f7ef;border-radius:12px;color:#12554a;font-size:14px}.tiles b{display:block;margin:8px 0;font-size:26px}.split{grid-template-columns:1fr 1fr;gap:24px}.split>div{min-width:0}.chart{width:100%;height:auto;fill:#28544c;text-anchor:middle;font:14px system-ui}.metric{display:grid;grid-template-columns:36px 1fr 56px 54px;gap:6px;align-items:center;margin:9px 0;font-size:14px}progress{accent-color:#03846d;width:100%;min-width:0}.topic{padding:12px 0;border-bottom:1px solid #e6efec;font-size:14px}.weak{color:#9b5006}details{margin:17px 0}summary{cursor:pointer;font-weight:600;padding:10px 0}a{color:#006953;font-size:14px;padding:10px;background:#f1f8f5;border-radius:10px;text-decoration:none}label{margin:0}input[type=checkbox]{accent-color:teal;margin-right:10px}button{font-size:14px}
@media(max-width:720px){.split{grid-template-columns:1fr;gap:0}.insight{padding:13px}.tiles{gap:5px}.tiles div{padding:10px 5px;font-size:12px}.tiles b{font-size:17px}.tiles small{letter-spacing:0}.metric{grid-template-columns:34px 1fr 50px 42px}}
</style>
