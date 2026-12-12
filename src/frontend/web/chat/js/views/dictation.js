import { logger } from "../core/log.js";
import { PauseDetector } from "./pause_detector.js";

const log = logger("dictation");
const MAX_RECORDING_MS = 120000;
const LABELS = {
  idle: "Dictate (audio is sent to OpenAI to be transcribed)",
  starting: "Waiting for the microphone…",
  recording: "Stop recording",
  transcribing: "Transcribing…",
};

/**
 * Ditado: grava o microfone e, a cada pausa, acrescenta ao input a frase transcrita. Recebe o botão, o aviso
 * de andamento (`status`), o input, `transcribe(blob)`, `onText`, `onNotice` e, para testes, o microfone
 * (`media`), o gravador (`Recorder`) e o detector de pausas (`Detector`).
 */
export class Dictation {
  constructor({
    button, status, input, transcribe, onText, onNotice,
    media = globalThis.navigator?.mediaDevices, Recorder = globalThis.MediaRecorder, Detector = PauseDetector,
  }) {
    Object.assign(this, { button, status, input, transcribe, onText, onNotice, media, Recorder, Detector });
    this.take = 0;
    this.pending = 0;
    this.recorder = null;
    this.detector = null;
    this.stream = null;
    this.timer = null;
    this.button.hidden = !(this.media?.getUserMedia && this.Recorder);
    this.button.addEventListener("click", () => this.toggle());
    this.setState("idle");
  }

  toggle() {
    if (this.state === "idle") this.start();
    else if (this.state === "recording") this.stop();
  }

  async start() {
    const take = ++this.take;
    this.setState("starting");
    let stream = null;
    try {
      stream = await this.media.getUserMedia({ audio: true });
      if (take !== this.take) return this.release(stream);
      Object.assign(this, { stream, sent: 0, pending: 0, wrote: false, queue: Promise.resolve() });
      this.record(take);
      this.detector = new this.Detector(stream, {
        onPause: (heard) => this.cut(take, heard),
        onLevel: (volume) => this.showLevel(volume),
      });
      this.detector.start();
      this.timer = setTimeout(() => this.stop(), MAX_RECORDING_MS);
      this.setState("recording");
    } catch (error) {
      log.error("registrazione non avviata", error);
      this.release(stream);
      if (take !== this.take) return;
      this.cancel();
      this.onNotice(this.explain(error));
    }
  }

  /** Abre o gravador de um trecho: cada um vira um arquivo de áudio completo. */
  record(take) {
    const chunks = [];
    const recorder = new this.Recorder(this.stream);
    const stream = this.stream;
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = () => {
      if (recorder.last) this.release(stream);
      if (take !== this.take) return;
      const blob = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type });
      if (recorder.send && blob.size) this.enqueue(take, blob);
      if (recorder.last) this.queue.then(() => this.finish(take));
    };
    recorder.start();
    this.recorder = recorder;
  }

  /** Fim de uma frase: o próximo trecho começa antes de o anterior fechar; silêncio não é enviado. */
  cut(take, heard) {
    try {
      if (take !== this.take || this.state !== "recording") return;
      const previous = this.recorder;
      previous.send = heard;
      this.record(take);
      previous.stop();
    } catch (error) {
      log.error("frase non separata", error);
    }
  }

  /** Transcreve em paralelo e acrescenta ao input na ordem em que as frases foram ditas. */
  enqueue(take, blob) {
    this.sent += 1;
    this.pending += 1;
    this.showStatus();
    const request = Promise.resolve().then(() => this.transcribe(blob));
    request.catch(() => {});
    this.queue = this.queue.then(async () => {
      try {
        const text = (await request).trim();
        if (take !== this.take || !text) return;
        this.append(text);
        this.wrote = true;
      } catch (error) {
        log.error("dettatura non completata", error);
        if (take !== this.take) return;
        this.cancel();
        this.onNotice(`Dictation failed: ${error.message}`);
      } finally {
        if (take === this.take) {
          this.pending -= 1;
          this.showStatus();
        }
      }
    });
  }

  finish(take) {
    if (take !== this.take) return;
    if (!this.sent) this.onNotice("Nothing was recorded.");
    else if (!this.wrote) this.onNotice("No speech was detected.");
    this.setState("idle");
  }

  stop() {
    try {
      clearTimeout(this.timer);
      if (this.recorder?.state !== "recording") return;
      this.recorder.send = !this.sent || !this.detector?.alive || this.detector.heard;
      this.recorder.last = true;
      this.detector?.stop();
      this.setState("transcribing");
      this.recorder.stop();
    } catch (error) {
      log.error("registrazione non fermata", error);
      this.cancel();
    }
  }

  /** Descarta a gravação e as transcrições em curso: nada delas chega mais ao input. */
  cancel() {
    this.take += 1;
    clearTimeout(this.timer);
    this.detector?.stop();
    try {
      if (this.recorder?.state === "recording") this.recorder.stop();
    } catch (error) {
      log.error("registrazione non fermata", error);
    }
    this.release(this.stream);
    this.recorder = this.detector = this.stream = null;
    this.pending = 0;
    this.setState("idle");
  }

  append(text) {
    const current = this.input.value;
    const gap = current && !/\s$/.test(current) ? " " : "";
    this.input.value = current + gap + text;
    this.onText();
    this.input.focus({ preventScroll: true });
    this.input.scrollTop = this.input.scrollHeight;
  }

  release(stream) {
    try {
      stream?.getTracks().forEach((track) => track.stop());
    } catch (error) {
      log.error("microfono non rilasciato", error);
    }
  }

  explain(error) {
    if (error.name === "NotAllowedError") return "Microphone access was blocked. Allow it in the browser to dictate.";
    if (error.name === "NotFoundError") return "No microphone was found.";
    return "The microphone could not be started.";
  }

  setDisabled(disabled) {
    if (disabled) this.cancel();
    this.button.disabled = disabled;
  }

  showLevel(volume) {
    this.button.style?.setProperty("--level", Math.min(1, volume * 8).toFixed(2));
  }

  showStatus() {
    const writing = this.state === "transcribing" || (this.state === "recording" && this.pending > 0);
    this.status.textContent = writing ? "Writing…" : this.state === "recording" ? "Listening…" : "";
  }

  setState(state) {
    this.state = state;
    this.button.dataset.state = state;
    this.button.title = LABELS[state];
    this.button.setAttribute("aria-label", LABELS[state]);
    this.button.setAttribute("aria-pressed", String(state === "recording"));
    this.showStatus();
  }
}
