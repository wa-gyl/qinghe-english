<script setup lang="ts">
import {computed,onBeforeUnmount,ref} from 'vue'
import {Sparkles,Volume2} from 'lucide-vue-next'
type Item={stem:string,options:string[],audio:string|null}
type SetData={approach?:string,id:string,focus:string,source:string,items:Item[]}
const props=defineProps<{assigned?:string,base:string,topic:string,days:number,api:(path:string,body?:object)=>Promise<any>}>()
const emit=defineEmits<{finished:[],closed:[]}>()
const drill=ref<SetData>(),choices=ref<number[]>([]),scores=ref<boolean[]>(),busy=ref(false),error=ref('')
const count=computed(()=>scores.value?.filter(Boolean).length??0)
async function act(submit=false,generate=false){
 if(busy.value)return
 busy.value=true;error.value=''
 try{
  const url=props.base+'/practice/'
  if(submit&&drill.value){
   const result=await props.api(url+drill.value.id+'/submit',{answers:choices.value})
   scores.value=result.scores
   emit('finished')
  }else{
   drill.value=await props.api(props.assigned?props.base+'/assigned/'+props.assigned:url+props.topic+'?days='+props.days+(generate?'&generate=true':''),{})
   choices.value=[-1,-1,-1];scores.value=undefined
  }
 }catch(e){error.value=(e as Error).message}
 finally{busy.value=false}
}
function closeSet(){
 if(props.assigned&&scores.value)emit('closed')
 drill.value=undefined;error.value=''
}
let playing=false
function listen(text:string){
 if(!window.speechSynthesis){error.value='当前浏览器不支持朗读';return}
 const line=new SpeechSynthesisUtterance(text)
 line.lang='en-US';line.rate=.85
 line.onerror=()=>{playing=false;error.value='请检查设备英文声线'}
 line.onend=()=>playing=false
 if(!playing){playing=true;speechSynthesis.speak(line)}
}
onBeforeUnmount(()=>{if(playing)speechSynthesis.cancel()})
</script>
<template>
<div class="drill">
 <button v-if="!drill" :disabled="busy" class="launch" @click="act()"><Sparkles/>{{busy?'准备中…':'专项练习 · 3 题'}}</button>
 <button v-if="!drill&&!assigned" :disabled="busy" class="fresh" @click="act(false,true)">AI 出新题</button>
 <template v-if="drill">
  <div class="head"><b>{{drill.focus}}{{['听力','阅读','写作','语法','口语','词汇'].includes(drill.focus)?'基础练习':''}}</b>
   <small>{{drill.source}}{{drill.approach?' · '+drill.approach:''}}</small><button :disabled="busy" @click="closeSet">收起</button></div>
  <fieldset v-for="(item,i) in drill.items" :key="i" :disabled="busy||!!scores">
   <legend>{{i+1}}. {{item.stem}}</legend>
   <button v-if="item.audio" @click="listen(item.audio)"><Volume2/>听句子</button>
   <label v-for="(v,j) in item.options" :key="j"><input type="radio" v-model="choices[i]" :name="drill.id+i" :value="j">{{v}}</label>
   <b v-if="scores" :class="{again:!scores[i]}">{{scores[i]?'已通过':'再想一想'}}</b>
  </fieldset>
  <div v-if="scores" role="status">答对 {{count}} / 3 · {{assigned?'专项练习已完成':count===3?'下次换题巩固':'先回顾未通过的题目'}}，不计入正式成绩。</div>
  <button v-if="!assigned||!scores" class="launch" :disabled="busy||(!scores&&choices.includes(-1))" @click="act(!scores,drill.source==='AI 出题')">{{busy?'处理中…':scores?'再练一组':'提交练习'}}</button>
 </template>
 <p role="alert" v-if="error">{{error}}</p>
</div>
</template>
<style scoped>
.drill{min-width:0;margin-top:10px;color:var(--ink);text-align:left}
.head{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
.head button{margin-left:auto}
.drill .fresh{margin:6px 0 0 6px;color:var(--brand);border:1px solid var(--edge);background:white;min-height:44px}
.drill .launch{background:var(--brand);color:white;margin-top:6px;min-height:44px}
fieldset{min-width:0;margin:12px 0;padding:10px;background:white;border:1px solid var(--edge);border-radius:14px}
legend{font-weight:650;line-height:1.6;max-width:100%;overflow-wrap:anywhere}
label{display:flex;align-items:center;gap:10px;min-height:44px;cursor:pointer}
label input{width:18px;height:18px;flex:none;margin:0}
.drill b{color:var(--brand)}.drill .again,[role=alert]{color:#984619}
</style>
