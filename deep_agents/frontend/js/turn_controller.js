import { DEBUG, logger } from "./core/log.js";

const log = logger("turn-controller");
const STOP_RETRIES = 5;
const STOP_RETRY_MS = 300;
const STOP_TIMEOUT_MS = 20000;

/** Un turno alla volta: apre il flusso, passa gli eventi alla risposta e riallinea lo stato con il server. */
export class TurnController {
  constructor({ api, store, conversation, composer, toast, instructions, onSettled }) {
    Object.assign(this, { api, store, conversation, composer, toast, instructions, onSettled });
    this.abort = null;
  }

  send(text, { replaceLast = false } = {}) {
    const message = text.trim();
    if (!message) return false;
    if (this.store.busy) {
      this.toast.show("C'è una risposta in corso: attendi che finisca.");
      return false;
    }
    this.run(message, replaceLast).catch((error) => log.error("turno non completato", error));
    return true;
  }

  async run(text, replaceLast) {
    this.store.setBusy(true);
    const turn = this.conversation.startTurn(text, { replaceLast });
    this.composer.setView("chat");
    if (!replaceLast) this.composer.clear();
    this.abort = new AbortController();
    let failure = "";
    try {
      const body = { message: text, debug: DEBUG, replace_last: replaceLast, instructions: this.instructions() };
      for await (const event of this.api.chat(body, this.abort.signal)) turn.view.handle(event);
      if (turn.view.outcome === "failed") failure = turn.view.errorMessage;
      else if (!turn.view.outcome) failure = "il collegamento si è chiuso prima della fine";
    } catch (error) {
      failure = error.name === "AbortError" ? "interruzione non confermata dal server" : error.message;
      log.error("flusso interrotto", error);
    }
    this.abort = null;
    await this.settle(turn, text, replaceLast, failure);
  }

  async settle(turn, text, replaceLast, failure) {
    try {
      const outcome = failure ? "failed" : turn.view.outcome;
      if (outcome === "failed") turn.view.fail(failure, replaceLast ? null : () => this.retry(turn, text));
      await this.refresh();
      this.store.setBusy(false);
      if (outcome === "done") {
        this.conversation.markSaved(turn);
        this.onSettled({ redraw: false, files: turn.view.files });
        return;
      } else if (replaceLast) {
        this.onSettled({ redraw: true });
        this.toast.show(failure ? `Errore: ${failure}. La risposta precedente è rimasta.` : "Interrotta: la risposta precedente è rimasta.");
        return;
      } else if (outcome === "discarded") {
        this.onSettled({ redraw: true });
        this.composer.restore(text);
        return;
      }
      this.onSettled({ redraw: false });
    } catch (error) {
      log.error("chiusura del turno fallita", error);
      this.store.setBusy(false);
    }
  }

  retry(turn, text) {
    if (this.store.busy) return;
    turn.user.remove();
    turn.view.node.remove();
    this.send(text);
  }

  async refresh() {
    try {
      this.store.replace(await this.api.state());
    } catch (error) {
      log.error("stato non aggiornato", error);
    }
  }

  async stop() {
    const current = this.abort;
    if (!current) return;
    try {
      for (let attempt = 0; attempt < STOP_RETRIES && this.abort === current; attempt += 1) {
        if ((await this.api.stop()).stopped) break;
        await new Promise((resolve) => setTimeout(resolve, STOP_RETRY_MS));
      }
      setTimeout(() => { if (this.abort === current) current.abort(); }, STOP_TIMEOUT_MS);
    } catch (error) {
      log.error("interruzione fallita", error);
      this.toast.show("Non sono riuscito a fermare l'agente.");
      current.abort();
    }
  }
}
