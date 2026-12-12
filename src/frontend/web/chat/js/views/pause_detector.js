import { logger } from "../core/log.js";

const log = logger("pause-detector");
const INTERVAL_MS = 100;
const PAUSE_MS = 700;
const MAX_SEGMENT_MS = 15000;
const MIN_VOICE = 0.015;
const NOISE_FACTOR = 2.5;

/**
 * Ouve o volume de um `stream` e avisa o fim de cada frase: `onPause(heard)` depois de uma pausa ou de um
 * trecho longo demais (`heard` diz se houve voz) e `onLevel(volume)` a cada leitura.
 */
export class PauseDetector {
  constructor(stream, { onPause, onLevel, Context = globalThis.AudioContext }) {
    Object.assign(this, { stream, onPause, onLevel, Context });
    this.context = null;
    this.timer = null;
    this.floor = MIN_VOICE;
    this.reset();
  }

  get alive() {
    return this.context?.state === "running";
  }

  start() {
    try {
      this.context = new this.Context();
      this.context.resume().catch((error) => log.error("audio non ripreso", error));
      this.analyser = this.context.createAnalyser();
      this.analyser.fftSize = 1024;
      this.samples = new Float32Array(this.analyser.fftSize);
      this.context.createMediaStreamSource(this.stream).connect(this.analyser);
      this.timer = setInterval(() => this.read(), INTERVAL_MS);
    } catch (error) {
      log.error("pause non rilevabili: il testo arriva solo alla fine", error);
      this.stop();
    }
  }

  read() {
    try {
      if (!this.alive) return;
      this.analyser.getFloatTimeDomainData(this.samples);
      const volume = Math.sqrt(this.samples.reduce((sum, value) => sum + value * value, 0) / this.samples.length);
      this.feed(volume);
    } catch (error) {
      log.error("volume non letto", error);
    }
  }

  /** Recebe o volume de um intervalo e decide se a frase acabou. */
  feed(volume) {
    this.floor = Math.min(this.floor * 1.01, Math.max(volume, 0.002));
    const voiced = volume > Math.max(MIN_VOICE, this.floor * NOISE_FACTOR);
    this.elapsed += INTERVAL_MS;
    this.quiet = voiced ? 0 : this.quiet + INTERVAL_MS;
    this.heard ||= voiced;
    this.onLevel(volume);
    if ((this.heard && this.quiet >= PAUSE_MS) || this.elapsed >= MAX_SEGMENT_MS) {
      const heard = this.heard;
      this.reset();
      this.onPause(heard);
    }
  }

  reset() {
    this.heard = false;
    this.quiet = 0;
    this.elapsed = 0;
  }

  stop() {
    try {
      clearInterval(this.timer);
      this.context?.close().catch((error) => log.error("audio non chiuso", error));
      this.context = null;
    } catch (error) {
      log.error("rilevatore non fermato", error);
    }
  }
}
