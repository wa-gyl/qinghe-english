<script setup lang="ts">
import Operations from './Operations.vue'
import {ref,computed,watch,nextTick} from 'vue'
type Row=Record<string,string>
const props=defineProps<{page:string,me:{role:string,people:{name:string,id:string,role:string,login?:string}[],rooms:{id:string,name:string,permissions?:string[]}[]},room:string,epoch:number,api:(url:string,body?:object,method?:string)=>Promise<any>}>()
const emit=defineEmits(['reload','visit'])
const admin=props.me.role==='admin',teacher=props.me.role==='teacher'
const base='classes/'+props.room
const rights=computed(()=>props.me.rooms.find(x=>x.id===props.room)?.permissions??[])
const overview=ref<{id:string,name:string,lessons:number,taught:number,unit:string,teachers:string}[]>([])
const pending=ref<Row[]>([]),requests=ref<Row[]>([]),progress=ref<Row[]>([]),books=ref<Row[]>([])
const txt=ref(''),created=ref<Row[]>([]),roomName=ref(''),targetRoom=ref(''),childLogin=ref(''),childName=ref('')
const available=ref<Row[]>([]),waiting=computed(()=>requests.value.some(x=>x.status==='pending'))
const title=ref(''),edition=ref(''),lines=ref(''),file=ref<File>(),book=ref('')
const lesson=ref(''),date=ref(new Date(Date.now()+28800000).toISOString().slice(0,10))
const notice=ref(''),busy=ref(false)
const roles:Record<string,string>={'学生':'student','教师':'teacher','家长':'parent'}
const roleNames=Object.fromEntries(Object.entries(roles).map(([name,value])=>[value,name]))
type Account={id:string,login:string,name:string,role:string,approval:string,active:boolean,warning:string|null}
const accounts=ref<Account[]>([]),search=ref(''),filter=ref('')
const ops=ref<InstanceType<typeof Operations>>()
const matches=computed(()=>{
 const term=search.value.trim().toLowerCase()
 return accounts.value.filter(x=>(!filter.value||filter.value===x.role)&&
  (x.login.toLowerCase().includes(term)||x.name.toLowerCase().includes(term)))
})
function status(x:Account){
 if(!x.active)return x.approval==='pending'?'待审核 · 暂不能登录':x.approval==='rejected'?'审核未通过':'未启用'
 return x.warning||'已启用'
}
function find(login:string){
 search.value=login;filter.value=''
 emit('visit','accounts')
 nextTick(()=>document.querySelector<HTMLElement>('#accounts input')?.focus())
}
const states:Record<string,string>={pending:'待审批',approved:'已通过',rejected:'已拒绝'}
async function load(){
 const data=await props.api('office')
 overview.value=data.overview
 available.value=data.available;requests.value=data.requests;pending.value=data.pending;accounts.value=data.accounts
 if(props.room)progress.value=await props.api(base+'/progress')
 if(teacher)books.value=await props.api('books')
}
async function perform(action:()=>Promise<unknown>,message='已保存',reload=false){
 if(busy.value)return
 busy.value=true;notice.value=''
 try{
  await action();notice.value=message
  if(reload)emit('reload')
  else await load()
 }catch(e){notice.value=(e as Error).message}
 finally{busy.value=false}
}
watch(()=>props.epoch,()=>load().catch(e=>notice.value=e.message),{immediate:true})
async function preview(event:Event){
 const input=event.target as HTMLInputElement
 const file=input.files?.[0]
 input.value=''
 if(!file)return
 if(txt.value.trim()&&!confirm('用表格内容替换当前输入？'))return
 await perform(async()=>{
  const rows:string[][]=await props.api('admin/preview',file)
  txt.value=rows.map(r=>r.join('\t')).join('\n')
 },'已读取，请核对三列后再创建账号')
}
const batch=ref(false)
const single=ref({login:'',name:'',role:'学生'})
const targets=ref<string[]>([])
const children=computed(()=>props.me.people.filter(x=>x.role==='student'))
const entries=computed(()=>{
 if(!batch.value)return [single.value]
 const lines=txt.value.split(/\r?\n/).map(l=>l.trim()).filter(Boolean)
 if(/^账号[,，\t]姓名[,，\t]身份$/.test(lines[0]))lines.shift()
 return lines.map(line=>{
  const [login,name,role,...rest]=line.split(/[,，\t]/).map(v=>v.trim())
  return {login,name,role:rest.length?'':role}
 })
})
watch([txt,batch,()=>single.value.role],()=>targets.value=[])
const accountErrors=computed(()=>entries.value.map(({login,name,role})=>{
 if(!login||!name||!Object.hasOwn(roles,role))return '请填写账号、姓名和正确身份'
 if(!/^[a-zA-Z0-9_.-]{3,48}$/.test(login))return '账号需为 3 至 48 位，仅限英文字母、数字、点、下划线和短横线'
 if(name.length>90)return '姓名最多 90 字'
 return ''
}))
async function importUsers(){
 const rows=entries.value.map(({login,name,role},i)=>{
  const target=targets.value[i]||undefined
  return {login,name,role:roles[role],...(role==='家长'?{child:target}:{room:target})}
 })
 created.value=await props.api('members',rows)
 txt.value='';targets.value=[];single.value.login='';single.value.name=''
 search.value='';filter.value=''
}
function apply(){
 perform(async()=>{
  await props.api('requests',props.me.role==='parent'?{login:childLogin.value,name:childName.value}:{room:targetRoom.value})
  targetRoom.value=childLogin.value=childName.value=''
 },'申请已提交，请等待管理员审批')
}
async function addBook(){
 const lessons=lines.value.trim().split('\n').map(line=>{
  const [unit,...titles]=line.split(/[,，]/)
  return {unit,title:titles.join('，')}
 })
 file.value=undefined
 book.value=(await props.api('books',{title:title.value,edition:edition.value,lessons})).id
 title.value=edition.value=lines.value=''
}
function decide(path:string,approve:boolean){
 perform(()=>props.api(path,{approve},'PATCH'),'已处理',true)
}
defineExpose({overview,applications:computed(()=>[...pending.value,...requests.value.filter(x=>x.status==='pending')]),reviews:computed(()=>pending.value.length+requests.value.filter(x=>x.status==='pending').length)})
</script>
<template>
<div class="office">

<div v-if="notice" role="status" @click="notice=''">{{notice}}　×</div>
<fieldset :disabled="busy">
<section v-if="admin" v-show="page==='enroll'" id="enroll">
<h3>账号建档</h3>
<div class="modes">
<button :aria-pressed="!batch" @click="batch=false">单个创建</button>
<button :aria-pressed="batch" @click="batch=true">批量导入</button>
</div>
<template v-if="!batch">
<label>身份<select v-model="single.role" aria-label="新账号身份"><option v-for="(_,role) in roles" :key="role">{{role}}</option></select></label>
<label>登录账号<input v-model.trim="single.login" autocomplete="off" placeholder="例如 lin01" maxlength="48"></label>
<label>姓名<input v-model.trim="single.name" autocomplete="off" placeholder="填写姓名" maxlength="90"></label>
</template>
<template v-else>
<p>每行一人，最多 100 人。预览后可逐行选班或绑定已建档的学生。修改名单后需重新选择。</p>
<a href="/api/v1/admin/template.xlsx" download>下载 Excel 模板</a>
<label>导入 XLSX 预览（最多 1 MB）<input type="file" accept=".xlsx" @change="preview"></label>
<textarea v-model="txt" aria-label="账号预览" placeholder="账号,姓名,身份&#10;lin01,林小雨,学生"></textarea>
</template>
<p class="invalid" v-if="entries.length>100">一次最多创建 100 个账号</p>
<div v-else :class="{assignments:batch}">
<div v-for="(entry,i) in entries" :key="i">
<strong v-if="batch">{{i+1}}. {{entry.name}} · {{entry.login}} · {{entry.role}}</strong>
<label v-if="entry.role==='家长'">绑定学生（可选）
<select v-model="targets[i]" :aria-label="'绑定学生 '+(i+1)">
<option :value="undefined">暂不绑定</option>
<option v-for="s in children" :key="s.id" :value="s.id">{{s.name}} · {{s.login}}</option>
</select></label>
<label v-else-if="entry.role==='教师'||entry.role==='学生'">{{entry.role==='教师'?'任教班级':'就读班级'}}（可选）
<select v-model="targets[i]" :aria-label="'选择班级 '+(i+1)">
<option :value="undefined">暂不分班</option>
<option v-for="r in me.rooms" :key="r.id" :value="r.id">{{r.name}}</option>
</select></label>
<p class="invalid" v-if="accountErrors[i]&&(batch||single.login&&single.name)">{{accountErrors[i]}}</p>
</div>
</div>
<p v-if="entries.some(x=>x.role==='教师')">教师创建后即可登录。选班后自动获得本班教学权限。</p>
<p v-if="entries.some(x=>x.role==='家长')">请先核实监护关系。绑定后家长即可查看该学生已公布的成绩。新学生请先单独建档。</p>
<button class="create" :disabled="!entries.length||entries.length>100||accountErrors.some(Boolean)" @click="perform(importUsers,'已处理，请查看下方逐条结果',true)">创建账号</button>
<div v-if="created.length" class="results">
<p>新建 {{created.filter(x=>x.password).length}} 个，跳过 {{created.filter(x=>!x.password).length}} 个。已有账号密码不变。</p>
<p v-if="created.some(x=>x.password)">初始密码仅本次显示，请单独安全交付。登录时填写账号，请勿使用姓名。</p>
<div v-for="(r,i) in created" :key="i">
<strong>{{r.login}}</strong> · {{r.status}}
<button @click="find(r.login)">查找账号</button>
<div v-if="r.password">初始密码 <code>{{r.password}}</code></div>
</div>
<button @click="created=[]">隐藏密码</button></div>
</section>
<Operations v-show="page==='operations'" ref="ops" v-if="admin" :people="me.people" :rooms="me.rooms" :room="room" :api="api" :epoch="epoch" @reload="emit('reload')"/>
<section v-if="admin" v-show="page==='accounts'" id="accounts">
<h3>机构账号 · {{matches.length}} 个</h3>
<p>跨班级查询教师、学生和家长。管理员新建的账号可直接登录。</p>
<div class="filters"><input type="search" aria-label="搜索账号或姓名" placeholder="搜索账号或姓名" v-model="search">
<select v-model="filter" aria-label="筛选身份"><option value="">全部身份</option>
<option v-for="(value,label) in roles" :value="value" :key="value">{{label}}</option></select></div>
<div class="directory">
<p v-if="!matches.length">未找到匹配的本机构账号，请核对登录账号和筛选条件。</p>
<div v-for="x in matches" :key="x.id" class="account">
<span class="monogram" :class="x.role" aria-hidden="true">{{x.name[0]}}</span>
<div><strong>{{x.name}}</strong> · {{x.login}}<br><span>{{roleNames[x.role]}} · <span :class="{attention:!x.active||x.warning}">{{status(x)}}</span></span></div>
<button v-if="x.approval==='pending'" @click="decide('teachers/'+x.id,true)">通过审核</button>
<button v-else-if="x.active" @click="emit('visit','operations');$nextTick(()=>ops?.selectUser(x.id))" >前往重置密码</button>
</div></div>
</section>
<section v-if="admin" v-show="page==='settings'" id="settings">
<h3>班级设置</h3>
<input v-model.trim="roomName" placeholder="输入新班级名称">
<button :disabled="!roomName" @click="perform(()=>api('classes',{name:roomName}),'已创建',true)">新建班级</button>
<button :disabled="!roomName||!room" @click="perform(()=>api(base,{name:roomName},'PATCH'),'已改名',true)">重命名当前班级</button>
</section>
<section v-if="!admin" id="apply">
<h3>{{teacher?'申请任教班级':me.role==='student'?'申请加入班级':'申请绑定学生'}}</h3>
<template v-if="me.role==='parent'">
<p>已绑定孩子：{{me.people.map(x=>x.name).join("、")||"暂无"}}</p>
<label>学生账号<input v-model.trim="childLogin"></label>
<label>学生姓名<input v-model.trim="childName"></label>
<button :disabled="!childLogin||!childName" @click="apply">提交绑定申请</button>
</template>
<p v-else-if="!teacher&&room">已加入{{me.rooms[0].name}}。每名学生仅限一个班级，如需转班请联系管理员。</p>
<p v-else-if="!teacher&&waiting">入班申请待审批，请勿重复申请。</p>
<template v-else>
<p>{{teacher?'可分别申请多个班级，通过后自动获得该班教学权限。':'每名学生只能加入一个班级。'}}</p>
<select v-if="available.length" v-model="targetRoom" aria-label="申请班级"><option value="">选择本机构班级</option>
<option v-for="r in available" :key="r.id" :value="r.id">{{r.name}}</option></select>
<p v-else>暂无可申请的班级</p>
<button v-if="available.length" :disabled="!targetRoom" @click="apply">提交申请</button>
</template>
</section>
<section v-show="!admin||page==='reviews'" id="reviews" ><h3>{{admin?'归属审批中心':'申请记录'}}</h3>
<p v-if="admin&&requests.length">批准前请核实申请人身份和监护关系。</p>
<p v-if="!pending.length&&!requests.length">暂无记录</p>
<div v-for="x in pending">教师 · {{x.name}}（{{x.login}}）
<button @click="decide('teachers/'+x.id,true)">通过</button><button @click="decide('teachers/'+x.id,false)">拒绝</button></div>
<div v-for="x in requests" :key="x.digest">{{roleNames[x.role]}} · {{x.name}}（{{x.login}}） · {{x.room?(x.role==='teacher'?'任教 ':'入班 ')+x.room:'绑定 '+x.child}}{{x.child_login?'（'+x.child_login+'）':''}}
<template v-if="admin"><button @click="decide('requests/'+x.digest,true)">通过</button><button @click="decide('requests/'+x.digest,false)">拒绝</button></template>
<small v-else>{{states[x.status]}}</small></div></section>
<section v-if="teacher"><h3>新建教材</h3>
<input placeholder="教材名称" v-model.trim="title"><input placeholder="版本" v-model.trim="edition">
<textarea placeholder="每行一个课次，例如&#10;Unit 1,Hello&#10;Unit 1,My family" v-model="lines"></textarea>
<button :disabled="!title||!edition||!lines.trim()" @click="perform(addBook,'教材已创建')">保存教材与课次</button></section>
<section v-if="teacher"><h3>我的教材</h3>
<select v-model="book" @change="file=undefined"><option value="">选择教材</option><option v-for="x in books" :value="x.id">{{x.title}} · {{x.edition}}</option></select>
<template v-if="book">
<p>教师私有原件 · 最大 16 MB · 再次上传会替换原件</p>
<small>支持 PDF、Word（DOCX）、PPT、PPTX、JPG、PNG 和 ZIP。ZIP 整包保存，不自动导入知识库。请勿加密，最多 500 项，解压后不超过 128 MB。</small>
<input :key="book" type="file" accept=".pdf,.docx,.ppt,.pptx,.jpg,.png,.zip" @change="file=($event.target as HTMLInputElement).files?.[0]">
<button :disabled="!file" @click="perform(()=>api('books/'+book+'/file?filename='+encodeURIComponent(file!.name),file,'PUT'),'原件已保存')">上传原件</button>
<a v-if="books.find(b=>b.id===book)?.filename" :href="'/api/v1/books/'+book+'/file'">下载原件 · {{books.find(b=>b.id===book)?.filename}}</a>
<button v-if="rights.includes('publish')" @click="perform(()=>api(base+'/books/'+book,{},'PUT'),'已关联当前班级')">当前班选用</button>
</template></section>
<section v-if="room" v-show="!admin||page==='progress'" id="progress" ><h3>班级教学进度</h3>
<p v-if="!progress.length">尚未关联教材</p>
<template v-if="rights.includes('teach')&&progress.length">
<select v-model="lesson"><option value="">请选择已授课次</option><option v-for="l in progress" :value="l.id">{{l.book}} · {{l.unit}} · {{l.title}}</option></select>
<input type="date" v-model="date">
<button :disabled="!date||!lesson" @click="perform(()=>api(base+'/progress/'+lesson+'?taught='+date,{},'PUT'),'进度已登记')">确认授课日期</button>
</template>
<div class="lessonLog" v-for="l in progress" :key="l.id">
<span :class="{taught:l.taught}">{{l.taught||'未授课'}}</span>
<div><strong>{{l.unit}} · {{l.title}}</strong><p>{{l.book}} · {{l.edition}}</p></div></div>
</section>
</fieldset></div>
</template>
<style scoped>
.office{margin-top:34px}fieldset{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:18px;border:0;min-width:0;padding:0;margin:0}
section{min-width:0;overflow-wrap:anywhere}textarea,input,select{width:100%;padding:12px;border:1px solid #c8dcd6;border-radius:9px;font:inherit;margin:5px 0;height:auto}textarea{height:108px}
button,a{display:inline-flex;margin:9px 8px 5px 0;background:#ddf7ed;font-weight:600;font-size:14px}a{padding:10px;border-radius:9px;color:#006953}div[role=status]{position:sticky;top:10px;padding:14px;background:#19394c;color:white;border-radius:9px;z-index:1}
#accounts{grid-column:1/-1}
.filters,.account{display:flex;align-items:center;justify-content:space-between;gap:10px}
.filters select{width:125px}.directory{max-height:390px;overflow:auto}
.account,.results>div{border-top:1px solid #deebe7;padding:10px 0}
.account button{flex:none;margin:0}.account span{font-size:14px;color:#486a68}.account .attention{color:#9a4410;font-weight:bold}
.results code{user-select:all}
.modes button[aria-pressed=true],button.create{color:white;background:#006953}
.assignments{max-height:360px;overflow:auto}
.assignments>div{padding:12px 0;border-top:1px solid #dcebe7}
#enroll label{margin:10px 0 0}.invalid{color:#ae202b}
</style>
