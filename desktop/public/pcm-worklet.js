/* Low-latency 16 kHz PCM capture worklet for Holi v4.0.0 (~32 ms frames vs 85 ms+ ScriptProcessor) */
class HoliPcmCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._buffer = [];
    this._targetSamples = 512; // ~32 ms @ 16 kHz for minimal voice latency
    this._ratio = sampleRate / 16000;
    this._phase = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) return true;
    const chan = input[0];

    // Linear-step downsampling to 16 kHz mono float32
    let idx = this._phase;
    while (idx < chan.length) {
      this._buffer.push(chan[Math.floor(idx)]);
      idx += this._ratio;
    }
    this._phase = idx - chan.length;

    while (this._buffer.length >= this._targetSamples) {
      const chunk = this._buffer.splice(0, this._targetSamples);
      const pcm = new Int16Array(this._targetSamples);
      let sq = 0;
      for (let i = 0; i < this._targetSamples; i++) {
        const s = Math.max(-1, Math.min(1, chunk[i]));
        sq += s * s;
        pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      const rms = Math.min(1, Math.sqrt(sq / this._targetSamples) * 5.2);
      this.port.postMessage({ pcm: pcm.buffer, rms }, [pcm.buffer]);
    }
    return true;
  }
}

registerProcessor("holi-pcm-capture", HoliPcmCaptureProcessor);
