function words(text:string){
 return text.toLowerCase().replaceAll('’',"'").match(/[a-z]+(?:'[a-z]+)*/g)??[]
}

// Word error rate counts omitted, substituted and additional words in order.
export function matchReading(target:string,heard:string){
 const ref=words(target),actual=words(heard)
 if(!ref.length||!actual.length)return null
 let row=Array.from({length:actual.length+1},(_,i)=>i)
 ref.forEach((word,i)=>{
  const next=[i+1]
  actual.forEach((token,j)=>{
   next.push(Math.min(next[j]+1,row[j+1]+1,row[j]+Number(token!==word)))
  })
  row=next
 })
 return Math.max(0,Math.round(100*(1-row[actual.length]/ref.length)))
}
