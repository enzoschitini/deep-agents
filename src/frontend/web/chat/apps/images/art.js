/**
 * Gerador de imagens de mentira do Image Studio: transforma um prompt (e uma semente) em uma ilustração SVG.
 * É determinístico: o mesmo prompt + semente + estilo dão sempre a mesma imagem, então o histórico guarda só a semente.
 * O tema vem das palavras do prompt (pôr do sol, oceano, floresta, cidade, espaço…); o estilo muda a pintura final.
 */

const LONG_SIDE = 1000;

const hash = (text) => {
  let value = 2166136261;
  for (const char of text) value = Math.imul(value ^ char.charCodeAt(0), 16777619);
  return value >>> 0;
};

const rngFrom = (seed) => {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};

const f = (value) => Number(value.toFixed(1));
const pick = (rng, list) => list[Math.floor(rng() * list.length)];

/** Temas: palavras-chave (inglês e português) e uma descrição para a resposta do chat. */
export const THEMES = [
  { id: "sunset", label: "a sunset sky", words: /sunset|sunrise|dusk|golden hour|dawn|p[ôo]r do sol|nascer do sol|entardecer|amanhecer/, mood: "warm, glowing light" },
  { id: "ocean", label: "an open sea", words: /ocean|sea\b|beach|wave|boat|ship|island|coast|lighthouse|mar\b|praia|oceano|ilha|barco|onda/, mood: "calm water and soft haze" },
  { id: "forest", label: "a misty forest", words: /forest|tree|woods|jungle|pine|wood\b|moss|floresta|[áa]rvore|mata|bosque/, mood: "layered depth and fog" },
  { id: "mountain", label: "mountain peaks", words: /mountain|snow|alps|peak|winter|glacier|montanha|neve|inverno|geleira/, mood: "crisp, cold air" },
  { id: "desert", label: "rolling dunes", words: /desert|dune|sand|canyon|savanna|deserto|duna|areia/, mood: "dry heat and long shadows" },
  { id: "city", label: "a neon city", words: /city|street|cyberpunk|neon|skyscraper|town|urban|downtown|cidade|rua|pr[ée]dio/, mood: "electric night glow" },
  { id: "space", label: "deep space", words: /space|galaxy|planet|star\b|stars|nebula|cosmos|astronaut|universe|alien|espa[çc]o|planeta|gal[áa]xia|estrela|cosmo/, mood: "vast, silent depth" },
  { id: "flower", label: "a blooming flower", words: /flower|garden|bloom|rose|petal|spring|lotus|flor|jardim|p[ée]tala|primavera/, mood: "soft, delicate color" },
];
const ABSTRACT = { id: "abstract", label: "flowing abstract shapes", mood: "fluid color and light" };
const NIGHT = /night|moon|dark|midnight|starry|noite|lua|escuro|madrugada/;

export function themeOf(prompt) {
  const text = prompt.toLowerCase();
  return THEMES.find((theme) => theme.words.test(text)) ?? ABSTRACT;
}

const hsl = (h, s, l, a = 1) => `hsl(${Math.round(((h % 360) + 360) % 360)} ${Math.round(s)}% ${Math.round(l)}%${a < 1 ? ` / ${a}` : ""})`;
const linear = (id, stops, vertical = true) => `<linearGradient id="${id}" x1="0" y1="0" x2="${vertical ? 0 : 1}" y2="${vertical ? 1 : 0}">${
  stops.map(([offset, color]) => `<stop offset="${offset}" stop-color="${color}"/>`).join("")}</linearGradient>`;
const glow = (id, color) => `<radialGradient id="${id}"><stop offset="0" stop-color="${color}"/><stop offset=".3" stop-color="${color}" stop-opacity=".5"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></radialGradient>`;
const skyStops = (sky, shift) => sky.map((c, i) => [i / 2, hsl(c[0] + shift, c[1], c[2])]);

function ridge(rng, W, H, base, amp, jagged, fill, opacity = 1) {
  const steps = 16;
  const phase = [rng() * 6.28, rng() * 6.28];
  const freq = [1.4 + rng() * 2, 4 + rng() * 5];
  const points = Array.from({ length: steps + 1 }, (_, i) => {
    const t = i / steps;
    const y = base + amp * (Math.sin(t * freq[0] * Math.PI + phase[0]) * 0.6 + Math.sin(t * freq[1] * Math.PI + phase[1]) * 0.25) + (rng() - 0.5) * amp * jagged;
    return [f(t * W), f(y)];
  });
  let d = `M0 ${H} L${points[0][0]} ${points[0][1]}`;
  if (jagged > 0.5) d += points.slice(1).map(([x, y]) => ` L${x} ${y}`).join("");
  else {
    for (let i = 1; i < points.length; i++) {
      const [x0, y0] = points[i - 1];
      const [x1, y1] = points[i];
      d += ` Q${x0} ${y0} ${f((x0 + x1) / 2)} ${f((y0 + y1) / 2)}`;
    }
    d += ` L${W} ${points.at(-1)[1]}`;
  }
  return `<path d="${d} L${W} ${H} Z" fill="${fill}" opacity="${opacity}"/>`;
}

const stars = (rng, W, limitY, count) => Array.from({ length: Math.round(count) }, () =>
  `<circle cx="${f(rng() * W)}" cy="${f(rng() * limitY)}" r="${f(0.5 + rng() * 1.7)}" fill="#fff" opacity="${f(0.25 + rng() * 0.75)}"/>`).join("");

const pine = (x, y, h, fill) => `<path d="M${f(x)} ${f(y - h)} L${f(x + h * 0.27)} ${f(y - h * 0.46)} L${f(x + h * 0.13)} ${f(y - h * 0.46)} L${f(x + h * 0.35)} ${f(y)} L${f(x - h * 0.35)} ${f(y)} L${f(x - h * 0.13)} ${f(y - h * 0.46)} L${f(x - h * 0.27)} ${f(y - h * 0.46)} Z" fill="${fill}"/>`;

const birds = (rng, W, H, count) => Array.from({ length: count }, () => {
  const x = W * (0.2 + rng() * 0.6);
  const y = H * (0.12 + rng() * 0.22);
  const s = 8 + rng() * 10;
  return `<path d="M${f(x - s)} ${f(y)} Q${f(x - s / 2)} ${f(y - s / 2)} ${f(x)} ${f(y)} Q${f(x + s / 2)} ${f(y - s / 2)} ${f(x + s)} ${f(y)}" fill="none" stroke="#000" stroke-opacity=".55" stroke-width="2.2" stroke-linecap="round"/>`;
}).join("");

const boat = (x, y, s, hull, sail) => `<path d="M${f(x - s)} ${f(y)} L${f(x + s)} ${f(y)} L${f(x + s * 0.7)} ${f(y + s * 0.3)} L${f(x - s * 0.7)} ${f(y + s * 0.3)} Z" fill="${hull}"/>`
  + `<path d="M${f(x)} ${f(y - s * 1.7)} L${f(x + s * 0.85)} ${f(y - s * 0.15)} L${f(x)} ${f(y - s * 0.15)} Z" fill="${sail}"/>`
  + `<path d="M${f(x - 2)} ${f(y - s * 1.2)} L${f(x - s * 0.7)} ${f(y - s * 0.15)} L${f(x - 2)} ${f(y - s * 0.15)} Z" fill="${sail}" opacity=".75"/>`;

const cabin = (x, y, s, wall, roof, light) => `<rect x="${f(x - s)}" y="${f(y - s * 0.8)}" width="${f(s * 2)}" height="${f(s * 0.8)}" fill="${wall}"/>`
  + `<path d="M${f(x - s * 1.25)} ${f(y - s * 0.8)} L${f(x)} ${f(y - s * 1.7)} L${f(x + s * 1.25)} ${f(y - s * 0.8)} Z" fill="${roof}"/>`
  + `<rect x="${f(x - s * 0.25)}" y="${f(y - s * 0.55)}" width="${f(s * 0.5)}" height="${f(s * 0.55)}" fill="${light}"/>`;

/** Cada cena devolve `{ defs, body }`: trechos de SVG para dentro do `<svg>`. */
const SCENES = {
  sunset({ rng, W, H, shift, detail, night, hints }) {
    const sky = night ? [[240, 50, 7], [262, 50, 17], [300, 48, 30]] : [[250, 48, 24], [326, 62, 50], [24, 96, 64]];
    const horizon = H * (0.58 + rng() * 0.06);
    const sunX = W * (0.3 + rng() * 0.4);
    const sun = night ? hsl(210, 30, 92) : hsl(38 + shift, 100, 80);
    const layers = [[0.5, 0.18, hsl(300 + shift, 34, 40)], [0.62, 0.14, hsl(285 + shift, 36, 28)], [0.74, 0.12, hsl(268 + shift, 38, 17)]];
    return {
      defs: linear("sky", skyStops(sky, shift)) + glow("sun", sun) + linear("water", [[0, hsl(330 + shift, 55, 40)], [1, hsl(255 + shift, 45, 14)]]),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${night ? stars(rng, W, horizon, 90 * detail) : ""}`
        + `<circle cx="${f(sunX)}" cy="${f(horizon - H * 0.04)}" r="${f(H * 0.5)}" fill="url(#sun)"/>`
        + `<circle cx="${f(sunX)}" cy="${f(horizon - H * 0.04)}" r="${f(H * 0.062)}" fill="${sun}"/>`
        + (hints.birds ? birds(rng, W, H, 5) : "")
        + layers.map(([b, a, c]) => ridge(rng, W, H, horizon * b + H * 0.22, H * a, 0.9, c)).join("")
        + `<rect y="${f(horizon + H * 0.08)}" width="${W}" height="${H}" fill="url(#water)" opacity=".92"/>`
        + Array.from({ length: Math.round(18 * detail) }, (_, i) => `<rect x="${f(sunX - (90 - i * 4))}" y="${f(horizon + H * 0.1 + i * H * 0.02)}" width="${f(180 - i * 8)}" height="3" rx="1.5" fill="${sun}" opacity="${f(Math.max(0.1, 0.6 - i * 0.025))}"/>`).join(""),
    };
  },

  ocean({ rng, W, H, shift, detail, night, hints }) {
    const horizon = H * (0.5 + rng() * 0.08);
    const sky = night ? [[236, 52, 8], [226, 48, 18], [214, 46, 32]] : [[208, 74, 58], [196, 78, 72], [44, 90, 88]];
    const sun = night ? hsl(210, 30, 92) : hsl(46, 100, 90);
    const sunX = W * (0.25 + rng() * 0.5);
    const waves = Array.from({ length: Math.round(46 * detail) }, () => {
      const y = horizon + 8 + Math.pow(rng(), 1.6) * (H - horizon - 8);
      const w = 30 + ((y - horizon) / (H - horizon)) * 160 * (0.4 + rng());
      return `<rect x="${f(rng() * W - w / 2)}" y="${f(y)}" width="${f(w)}" height="${f(1.5 + ((y - horizon) / H) * 4)}" rx="2" fill="#fff" opacity="${f(0.1 + rng() * 0.3)}"/>`;
    }).join("");
    return {
      defs: linear("sky", skyStops(sky, shift / 2)) + glow("sun", sun)
        + linear("water", [[0, hsl(190 + shift / 2, 70, night ? 24 : 56)], [1, hsl(214 + shift / 2, 72, night ? 8 : 24)]]),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${night ? stars(rng, W, horizon, 100 * detail) : ""}`
        + `<circle cx="${f(sunX)}" cy="${f(horizon - H * 0.1)}" r="${f(H * 0.36)}" fill="url(#sun)"/><circle cx="${f(sunX)}" cy="${f(horizon - H * 0.1)}" r="${f(H * 0.045)}" fill="${sun}"/>`
        + `<ellipse cx="${f(W * 0.3)}" cy="${f(H * 0.22)}" rx="${f(W * 0.16)}" ry="${f(H * 0.035)}" fill="#fff" opacity=".28"/><ellipse cx="${f(W * 0.68)}" cy="${f(H * 0.3)}" rx="${f(W * 0.2)}" ry="${f(H * 0.03)}" fill="#fff" opacity=".2"/>`
        + (hints.birds ? birds(rng, W, H, 6) : "")
        + ridge(rng, W, H, horizon - H * 0.01, H * 0.04, 0.2, hsl(200, 40, night ? 10 : 44), 0.8)
        + `<rect y="${f(horizon)}" width="${W}" height="${f(H - horizon)}" fill="url(#water)"/>`
        + `<rect x="${f(sunX - 14)}" y="${f(horizon)}" width="28" height="${f(H - horizon)}" fill="${sun}" opacity=".22"/>${waves}`
        + (hints.boat || rng() > 0.5 ? boat(W * (0.55 + rng() * 0.25), horizon + H * 0.1, H * 0.06, hsl(14, 55, 30), hsl(40, 30, 96)) : ""),
    };
  },

  forest({ rng, W, H, shift, detail, night, hints }) {
    const sky = night ? [[190, 45, 6], [175, 40, 14], [150, 35, 26]] : [[170, 32, 32], [150, 40, 54], [78, 62, 80]];
    const rows = [[0.5, hsl(160 + shift, 22, night ? 14 : 52), 0.42], [0.6, hsl(155 + shift, 28, night ? 11 : 40), 0.55], [0.72, hsl(150 + shift, 34, night ? 8 : 28), 0.7], [0.86, hsl(145 + shift, 40, night ? 5 : 16), 0.95]];
    const trees = rows.map(([line, color, size], row) => {
      const count = Math.round((12 + row * 5) * detail);
      return Array.from({ length: count }, () => pine(rng() * W, H * line + rng() * H * 0.06, H * (0.16 + rng() * 0.2) * size * 1.5, color)).join("")
        + (row < 3 ? `<rect y="${f(H * line - H * 0.04)}" width="${W}" height="${f(H * 0.18)}" fill="${hsl(150, 20, night ? 30 : 92)}" opacity="${f(0.12 + row * 0.04)}"/>` : "");
    }).join("");
    return {
      defs: linear("sky", skyStops(sky, shift / 2)) + glow("sun", night ? hsl(210, 30, 90) : hsl(60, 100, 88)),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${night ? stars(rng, W, H * 0.4, 70 * detail) : ""}`
        + `<circle cx="${f(W * (0.2 + rng() * 0.6))}" cy="${f(H * 0.22)}" r="${f(H * 0.3)}" fill="url(#sun)" opacity=".9"/>`
        + trees + (hints.cabin ? cabin(W * (0.3 + rng() * 0.4), H * 0.9, H * 0.05, hsl(20, 40, 18), hsl(8, 40, 12), hsl(42, 100, 66)) : "")
        + (hints.birds ? birds(rng, W, H, 4) : ""),
    };
  },

  mountain({ rng, W, H, shift, detail, night, hints }) {
    const sky = night ? [[228, 52, 6], [224, 46, 15], [214, 42, 30]] : [[214, 56, 44], [208, 60, 68], [200, 70, 90]];
    const caps = (base, amp, color, cap) => {
      const peaks = 4 + Math.floor(rng() * 3);
      const xs = Array.from({ length: peaks }, (_, i) => ((i + 0.2 + rng() * 0.6) / peaks) * W);
      return xs.map((x) => {
        const h = amp * (0.55 + rng() * 0.6);
        const w = h * (1.1 + rng() * 0.7);
        return `<path d="M${f(x - w)} ${f(base)} L${f(x)} ${f(base - h)} L${f(x + w)} ${f(base)} Z" fill="${color}"/>`
          + `<path d="M${f(x - w * 0.3)} ${f(base - h * 0.7)} L${f(x)} ${f(base - h)} L${f(x + w * 0.3)} ${f(base - h * 0.7)} L${f(x + w * 0.1)} ${f(base - h * 0.62)} L${f(x - w * 0.05)} ${f(base - h * 0.72)} L${f(x - w * 0.15)} ${f(base - h * 0.6)} Z" fill="${cap}"/>`;
      }).join("");
    };
    const snow = hsl(205, 40, night ? 70 : 98);
    return {
      defs: linear("sky", skyStops(sky, shift / 2)) + glow("sun", night ? hsl(210, 30, 90) : hsl(40, 100, 90)),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${night ? stars(rng, W, H * 0.5, 110 * detail) : ""}`
        + `<circle cx="${f(W * (0.15 + rng() * 0.7))}" cy="${f(H * 0.2)}" r="${f(H * 0.25)}" fill="url(#sun)"/>`
        + caps(H * 0.72, H * 0.5, hsl(220 + shift / 2, 28, night ? 16 : 56), snow)
        + caps(H * 0.82, H * 0.42, hsl(225 + shift / 2, 32, night ? 10 : 38), snow)
        + ridge(rng, W, H, H * 0.86, H * 0.05, 0.3, hsl(200, 35, night ? 6 : 22))
        + Array.from({ length: Math.round(10 * detail) }, () => pine(rng() * W, H * 0.97, H * (0.08 + rng() * 0.08), hsl(170, 40, night ? 4 : 12))).join("")
        + (hints.cabin ? cabin(W * 0.7, H * 0.93, H * 0.04, hsl(20, 35, 20), hsl(210, 30, 92), hsl(42, 100, 68)) : "")
        + (hints.birds ? birds(rng, W, H, 4) : ""),
    };
  },

  desert({ rng, W, H, shift, detail, night, hints }) {
    const sky = night ? [[240, 48, 8], [250, 44, 18], [18, 50, 30]] : [[198, 62, 62], [30, 85, 78], [22, 92, 78]];
    const sun = night ? hsl(210, 25, 92) : hsl(36, 100, 94);
    const sunX = W * (0.25 + rng() * 0.5);
    const dunes = [[0.58, 0.1, hsl(22 + shift / 2, 74, night ? 22 : 62)], [0.68, 0.12, hsl(16 + shift / 2, 66, night ? 16 : 50)], [0.8, 0.12, hsl(10 + shift / 2, 58, night ? 11 : 38)], [0.92, 0.1, hsl(6 + shift / 2, 50, night ? 7 : 26)]];
    return {
      defs: linear("sky", skyStops(sky, shift / 2)) + glow("sun", sun),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${night ? stars(rng, W, H * 0.5, 100 * detail) : ""}`
        + `<circle cx="${f(sunX)}" cy="${f(H * 0.3)}" r="${f(H * 0.4)}" fill="url(#sun)"/><circle cx="${f(sunX)}" cy="${f(H * 0.3)}" r="${f(H * 0.055)}" fill="${sun}"/>`
        + dunes.map(([b, a, c]) => ridge(rng, W, H, H * b, H * a, 0.12, c)).join("")
        + (hints.birds ? birds(rng, W, H, 3) : ""),
    };
  },

  city({ rng, W, H, shift, detail }) {
    const horizon = H * 0.72;
    const neon = [hsl(320 + shift, 100, 62), hsl(190 + shift, 100, 60), hsl(48, 100, 62), hsl(270 + shift, 90, 66)];
    const towers = (line, tall, color, lit) => {
      let x = -10;
      let out = "";
      while (x < W) {
        const w = 40 + rng() * 80;
        const h = H * (0.1 + rng() * tall);
        out += `<rect x="${f(x)}" y="${f(line - h)}" width="${f(w)}" height="${f(h + H)}" fill="${color}"/>`;
        if (lit) {
          const cols = Math.floor(w / 14);
          const rows = Math.floor(h / 18);
          for (let c = 0; c < cols; c++) {
            for (let r = 0; r < rows; r++) {
              if (rng() < 0.22 * detail) out += `<rect x="${f(x + 6 + c * 14)}" y="${f(line - h + 8 + r * 18)}" width="6" height="8" fill="${pick(rng, neon)}" opacity="${f(0.5 + rng() * 0.5)}"/>`;
            }
          }
          if (rng() > 0.6) out += `<rect x="${f(x + w * 0.2)}" y="${f(line - h - 3)}" width="${f(w * 0.6)}" height="4" fill="${pick(rng, neon)}"/>`;
        }
        x += w + rng() * 8;
      }
      return out;
    };
    return {
      defs: linear("sky", [[0, hsl(256 + shift / 2, 70, 8)], [0.55, hsl(292 + shift / 2, 65, 24)], [1, hsl(330 + shift / 2, 85, 50)]]) + glow("moon", hsl(320 + shift, 90, 70))
        + linear("street", [[0, hsl(270, 50, 12)], [1, hsl(260, 60, 5)]]),
      body: `<rect width="${W}" height="${H}" fill="url(#sky)"/>${stars(rng, W, H * 0.35, 50 * detail)}`
        + `<circle cx="${f(W * 0.72)}" cy="${f(H * 0.3)}" r="${f(H * 0.3)}" fill="url(#moon)" opacity=".8"/>`
        + towers(horizon, 0.3, hsl(270, 45, 16), false) + towers(horizon + 8, 0.42, hsl(265, 50, 9), true)
        + `<rect y="${f(horizon)}" width="${W}" height="${f(H - horizon)}" fill="url(#street)"/>`
        + neon.slice(0, 3).map((color, i) => `<rect x="${f(W * (0.2 + i * 0.28) - 40)}" y="${f(horizon + 6)}" width="80" height="${f(H - horizon)}" fill="${color}" opacity=".16"/>`).join("")
        + Array.from({ length: 22 }, (_, i) => `<rect x="${f(rng() * W)}" y="${f(horizon + 6 + i * ((H - horizon) / 24))}" width="${f(20 + rng() * 80)}" height="2" rx="1" fill="${pick(rng, neon)}" opacity=".45"/>`).join(""),
    };
  },

  space({ rng, W, H, shift, detail }) {
    const base = Math.min(W, H);
    const px = W * (0.3 + rng() * 0.4);
    const py = H * (0.38 + rng() * 0.24);
    const r = base * (0.2 + rng() * 0.1);
    const hue = 200 + rng() * 140 + shift;
    const nebula = Array.from({ length: 5 }, (_, i) => `<circle cx="${f(rng() * W)}" cy="${f(rng() * H)}" r="${f(base * (0.25 + rng() * 0.3))}" fill="${hsl(hue + i * 38, 80, 48)}" opacity="${f(0.2 + rng() * 0.2)}"/>`).join("");
    const ring = (back) => `<g transform="rotate(-18 ${f(px)} ${f(py)})"><path d="M${f(px - r * 1.75)} ${f(py)} A${f(r * 1.75)} ${f(r * 0.38)} 0 0 ${back ? 1 : 0} ${f(px + r * 1.75)} ${f(py)}" fill="none" stroke="${hsl(hue + 40, 70, 82)}" stroke-width="${f(r * 0.12)}" opacity="${back ? 0.35 : 0.85}"/></g>`;
    return {
      defs: `<radialGradient id="bg" cx=".5" cy=".5" r=".9"><stop offset="0" stop-color="${hsl(hue + 20, 55, 14)}"/><stop offset="1" stop-color="${hsl(hue, 60, 3)}"/></radialGradient>`
        + `<radialGradient id="planet" cx=".32" cy=".3" r=".85"><stop offset="0" stop-color="${hsl(hue + 30, 85, 74)}"/><stop offset=".5" stop-color="${hsl(hue, 70, 46)}"/><stop offset="1" stop-color="${hsl(hue - 30, 65, 14)}"/></radialGradient>`
        + `<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="${f(base * 0.09)}"/></filter>` + glow("halo", hsl(hue + 30, 90, 66)),
      body: `<rect width="${W}" height="${H}" fill="url(#bg)"/><g filter="url(#blur)">${nebula}</g>${stars(rng, W, H, 230 * detail)}`
        + `<circle cx="${f(px)}" cy="${f(py)}" r="${f(r * 1.7)}" fill="url(#halo)" opacity=".5"/>${ring(true)}`
        + `<circle cx="${f(px)}" cy="${f(py)}" r="${f(r)}" fill="url(#planet)"/>${ring(false)}`
        + `<circle cx="${f(W * (0.78 + rng() * 0.1))}" cy="${f(H * (0.15 + rng() * 0.15))}" r="${f(base * 0.04)}" fill="${hsl(hue + 160, 30, 80)}"/>`,
    };
  },

  flower({ rng, W, H, shift, detail }) {
    const base = Math.min(W, H);
    const hue = pick(rng, [330, 350, 20, 285, 48]) + shift;
    const cx = W / 2;
    const cy = H * 0.5;
    const bokeh = Array.from({ length: Math.round(16 * detail) }, () => `<circle cx="${f(rng() * W)}" cy="${f(rng() * H)}" r="${f(base * (0.02 + rng() * 0.07))}" fill="${hsl(hue + (rng() - 0.5) * 80, 80, 80)}" opacity="${f(0.15 + rng() * 0.3)}"/>`).join("");
    const rings = [[1, 0.46, 0], [0.82, 0.36, 0.5], [0.62, 0.27, 0.2], [0.4, 0.18, 0.7]];
    const petals = rings.map(([scale, length, turn], ring) => {
      const count = 9 + ring * 2;
      return Array.from({ length: count }, (_, i) => `<ellipse cx="${f(cx)}" cy="${f(cy - base * length * 0.52)}" rx="${f(base * 0.085 * scale + 6)}" ry="${f(base * length * 0.5)}" fill="url(#petal${ring})" transform="rotate(${f((360 / count) * (i + turn))} ${f(cx)} ${f(cy)})" opacity=".94"/>`).join("");
    }).join("");
    return {
      defs: `<radialGradient id="bg" cx=".5" cy=".45" r=".85"><stop offset="0" stop-color="${hsl(hue - 20, 90, 94)}"/><stop offset="1" stop-color="${hsl(hue + 20, 60, 70)}"/></radialGradient>`
        + rings.map((_, ring) => `<linearGradient id="petal${ring}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${hsl(hue, 85, 70 + ring * 6)}"/><stop offset="1" stop-color="${hsl(hue + 16, 80, 46 + ring * 8)}"/></linearGradient>`).join("")
        + `<radialGradient id="core" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="${hsl(50, 100, 78)}"/><stop offset="1" stop-color="${hsl(30, 95, 50)}"/></radialGradient>`,
      body: `<rect width="${W}" height="${H}" fill="url(#bg)"/>${bokeh}${petals}`
        + `<circle cx="${f(cx)}" cy="${f(cy)}" r="${f(base * 0.07)}" fill="url(#core)"/>`
        + Array.from({ length: Math.round(26 * detail) }, (_, i) => {
          const angle = i * 2.4;
          const distance = base * 0.075 * Math.sqrt(i / 26);
          return `<circle cx="${f(cx + Math.cos(angle) * distance * 0.9)}" cy="${f(cy + Math.sin(angle) * distance * 0.9)}" r="2.4" fill="${hsl(28, 80, 28)}" opacity=".7"/>`;
        }).join(""),
    };
  },

  abstract({ rng, W, H, shift, detail }) {
    const base = Math.min(W, H);
    const hue = rng() * 360 + shift;
    const orbs = Array.from({ length: 6 + Math.round(detail * 2) }, (_, i) => `<circle cx="${f(rng() * W)}" cy="${f(rng() * H)}" r="${f(base * (0.14 + rng() * 0.3))}" fill="${hsl(hue + i * 42 + rng() * 30, 80, 52 + rng() * 14)}" opacity="${f(0.55 + rng() * 0.35)}"/>`).join("");
    const ribbons = Array.from({ length: 4 + Math.round(detail * 2) }, (_, i) => {
      const y = H * (0.15 + rng() * 0.7);
      return `<path d="M-20 ${f(y)} C${f(W * 0.25)} ${f(y - H * (0.3 + rng() * 0.3))} ${f(W * 0.6)} ${f(y + H * (0.3 + rng() * 0.3))} ${f(W + 20)} ${f(y + (rng() - 0.5) * H * 0.4)}" fill="none" stroke="${hsl(hue + i * 55, 90, 78)}" stroke-width="${f(2 + rng() * 14)}" stroke-linecap="round" opacity="${f(0.25 + rng() * 0.4)}"/>`;
    }).join("");
    return {
      defs: linear("bg", [[0, hsl(hue, 70, 14)], [0.5, hsl(hue + 50, 70, 26)], [1, hsl(hue + 110, 75, 44)]], false)
        + `<filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="${f(base * 0.045)}"/></filter>`,
      body: `<rect width="${W}" height="${H}" fill="url(#bg)"/><g filter="url(#soft)">${orbs}</g>${ribbons}`
        + Array.from({ length: Math.round(40 * detail) }, () => `<circle cx="${f(rng() * W)}" cy="${f(rng() * H)}" r="${f(1 + rng() * 2.6)}" fill="#fff" opacity="${f(0.2 + rng() * 0.7)}"/>`).join(""),
    };
  },
};

const sparkle = (x, y, s) => `<path d="M${f(x)} ${f(y - s)} Q${f(x)} ${f(y)} ${f(x + s)} ${f(y)} Q${f(x)} ${f(y)} ${f(x)} ${f(y + s)} Q${f(x)} ${f(y)} ${f(x - s)} ${f(y)} Q${f(x)} ${f(y)} ${f(x)} ${f(y - s)} Z" fill="#fff" opacity=".9"/>`;

/** Acabamento de cada estilo: filtro sobre a cena (`filter`), camadas por cima (`over`) e definições extras (`defs`). */
function finish(style, { rng, W, H, seed }) {
  const grain = `<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="${seed % 97}" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/></filter>`;
  const vignette = `<radialGradient id="vig" cx=".5" cy=".5" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>`;
  const vig = `<rect width="${W}" height="${H}" fill="url(#vig)"/>`;
  const grainRect = (opacity) => `<rect width="${W}" height="${H}" filter="url(#grain)" opacity="${opacity}" style="mix-blend-mode:overlay"/>`;
  switch (style) {
    case "photo":
      return { defs: grain + vignette, filter: "", over: vig + grainRect(0.22) };
    case "cinematic": {
      const bar = f(H * 0.095);
      return {
        defs: grain + vignette + `<linearGradient id="grade" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0aa5b8" stop-opacity=".28"/><stop offset="1" stop-color="#ff8a2b" stop-opacity=".3"/></linearGradient>`,
        filter: "",
        over: `<rect width="${W}" height="${H}" fill="url(#grade)" style="mix-blend-mode:soft-light"/>${vig}${grainRect(0.16)}<rect width="${W}" height="${bar}" fill="#000"/><rect y="${f(H - bar)}" width="${W}" height="${bar}" fill="#000"/>`,
      };
    }
    case "anime":
      return {
        defs: `<filter id="fx"><feColorMatrix type="saturate" values="1.45"/><feComponentTransfer><feFuncR type="linear" slope="1.08"/><feFuncG type="linear" slope="1.08"/><feFuncB type="linear" slope="1.1"/></feComponentTransfer></filter>`
          + `<linearGradient id="rays" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>`,
        filter: "url(#fx)",
        over: [0.2, 0.42, 0.66].map((t) => `<path d="M${f(W * t)} 0 L${f(W * (t + 0.09))} 0 L${f(W * (t - 0.14))} ${H} L${f(W * (t - 0.24))} ${H} Z" fill="url(#rays)" opacity=".5"/>`).join("")
          + Array.from({ length: 9 }, () => sparkle(rng() * W, rng() * H * 0.8, 6 + rng() * 14)).join(""),
      };
    case "render3d":
      return {
        defs: `<radialGradient id="orb" cx=".32" cy=".28" r=".8"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#fff" stop-opacity=".2"/><stop offset="1" stop-color="#000" stop-opacity=".5"/></radialGradient>`,
        filter: "",
        over: Array.from({ length: 4 }, (_, i) => {
          const r = Math.min(W, H) * (0.05 + rng() * 0.07);
          const x = W * (0.12 + i * 0.26 + rng() * 0.1);
          const y = H * (0.78 + rng() * 0.12);
          return `<ellipse cx="${f(x)}" cy="${f(y + r * 0.95)}" rx="${f(r * 1.1)}" ry="${f(r * 0.28)}" fill="#000" opacity=".28"/><circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="hsl(${Math.round(rng() * 360)} 85% 60%)"/><circle cx="${f(x)}" cy="${f(y)}" r="${f(r)}" fill="url(#orb)"/>`;
        }).join(""),
      };
    case "watercolor":
      return {
        defs: `<filter id="fx" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".011" numOctaves="3" seed="${seed % 89}" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="42"/><feGaussianBlur stdDeviation="1.4"/></filter>`
          + `<filter id="paper"><feTurbulence type="fractalNoise" baseFrequency=".04 .9" numOctaves="3" seed="${seed % 53}"/><feColorMatrix type="saturate" values="0"/></filter>`,
        filter: "url(#fx)",
        over: `<rect width="${W}" height="${H}" fill="#fffaf0" opacity=".18" style="mix-blend-mode:screen"/><rect width="${W}" height="${H}" filter="url(#paper)" opacity=".22" style="mix-blend-mode:multiply"/>`,
      };
    case "neon":
      return {
        defs: `<filter id="fx" x="-10%" y="-10%" width="120%" height="120%"><feColorMatrix type="saturate" values="1.7"/><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`,
        filter: "url(#fx)",
        over: `<rect width="${W}" height="${H}" fill="#050010" opacity=".42" style="mix-blend-mode:multiply"/>`,
      };
    case "minimal":
      return { defs: "", filter: "", over: `<rect width="${W}" height="${H}" fill="#fff" opacity=".12"/>` };
    default:
      return { defs: "", filter: "", over: "" };
  }
}

/**
 * Monta o SVG de uma imagem. `width` e `height` dão a proporção (e o tamanho em pixels ao baixar);
 * `variance` (0–1) é o quanto as cores variam de uma semente para outra; `detail` vem da qualidade.
 */
export function renderArt({ prompt, seed, width, height, style = "none", detail = 1, variance = 0.5 }) {
  const scale = LONG_SIDE / Math.max(width, height);
  const W = Math.round(width * scale);
  const H = Math.round(height * scale);
  const rng = rngFrom((seed ^ hash(prompt)) >>> 0);
  const theme = themeOf(prompt);
  const lowered = prompt.toLowerCase();
  const night = NIGHT.test(lowered) && !["space", "city"].includes(theme.id);
  const hints = {
    birds: /bird|fly|gull|p[áa]ssaro|\bave\b/.test(lowered),
    boat: /boat|ship|sail|barco|veleiro/.test(lowered),
    cabin: /house|cabin|home|casa|cabana|chal[ée]/.test(lowered),
  };
  const shift = (rng() - 0.5) * (14 + variance * 70);
  const detailLevel = style === "minimal" ? Math.min(detail, 0.5) : detail;
  const scene = SCENES[theme.id] ?? SCENES.abstract;
  const { defs, body } = scene({ rng, W, H, shift, detail: detailLevel, night, hints });
  const look = finish(style, { rng: rngFrom(seed ^ 0x9e3779b9), W, H, seed });
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${width}" height="${height}" preserveAspectRatio="xMidYMid slice">`
    + `<defs>${defs}${look.defs}</defs><g${look.filter ? ` filter="${look.filter}"` : ""}>${body}</g>${look.over}</svg>`;
}

const cache = new Map();

/** Endereço `data:` da imagem para um `<img>`; guarda em memória (por chave) para não redesenhar a cada tela. */
export function artUrl(key, options) {
  if (!cache.has(key)) {
    if (cache.size > 120) cache.delete(cache.keys().next().value);
    cache.set(key, `data:image/svg+xml;charset=utf-8,${encodeURIComponent(renderArt(options))}`);
  }
  return cache.get(key);
}
