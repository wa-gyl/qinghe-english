import {inject,provide,ref,type InjectionKey} from 'vue'

type Readiness={
 agents:Record<string,{name:string,enabled:boolean,configured:boolean,vision:boolean}>
 speech:{enabled:boolean}
}
const key:InjectionKey<(agent:string,vision?:boolean)=>string>=Symbol('aiReadiness')

export function provideReadiness(){
 const state=ref<Readiness>()
 const failed=ref(false)
 function missing(agent:string,vision=false){
  if(!state.value)return failed.value?'无法读取 AI 状态，请刷新重试或联系管理员':'正在检查 AI 状态'
  const item=state.value.agents[agent]
  const reason=agent==='speech'?(state.value.speech.enabled?'':'语音服务未启用'):
   !item?.enabled?'助手未启用':!item.configured?'模型未配置':vision&&!item.vision?'视觉模型未配置':''
  return reason?reason+'，请联系管理员在「AI 管理中心」启用并配置':''
 }
 provide(key,missing)
 return {state,failed,missing}
}

export function useReadiness(){return inject(key)!}
