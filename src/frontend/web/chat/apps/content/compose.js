import { LENGTHS, platformById, toneById } from "./state.js";

/**
 * Escreve os textos de mentira: dado o briefing, o canal e uma "versão" (semente + tom + tamanho…), devolve sempre o mesmo texto.
 * É função pura: nada é guardado além das sementes, o texto é refeito a cada desenho. Com um modelo real, o texto viria pronto do backend.
 */

export const hashOf = (text) => {
  let hash = 2166136261;
  for (const char of text) hash = Math.imul(hash ^ char.charCodeAt(0), 16777619);
  return hash >>> 0;
};

export const rngOf = (seed) => {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const cap = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** Corta em fim de palavra, com reticências. */
export function clip(text, max) {
  if (text.length <= max) return text;
  const cut = text.slice(0, max - 1);
  const space = cut.lastIndexOf(" ");
  return `${(space > max * 0.5 ? cut.slice(0, space) : cut).replace(/[\s,;:.-]+$/, "")}…`;
}

const ASK = /^(?:please\s+|por favor\s+)?(?:write|create|make|generate|draft|compose|craft|escreva|crie|fa[cç]a|gere|monte|escribe|crea|haz|genera)\b[^.]*?\b(?:about|on|announcing|promoting|introducing|explaining|celebrating|sobre|anunciando|divulgando|promovendo|apresentando|acerca de)\s+/i;

/** O assunto do briefing: tira o "escreva um post sobre…" do começo, se houver. */
export function topicOf(brief) {
  const text = brief.trim().replace(ASK, "").replace(/[\s.!?]+$/, "") || brief.trim();
  return clip(text, 90).replace(/…$/, "");
}

const COMMON_LEAD = /^(?:our|the|a|an|my|your|this|that|these|those|how|why|what|new|we|nosso|nossa|nossos|nossas|o|os|as|um|uma|meu|minha|el|la|los|las|un|una|nuestro|nuestra|mi)(?=[\s'’])/i;

/** Põe a inicial em minúscula quando o assunto entra no meio da frase ("Our new app" → "our new app"); nomes próprios ficam como estão. */
const lowerLead = (text) => (COMMON_LEAD.test(text) ? text.charAt(0).toLowerCase() + text.slice(1) : text);

const shuffle = (list, random) => {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
};

const EN = {
  hooks: {
    friendly: ["Let's talk about {t}.", "Ever wondered how {t} could make your week easier?"],
    professional: ["{T}: what you need to know.", "Why {t} deserves your attention right now."],
    playful: ["Plot twist: {t} is way more fun than it sounds.", "Okay, real talk: have you met {t} yet?"],
    bold: ["Stop scrolling. {T} changes the game.", "{T} is not a trend. It's the new standard."],
    inspiring: ["Every big change starts small. Today, it's {t}.", "Imagine what happens when you commit to {t}."],
    informative: ["A quick guide to {t}.", "Three things worth knowing about {t}."],
  },
  general: ["{T}, in one minute.", "Here's what we've learned about {t}.", "{T}: the short version."],
  points: [
    "It keeps things simple: no jargon, just what matters about {t}.",
    "It saves time, so you can focus on the work only you can do.",
    "It's built around real needs, not assumptions.",
    "It's easy to start today, with no big commitment.",
    "It grows with you, whether you're just beginning or already ahead.",
    "It turns a good idea into something people can actually use.",
    "It makes the next step obvious.",
    "It puts the team and the audience on the same page.",
  ],
  context: "Behind {t} there is a simple idea: make it easy for people to get value from the very first minute.",
  closer: "That's the whole idea, and it starts today.",
  ctas: {
    friendly: "Tell us what you think in the comments.", professional: "Read more and share your thoughts below.", playful: "Tag someone who needs to see this!",
    bold: "Get started today. No excuses.", inspiring: "Take the first step today.", informative: "Save this post for later and share it with your team.",
  },
  audience: (who) => `Made for ${who}.`,
  fact: (name, text) => `From “${name}”: ${text}`,
  source: "Source", sources: "Sources", notes: "your notes",
  labels: { subject: "Subject", preview: "Preview text", headline: "Headline", description: "Description", button: "Button", hook: "Hook", scene: "Scene", cta: "Call to action", caption: "Caption", greeting: "Hi there,", signoff: "Talk soon,", inThis: "In this article", sec: "s" },
  titles: ["{T}: a practical guide", "Everything you need to know about {t}", "{T}, explained simply"],
  buttons: ["Learn more", "Get started", "See how it works"],
  passages: [
    "readers value clear, practical guidance over theory.",
    "the main goal is to make the first step easy and the benefits visible.",
    "feedback from real users keeps pointing to simplicity and speed.",
    "the numbers show steady progress when the basics are done well.",
    "small, consistent actions beat one-off big pushes.",
    "people trust brands that explain things plainly.",
  ],
};

const PT = {
  hooks: {
    friendly: ["Vamos conversar sobre {t}.", "Já pensou em como {t} pode facilitar a sua semana?"],
    professional: ["{T}: o que você precisa saber.", "Por que {t} merece a sua atenção agora."],
    playful: ["Plot twist: {t} é muito mais divertido do que parece.", "Papo reto: você já conhece {t}?"],
    bold: ["Pare de rolar. {T} muda o jogo.", "{T} não é moda. É o novo padrão."],
    inspiring: ["Toda grande mudança começa pequena. Hoje, ela se chama {t}.", "Imagine o que acontece quando você se compromete com {t}."],
    informative: ["Um guia rápido sobre {t}.", "Três coisas que vale a pena saber sobre {t}."],
  },
  general: ["{T}, em um minuto.", "O que aprendemos sobre {t}.", "{T}: a versão curta."],
  points: [
    "Descomplica: sem jargão, só o que importa sobre {t}.",
    "Poupa tempo, para você focar no que só você faz.",
    "Nasce de necessidades reais, não de suposições.",
    "É fácil começar hoje, sem grande compromisso.",
    "Cresce com você, seja no começo ou já no próximo nível.",
    "Transforma uma boa ideia em algo que as pessoas realmente usam.",
    "Deixa o próximo passo óbvio.",
    "Coloca equipe e público na mesma página.",
  ],
  context: "Por trás de {t} existe uma ideia simples: facilitar para as pessoas terem valor desde o primeiro minuto.",
  closer: "Essa é a ideia, e ela começa hoje.",
  ctas: {
    friendly: "Conta pra gente o que você acha nos comentários.", professional: "Saiba mais e compartilhe a sua opinião abaixo.", playful: "Marque quem precisa ver isso!",
    bold: "Comece hoje. Sem desculpas.", inspiring: "Dê o primeiro passo hoje.", informative: "Salve este post e compartilhe com o seu time.",
  },
  audience: (who) => `Feito para ${who}.`,
  fact: (name, text) => `Do material “${name}”: ${text}`,
  source: "Fonte", sources: "Fontes", notes: "suas anotações",
  labels: { subject: "Assunto", preview: "Texto de prévia", headline: "Título", description: "Descrição", button: "Botão", hook: "Gancho", scene: "Cena", cta: "Chamada para ação", caption: "Legenda", greeting: "Olá,", signoff: "Até logo,", inThis: "Neste artigo", sec: "s" },
  titles: ["{T}: um guia prático", "Tudo o que você precisa saber sobre {t}", "{T}, sem complicação"],
  buttons: ["Saiba mais", "Começar agora", "Veja como funciona"],
  passages: [
    "os leitores valorizam orientação clara e prática mais do que teoria.",
    "o objetivo principal é facilitar o primeiro passo e mostrar os benefícios.",
    "o retorno de usuários reais aponta sempre para simplicidade e rapidez.",
    "os números mostram progresso constante quando o básico é bem feito.",
    "ações pequenas e constantes vencem grandes esforços isolados.",
    "as pessoas confiam em marcas que explicam as coisas com clareza.",
  ],
};

const ES = {
  hooks: {
    friendly: ["Hablemos de {t}.", "¿Alguna vez pensaste cómo {t} puede facilitar tu semana?"],
    professional: ["{T}: lo que necesitas saber.", "Por qué {t} merece tu atención ahora."],
    playful: ["Giro de guion: {t} es mucho más divertido de lo que parece.", "Hablando en serio: ¿ya conoces {t}?"],
    bold: ["Deja de hacer scroll. {T} cambia el juego.", "{T} no es una moda. Es el nuevo estándar."],
    inspiring: ["Todo gran cambio empieza pequeño. Hoy se llama {t}.", "Imagina lo que pasa cuando te comprometes con {t}."],
    informative: ["Una guía rápida sobre {t}.", "Tres cosas que vale la pena saber sobre {t}."],
  },
  general: ["{T}, en un minuto.", "Esto es lo que aprendimos sobre {t}.", "{T}: la versión corta."],
  points: [
    "Lo simplifica: sin jerga, solo lo que importa sobre {t}.",
    "Ahorra tiempo, para que te enfoques en lo que solo tú haces.",
    "Nace de necesidades reales, no de suposiciones.",
    "Es fácil empezar hoy, sin grandes compromisos.",
    "Crece contigo, ya estés empezando o un paso adelante.",
    "Convierte una buena idea en algo que la gente realmente usa.",
    "Hace obvio el siguiente paso.",
    "Pone al equipo y a la audiencia en la misma página.",
  ],
  context: "Detrás de {t} hay una idea simple: que las personas obtengan valor desde el primer minuto.",
  closer: "Esa es la idea, y empieza hoy.",
  ctas: {
    friendly: "Cuéntanos qué piensas en los comentarios.", professional: "Descubre más y comparte tu opinión abajo.", playful: "¡Etiqueta a quien necesita ver esto!",
    bold: "Empieza hoy. Sin excusas.", inspiring: "Da el primer paso hoy.", informative: "Guarda este post y compártelo con tu equipo.",
  },
  audience: (who) => `Hecho para ${who}.`,
  fact: (name, text) => `Del material “${name}”: ${text}`,
  source: "Fuente", sources: "Fuentes", notes: "tus notas",
  labels: { subject: "Asunto", preview: "Texto de vista previa", headline: "Titular", description: "Descripción", button: "Botón", hook: "Gancho", scene: "Escena", cta: "Llamada a la acción", caption: "Pie de foto", greeting: "Hola,", signoff: "Hasta pronto,", inThis: "En este artículo", sec: "s" },
  titles: ["{T}: una guía práctica", "Todo lo que necesitas saber sobre {t}", "{T}, explicado sin complicaciones"],
  buttons: ["Saber más", "Empezar ahora", "Ver cómo funciona"],
  passages: [
    "los lectores valoran la orientación clara y práctica más que la teoría.",
    "el objetivo principal es facilitar el primer paso y mostrar los beneficios.",
    "los comentarios de usuarios reales apuntan siempre a la sencillez y la rapidez.",
    "los números muestran un progreso constante cuando se hace bien lo básico.",
    "las acciones pequeñas y constantes superan a los grandes esfuerzos aislados.",
    "la gente confía en las marcas que explican las cosas con claridad.",
  ],
};

const PACKS = { en: EN, pt: PT, es: ES };
export const PASSAGE_COUNT = EN.passages.length;

const EMOJI = {
  friendly: ["😊", "✨", "💬", "🙌"], professional: ["📌", "📈", "✅"], playful: ["🎉", "😄", "🚀", "👀"],
  bold: ["🔥", "⚡", "💥"], inspiring: ["🌱", "✨", "🌟"], informative: ["💡", "📊", "🔎"],
};

const GENERIC_TAGS = {
  friendly: ["#community", "#goodvibes"], professional: ["#business", "#growth"], playful: ["#funtimes", "#letsgo"],
  bold: ["#gamechanger", "#nextlevel"], inspiring: ["#inspiration", "#mindset"], informative: ["#tips", "#learning"],
};
const EXTRA_TAGS = ["#contentcreator", "#socialmedia", "#marketing"];
const STOP = new Set(["about", "with", "that", "this", "your", "from", "para", "sobre", "como", "com", "uma", "uns", "pelo", "pela", "que", "los", "las", "del", "una", "por", "con", "the", "and", "for", "our", "nosso", "nossa", "nuestro", "nuestra", "have", "will"]);

const plain = (text) => text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9\s]/g, " ");

/** Texto da passagem de um trecho "encontrado" numa fonte (simulado), no idioma pedido. */
export const passageOf = (source, language = "en") => source.snippet ?? (PACKS[language] ?? EN).passages[(source.pi ?? 0) % PASSAGE_COUNT];

function hashtagsFor(topic, platform, config, spec) {
  if (!config.hashtags || !platform.tags) return [];
  const unique = [...new Set(plain(topic).split(/\s+/).filter((word) => word.length >= 5 && !STOP.has(word)))];
  const longest = [...unique].sort((a, b) => b.length - a.length).slice(0, 3);
  const words = unique.filter((word) => longest.includes(word));
  return [...words.map((word) => `#${word}`), ...(GENERIC_TAGS[spec.tone] ?? []), ...EXTRA_TAGS].filter((tag, index, all) => all.indexOf(tag) === index).slice(0, platform.tags);
}

const blocks = (list) => list.filter(Boolean).join("\n\n");

/** Tamanho que vale para o contador: no X, o maior post da thread; nos anúncios, título + descrição. */
export const measure = (platformId, parts) => (platformId === "x" ? Math.max(...parts.map((part) => part.length)) : parts.join("\n\n").length);

/**
 * `batch` = `{ brief, config, sources }`, `spec` = `{ seed, tone, length, shift, emoji, cta, language, manual? }`.
 * Devolve `{ text, parts, size, over, angle }`.
 */
export function compose(batch, platformId, spec) {
  const platform = platformById(platformId);
  if (spec.manual != null) {
    const size = measure(platformId, [spec.manual]);
    return { text: spec.manual, parts: [spec.manual], size, over: size > platform.limit, angle: "Edited by you" };
  }
  const P = PACKS[spec.language] ?? EN;
  const config = batch.config;
  const random = rngOf(spec.seed ^ hashOf(platformId));
  const topic = topicOf(batch.brief);
  const inline = lowerLead(topic);
  const fill = (line) => line.replaceAll("{t}", inline).replaceAll("{T}", cap(topic));
  const avoid = (config.avoid ?? "").split(",").map((word) => word.trim().toLowerCase()).filter(Boolean);
  const clean = (list) => {
    const kept = list.filter((line) => !avoid.some((word) => line.toLowerCase().includes(word)));
    return kept.length ? kept : list;
  };

  const pool = clean([...P.hooks[spec.tone], ...P.general]);
  const span = Math.max(2, Math.round(pool.length * (0.4 + 0.6 * (config.creativity ?? 0.6))));
  const hook = fill(pool[Math.floor(random() * Math.min(span, pool.length))]);

  const strict = config.grounding === "strict" && batch.sources.length > 0;
  const count = clamp(LENGTHS[spec.length].points + (spec.shift ?? 0), 0, 7);
  const points = shuffle(clean(P.points), random).slice(0, strict ? Math.min(count, 2) : count).map(fill);
  const nameOf = (source) => source.name.replace(/\.[a-z0-9]{2,4}$/i, "");
  const facts = batch.sources.slice(0, strict ? 3 : 1).map((source) => (source.kind === "note" ? passageOf(source) : P.fact(nameOf(source), passageOf(source, spec.language))));
  const cta = spec.cta ? (config.ctaText?.trim() || P.ctas[spec.tone]) : "";
  const who = config.audience?.trim() ? P.audience(config.audience.trim()) : "";
  const names = [...new Set(batch.sources.map((source) => (source.kind === "note" ? P.notes : nameOf(source))))];
  const cite = config.cite && names.length ? `${P.sources}: ${names.join(", ")}` : "";
  const tags = hashtagsFor(topic, platform, config, spec);
  const marks = EMOJI[spec.tone];
  const mark = () => (spec.emoji ? marks[Math.floor(random() * marks.length)] : "");
  const withMark = (line) => (spec.emoji ? `${line} ${mark()}` : line);
  const L = P.labels;

  let parts;
  if (platformId === "instagram") {
    const bullets = points.map((point, i) => `${spec.emoji ? marks[i % marks.length] : "•"} ${point}`).join("\n");
    parts = [blocks([withMark(hook), who, bullets, facts.join("\n"), count >= 4 ? P.closer : "", withMark(cta), cite, tags.join(" ")])];
  } else if (platformId === "linkedin") {
    parts = [blocks([withMark(hook), who, points.map((point) => `→ ${point}`).join("\n"), facts.join("\n"), count >= 4 ? P.closer : "", cta, cite, tags.join(" ")])];
  } else if (platformId === "x") {
    const items = [...points, ...facts];
    if (items.length < 2) {
      parts = [clip([hook, items[0], cta, tags.join(" ")].filter(Boolean).join(" "), 280)];
    } else {
      const total = items.length + 2;
      parts = [
        clip(`1/${total} ${hook}${spec.emoji ? " 🧵" : ""}`, 280),
        ...items.map((item, i) => clip(`${i + 2}/${total} ${item}`, 280)),
        clip(`${total}/${total} ${[cta, cite, tags.join(" ")].filter(Boolean).join(" ")}`, 280),
      ];
    }
  } else if (platformId === "facebook") {
    parts = [blocks([withMark(hook), who, points.join(" "), facts.join("\n"), count >= 3 ? P.closer : "", cta, cite, tags.join(" ")])];
  } else if (platformId === "reels") {
    const scenes = [...points.slice(0, 4), ...facts].map((item, i) => `${L.scene} ${i + 1} (${3 + i * 5}–${8 + i * 5}${L.sec}): ${item}`);
    const end = 3 + scenes.length * 5;
    parts = [blocks([
      `${L.hook} (0–3${L.sec}): ${withMark(hook)}`, scenes.join("\n"), cta && `${L.cta} (${end}–${end + 3}${L.sec}): ${cta}`,
      `${L.caption}: ${hook}${tags.length ? `\n${tags.join(" ")}` : ""}`,
    ])];
  } else if (platformId === "blog") {
    const intro = [fill(P.context), ...points.slice(0, 2)].join(" ");
    const list = points.length ? `**${L.inThis}**\n${points.map((point) => `- ${point}`).join("\n")}` : "";
    parts = [blocks([`# ${fill(P.titles[Math.floor(random() * P.titles.length)])}`, intro, who, list, facts.join("\n"), cta, cite])];
  } else if (platformId === "email") {
    const subject = clip(hook.replace(/[.!?]+$/, ""), 60);
    const preview = clip(points[0] ?? fill(P.context), 90);
    const list = points.map((point) => `- ${point}`).join("\n");
    parts = [blocks([
      `${L.subject}: ${subject}\n${L.preview}: ${preview}\n---`, L.greeting, hook, who, count >= 3 ? fill(P.context) : "", list, facts.join("\n"),
      cta && `→ ${P.buttons[Math.floor(random() * P.buttons.length)]}\n${cta}`, cite, L.signoff,
    ])];
  } else {
    const headline = clip(cap(topic), 30);
    const description = clip(points[0] ?? fill(P.context), 90);
    const button = cta ? `\n${L.button}: ${P.buttons[Math.floor(random() * P.buttons.length)]}` : "";
    parts = [`${L.headline}: ${headline}\n${L.description}: ${description}${button}`];
    const size = headline.length + description.length;
    return { text: parts[0], parts, size, over: size > platform.limit, angle: angleOf(spec, count, facts.length) };
  }

  const size = measure(platformId, parts);
  return { text: parts.join("\n\n"), parts, size, over: size > platform.limit, angle: angleOf(spec, count, facts.length) };
}

function angleOf(spec, count, facts) {
  const pieces = [`${toneById(spec.tone).name} voice`, count === 0 ? "hook only" : `${count} ${count === 1 ? "point" : "points"}`];
  if (facts) pieces.push("grounded in your sources");
  return pieces.join(" · ");
}

/** Lê um pedido livre ("deixe mais curto e sem emoji") e devolve as mudanças na versão. Entende inglês, português e espanhol. */
export function interpret(text, spec) {
  const said = plain(text);
  const has = (pattern) => pattern.test(said);
  const patch = {};
  const applied = [];
  const apply = (label, change) => { Object.assign(patch, change); applied.push(label); };

  if (has(/\b(shorter|short|trim|cut|concise|brief|curto|curta|encurt|resum|reduz|mais curto|corto|breve|acort)/)) apply("Shorter", { shift: (spec.shift ?? 0) - (has(/\b(much|muito|mucho)\b/) ? 2 : 1) });
  else if (has(/\b(longer|expand|detail|elaborate|longo|longa|detalh|amplia|aument|largo|extend)/)) apply("Longer", { shift: (spec.shift ?? 0) + 1 });
  if (has(/\b(formal|professional|profission|serio|serious)/)) apply("More formal", { tone: "professional" });
  else if (has(/\b(casual|friendly|amig|simpati|cercan|calid|warm)/)) apply("Friendlier", { tone: "friendly" });
  else if (has(/\b(fun|funny|playful|humor|divertid|engracad|gracios|diverti)/)) apply("Playful", { tone: "playful" });
  else if (has(/\b(bold|punch|strong|direct|ousad|impact|audaz|forte|fuerte|contundente)/)) apply("Bolder", { tone: "bold" });
  else if (has(/\b(inspir|motivat|motiva)/)) apply("Inspiring", { tone: "inspiring" });
  else if (has(/\b(informative|informativ|educat|didat|plain|simple)/)) apply("Informative", { tone: "informative" });
  if (has(/\b(emoji|emojis)\b/)) {
    const off = has(/\b(no|without|remove|drop|sem|tira|retira|quita|sin)\b[^.]*\bemojis?\b/);
    apply(off ? "No emoji" : "With emoji", { emoji: !off });
  }
  if (has(/\b(cta|call to action|chamada|llamada)/)) {
    const off = has(/\b(no|without|remove|drop|sem|tira|retira|quita|sin)\b[^.]*\b(cta|call|chamada|llamada)/);
    apply(off ? "No call to action" : "With call to action", { cta: !off });
  }
  if (has(/\b(portugues|portuguese|brasil)/)) apply("Portuguese", { language: "pt" });
  else if (has(/\b(spanish|espanol|espanhol|castellano)/)) apply("Spanish", { language: "es" });
  else if (has(/\b(english|ingles)/)) apply("English", { language: "en" });

  if (!applied.length) apply("New take", { seed: (spec.seed + 7919) >>> 0 });
  return { patch, applied };
}
