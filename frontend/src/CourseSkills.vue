<script setup lang="ts">
import {computed,watch} from 'vue'
export type Option={id:string,name:string,group:string}
const props=defineProps<{options:Option[]}>()
const selected=defineModel<string[]>({required:true})
const groups=computed(()=>['课程','专项'].map(name=>({name,choices:props.options.filter(s=>s.group===name)})).filter(g=>g.choices.length))
watch(()=>props.options,()=>{selected.value=selected.value.filter(id=>props.options.some(s=>s.id===id))})
function choose(group:string,id:string){
 const next=selected.value.filter(key=>props.options.some(s=>s.id===key&&s.group!==group))
 if(id)next.push(id)
 selected.value=next
}
</script>
<template>
<div v-if="groups.length" class="courses">
 <label v-for="g in groups" :key="g.name">本次{{g.name}}
  <select :value="g.choices.find(s=>selected.includes(s.id))?.id||''" @change="choose(g.name,($event.target as HTMLSelectElement).value)">
   <option value="">不指定</option>
   <option v-for="s in g.choices" :key="s.id" :value="s.id">{{s.name}}</option>
  </select>
 </label>
</div>
</template>
<style scoped>
.courses{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(195px,100%),1fr));gap:10px;margin:12px 0}
label{display:block;min-width:0;color:#365862;font-size:14px}
select{width:100%;margin-top:6px;padding:11px;border:1px solid #c8dcd6;border-radius:9px;background:white;font:inherit}
</style>
