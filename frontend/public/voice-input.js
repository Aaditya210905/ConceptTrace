// AssemblyAI accepts PCM16 buffers. Send one tenth of a second at a time.
class VoiceInput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Int16Array(1600);
    this.offset = 0;
  }
  process(inputs) {
    for (const sample of inputs[0]?.[0] || []) {
      this.buffer[this.offset++] = Math.max(
        -32768,
        Math.min(32767, sample * 32768),
      );
      if (this.offset === this.buffer.length) {
        this.port.postMessage(this.buffer.buffer);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor("voice-input", VoiceInput);
