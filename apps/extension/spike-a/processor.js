// Linear resampling from the actual AudioContext rate, with phase preserved across blocks.
class CaptureProcessor extends AudioWorkletProcessor {
  constructor() { super(); this.samples = []; this.position = 0; this.frame = []; }
  process(inputs) {
    const channels = inputs[0];
    if (!channels || !channels.length || !channels[0].length) return true;
    for (let i = 0; i < channels[0].length; i++) {
      let sum = 0; for (const channel of channels) sum += channel[i] || 0;
      this.samples.push(sum / channels.length);
    }
    const step = sampleRate / 16000;
    while (this.position + 1 < this.samples.length) {
      const i = Math.floor(this.position), f = this.position - i;
      this.frame.push(this.samples[i] * (1 - f) + this.samples[i + 1] * f);
      this.position += step;
      if (this.frame.length === 320) {
        const pcm = new Int16Array(320);
        for (let j = 0; j < 320; j++) pcm[j] = Math.round(Math.max(-1, Math.min(1, this.frame[j])) * 32767);
        this.port.postMessage(pcm.buffer, [pcm.buffer]); this.frame = [];
      }
    }
    const consumed = Math.floor(this.position);
    this.samples.splice(0, consumed); this.position -= consumed;
    return true;
  }
}
registerProcessor('capture-processor', CaptureProcessor);
