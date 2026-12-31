<script setup lang="ts">
import {computed,ref,watch} from 'vue'
type Person={id:string,name:string,role:string,login?:string}
type Log={id:number,name:string,action:string,target:string,at:string}
type Data={links:{parent:string,child:string}[],students:{room:string,member:string}[],logs:Log[]}
const props=defineProps<{people:Person[],rooms:{id:string,name:string}[],room:string,epoch:number,api:(url:string,body?:object,method?:string)=>Promise<any>}>()
const emit=defineEmits(['reload'])
const data=ref<Data>(),user=ref(''),student=ref(''),destination=ref(''),pair=ref('')
const busy=ref(false),notice=ref(''),secret=ref<{login:string,password:string}>()
const unplaced=ref(''),parent=ref(''),child=ref('')
const roles:Record<string,string>={teacher:'教师',parent:'家长',student:'学生'}
const roomName=(id:string)=>props.rooms.find(r=>r.id===id)?.name
function person(id:string){
 const x=props.people.find(m=>m.id===id)
 return x?x.name+' · '+x.login:id
}
const students=computed(()=>data.value?.students.filter(s=>s.room===props.room)??[])
const targets=computed(()=>props.rooms.filter(r=>r.id!==props.room&&!data.value?.students.some(x=>x.member===student.value&&x.room===r.id)))
async function load(){
 try{data.value=await props.api('admin/operations')}
 catch(e){notice.value=(e as Error).message}
}
watch(()=>props.epoch,load,{immediate:true})
async function act(path:string,question:string,body?:object){
 if(busy.value||!confirm(question))return
 busy.value=true;notice.value='';secret.value=undefined
 try{
  const result=await props.api('admin/'+path,body,body?'POST':'DELETE')
  if(result.password){secret.value=result;await load()}
  else{student.value=destination.value=pair.value=unplaced.value=parent.value=child.value='';notice.value='变更已保存';emit('reload')}
 }catch(e){notice.value=(e as Error).message}
 finally{busy.value=false}
}
function selectUser(id:string){
 user.value=id;secret.value=undefined;notice.value=''
 document.querySelector<HTMLElement>('#operations select')?.focus()
}
defineExpose({selectUser})
function move(to:string){
 const action=to?'转至「'+roomName(to)+'」':'退班'
 act('move/'+student.value,'确认将 '+person(student.value)+' 从「'+roomName(props.room)+'」'+action+'？原班访问权限将撤销，历史记录只读保留。已开考且未交卷的测试将继续限制 AI 答疑和专项练习至截止，建议先交卷。',{source:props.room,destination:to||null})
}
function unlink(){
 const [parent,child]=pair.value.split('/')
 act('guardians/'+pair.value,'确认解除家长 '+person(parent)+' 与学生 '+person(child)+' 的绑定？家长将退出登录。')
}
</script>
<template>
<section id="operations">
<h3>账号与学籍管理</h3>
<fieldset :disabled="busy">
<div class="op"><label>重置登录密码<select v-model="user" @change="secret=undefined">
<option value="">选择账号</option>
<option v-for="x in people.filter(x=>x.role!=='admin')" :key="x.id" :value="x.id">{{roles[x.role]}} · {{person(x.id)}}</option>
</select></label>
<button :disabled="!user" @click="act('reset/'+user,'确认重置 '+person(user)+' 的密码并注销全部登录？',{})">重置密码</button>
<div v-if="secret" class="secret">{{secret.login}} 临时密码 <code>{{secret.password}}</code>
<p>请单独安全交付。24 小时内有效，登录时必须更换。</p>
<button @click="secret=undefined">隐藏临时密码</button></div>
</div>
<template v-if="room">
<div class="op"><label>直接分班<select v-model="unplaced"><option value="">选择未分班学生</option>
<option v-for="s in people.filter(x=>x.role==='student'&&data&&!data.students.some(a=>a.member===x.id))" :key="s.id" :value="s.id">{{person(s.id)}}</option></select></label>
<button :disabled="!unplaced" @click="act('assign','确认将 '+person(unplaced)+' 分到 '+roomName(room)+'？',{member:unplaced,room})">加入当前班级</button>
</div><div class="op"><label>{{roomName(room)}} · 转班与退班<select aria-label="原班学生" v-model="student" @change="destination=''">
<option value="">选择本班学生</option>
<option v-for="x in students" :value="x.member" :key="x.member">{{person(x.member)}}</option>
</select></label>
<select aria-label="目标班级" v-model="destination" :disabled="!student">
<option value="">选择目标班级</option>
<option v-for="r in targets" :value="r.id" :key="r.id">{{r.name}}</option>
</select>
<button :disabled="!student||!destination" @click="move(destination)">确认转班</button>
<button class="danger" :disabled="!student" @click="move('')">退出本班</button></div>
</template>
<div class="op"><label>直接绑定家长与学生<select v-model="parent"><option value="">选择家长</option>
<option v-for="p in people.filter(x=>x.role==='parent')" :key="p.id" :value="p.id">{{person(p.id)}}</option></select></label>
<select v-model="child" aria-label="绑定学生"><option value="">选择学生</option>
<option v-for="s in people.filter(x=>x.role==='student')" :key="s.id" :value="s.id">{{person(s.id)}}</option></select>
<button :disabled="!parent||!child" @click="act('assign','已核实监护关系，确认绑定 '+person(parent)+' 与 '+person(child)+'？',{member:parent,child})">确认绑定</button>
<label>家长与学生绑定<select v-model="pair">
<option value="">选择绑定关系</option>
<option v-for="x in data?.links" :key="x.parent+x.child" :value="x.parent+'/'+x.child">{{person(x.parent)}} → {{person(x.child)}}</option>
</select></label>
<button class="danger" :disabled="!pair" @click="unlink">解除绑定</button></div>
<p role="status" v-if="notice">{{notice}}</p>
</fieldset>
<details><summary>机构操作日志 · 最近 100 条</summary>
<button @click="load">刷新日志</button>
<div class="logs">
<p v-for="l in data?.logs" :key="l.id"><strong>{{l.name}} · {{l.action}}</strong><br>{{new Date(l.at).toLocaleString('zh-CN')}}<br>{{l.target}}</p>
</div></details>
</section>
</template>
<style scoped>
fieldset{border:none;min-width:0;padding:0;margin:0}
button{display:inline-flex;padding:10px;margin:10px 8px 6px 0;background:#ddf7ed;font-size:14px}
.danger{color:#a33726;background:#fff0ea}
.secret{padding:12px;background:#fff5d9;border-radius:10px}
code{user-select:all}
summary{cursor:pointer;color:#006953;margin-top:16px}
.logs{max-height:300px;overflow:auto}
.logs p{border-top:1px solid #e3eeeb;padding-top:6px}
</style>
