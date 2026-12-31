<script setup lang="ts">
import {ref} from 'vue'
type Archive={id:string,name:string,student:string,learner:string}
const props=defineProps<{archives:Archive[],api:(path:string)=>Promise<any>}>()
const report=ref<{submitted:number,assigned:number,tip:string,trend:{title:string,average:number|null,opens:string}[]}>()
const selected=ref(''),error=ref('')
async function show(a:Archive){
 const key=a.id+a.student
 selected.value=selected.value===key?'':key
 report.value=undefined
 error.value=''
 if(!selected.value)return
 try{
  const data=await props.api('classes/'+a.id+'/insights?days=0&student='+a.student)
  if(selected.value===key)report.value=data
 }catch(e){if(selected.value===key)error.value=(e as Error).message}
}
</script>
<template>
<section>
<h3>原班学习记录</h3>
<div v-for="a in archives" :key="a.id+a.student">
<button @click="show(a)" :aria-expanded="selected===a.id+a.student">{{a.name}} · {{a.learner}}</button>
<template v-if="selected===a.id+a.student">
<article v-if="report">
<strong>已提交 {{report.submitted}} / {{report.assigned}} · 仅显示已公布得分率</strong>
<p v-for="item in report.trend">{{item.opens}}　{{item.title}} · {{item.average===null?'暂无成绩':item.average+'%'}}</p>
<p>{{report.tip}}</p>
</article>
<p v-else role="status">{{error||'正在读取记录…'}}</p>
</template>
</div>
</section>
</template>
