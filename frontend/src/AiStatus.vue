<script setup lang="ts">
import {ref,onMounted} from 'vue'
const props=defineProps<{api:(path:string,body?:object)=>Promise<any>}>()
const config=ref<{ready:boolean,tutor:boolean,vision:boolean,missing:string[]}>()
const msg=ref(''),busy=ref(false)
async function check(test=false){
 busy.value=true;msg.value=''
 try{
  config.value=await props.api('admin/ai')
  if(test&&config.value?.ready){
   await props.api('admin/ai/test',{})
   msg.value='文本模型已返回有效测试结果'
  }
 }catch(e){msg.value=(e as Error).message}
 finally{busy.value=false}
}
onMounted(()=>check())
</script>
<template>
<section class="ai">
 <details><summary>AI 服务 · {{config?.ready?'已配置，点击检查':config?'使用本地功能':'查看状态'}}</summary>
 <template v-if="config">
  <p v-if="!config.ready">试卷使用本地解析，作业由教师批改，学习建议来自统计。{{config.missing.length?'缺少 '+config.missing.join('、'):'请检查 HTTPS 服务地址。'}}</p>
  <p v-else>试卷整理、讲稿、批改和练习计划共用文本模型。照片批改{{config.vision?'已指定视觉模型':'沿用默认模型，需支持图片'}}。</p>
  <p>学生问答 · {{config.tutor?'AI 选择预设提示':'本地提示'}}。跟读评测在学生设备上进行。</p>
  <small>请在服务器环境变量或 Codespaces Secrets 中配置，重启后生效。测试只发送固定文本，可能产生模型费用。</small>
  <button :disabled="busy" @click="check(config.ready)">{{busy?'检查中…':config.ready?'测试文本模型':'刷新配置状态'}}</button>
 </template>
 </details>
 <p v-if="msg" role="status">{{msg}}</p>
</section>
</template>
<style scoped>
.ai{margin:14px 0;padding:16px;overflow-wrap:anywhere}
summary{cursor:pointer;font-weight:600;color:#006953}
button{background:#e1f6ed;margin-top:12px}
</style>
