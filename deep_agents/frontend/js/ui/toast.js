import { logger } from "../core/log.js";
import { byId } from "./dom.js";

const log = logger("toast");

/** Avviso temporaneo. Riceve il nodo e la durata in millisecondi. */
export class Toast {
  constructor(node = byId("toast"), duration = 4000) {
    this.node = node;
    this.duration = duration;
    this.timer = null;
  }

  show(message) {
    try {
      if (!message) return;
      this.node.textContent = message;
      this.node.hidden = false;
      clearTimeout(this.timer);
      this.timer = setTimeout(() => { this.node.hidden = true; }, this.duration);
    } catch (error) {
      log.error("avviso non mostrato", message, error);
    }
  }
}
