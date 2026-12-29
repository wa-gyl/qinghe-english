// Microphone data stays in the worklet until a single utterance ends.
class Utterance extends AudioWorkletProcessor {
  samples = new Int16Array(sampleRate * 20)
  count = 0
  lastVoice = 0
  process(inputs) {
    const block = inputs[0]?.[0]
    if (!block) return true
    let power = 0
    for (const x of block) {
      power += x*x
      this.samples[this.count++] = Math.max(-1, Math.min(1,x))*32767
    }
    if (power/block.length > 0.00016) this.lastVoice = this.count
    if (!this.lastVoice && this.count >= sampleRate*8) {
      this.port.postMessage(null)
      return false
    }
    if (this.count >= this.samples.length || (this.lastVoice && this.count-this.lastVoice > sampleRate*1.1)) {
      const pcm = this.samples.slice(0,this.count)
      this.port.postMessage(pcm.buffer,[pcm.buffer])
      return false
    }
    return true
  }
}
registerProcessor('qinghe-utterance',Utterance)
