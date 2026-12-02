import { DEFAULT_PROMPT, SAMPLE_TEXT } from "./state.js";

/** Compact node builder: ids are `n1, n2…` in order of appearance; positions are laid out later by `schema.tidy()`. */
function tree(entries) {
  const ids = new Map();
  return entries.map(([key, type, name, description, parentKey, extra = {}], index) => {
    ids.set(key, `n${index + 1}`);
    return {
      id: `n${index + 1}`, type, name, description, required: extra.required ?? true,
      parentId: parentKey ? ids.get(parentKey) : null, x: 0, y: 0,
      ...(extra.options ? { options: extra.options } : {}),
    };
  });
}

const COMMENTS_TEXT = `Comments collected from the Nimbus Buds Pro product page, last 7 days:

1) Marta_R (5 stars) - "Best earbuds I've owned. Noise cancelling is unreal on the train and the battery easily lasts my whole work week. Totally worth the price."

2) dan.k92 (2 stars) - "Sound is great but the left earbud stopped charging after three weeks. Support told me to wait 10 business days for a replacement. Honestly disappointed, I need them for the gym NOW."

3) Priya S. (4 stars) - "Comfortable fit, app is a bit clunky though. Wish I could customise the equaliser more. Delivery was super fast, arrived next day."

4) @tomasz_b (1 star) - "Charged me twice and nobody answers my emails. Order #88213. If this isn't refunded by Friday I'm doing a chargeback and telling everyone."

5) Lena (3 stars) - "Does the job. Nothing special for the price, the case feels cheap and scratches easily. Mic quality on calls is fine."

6) Gabriel O. (5 stars) - "Bought them as a gift for my dad and he loves them. Setup took two minutes. Will buy the next model too!"`;

const COMMENTS_PROMPT = "You are a customer-feedback analyst. Read the batch of product comments and classify each one: sentiment, "
  + "the topics it touches, and the key point in one short sentence. Flag a comment for follow-up only when the customer has a problem "
  + "that needs action (broken product, billing error, threat to churn or to charge back). Then summarise the whole batch. "
  + "Use only what the comments say; use null for anything that is not stated.";

const INVOICE_TEXT = `INVOICE

Harbor & Pine Supplies Ltd.
48 Dockside Road, Bristol BS1 4QA, United Kingdom
VAT No: GB 214 8890 31 · billing@harborpine.example

Invoice no.: INV-2026-0417
Issue date: 2026-11-03
Due date: 2026-12-03
Bill to: Oakline Studio GmbH, Torstrasse 112, 10119 Berlin

Description                         Qty   Unit price   Amount
Recycled kraft mailer boxes (M)     200   1.85         370.00
Compostable bubble wrap roll 50m      6   24.50        147.00
Custom logo stamp                     1   89.90        89.90
Express shipping (DHL)                1   32.00        32.00

Subtotal: 638.90
VAT 20%: 127.78
Total due: 766.68 GBP

Payment terms: net 30 days. Bank transfer to IBAN GB29 NWBK 6016 1331 9268 19, quoting the invoice number.
Status: UNPAID. A late fee of 1.5% per month applies after the due date.`;

const INVOICE_PROMPT = "You extract structured data from invoices. Copy values exactly as printed: do not recalculate or round amounts, "
  + "and write dates as YYYY-MM-DD. Each row of the items table is one line item. "
  + "If a piece of information is not in the document, use null: do not invent anything.";

/** Ready-made scenarios: text, system prompt and schema. `schema: null` keeps the app's original minimal example. */
export const TEMPLATES = [
  {
    id: "simple", name: "Simple example", hint: "Name and age from a sentence. The quickest test.",
    text: SAMPLE_TEXT, systemPrompt: DEFAULT_PROMPT, schema: null,
  },
  {
    id: "comments", name: "Customer comments", hint: "Classify sentiment, topics and follow-ups in a batch of reviews.",
    text: COMMENTS_TEXT, systemPrompt: COMMENTS_PROMPT,
    schema: tree([
      ["root", "object", "feedback_report", "Analysis of the whole batch of comments", null],
      ["overall", "enum", "overall_sentiment", "General tone of the batch", "root", { options: ["positive", "neutral", "negative", "mixed"] }],
      ["summary", "string", "summary", "Two sentences on what customers are saying", "root"],
      ["comments", "array", "comments", "One entry per comment, in the original order", "root"],
      ["comment", "object", "comment", "A single classified comment", "comments"],
      ["author", "string", "author", "Name or handle of the author", "comment"],
      ["rating", "integer", "stars", "Star rating, if given", "comment", { required: false }],
      ["sentiment", "enum", "sentiment", "Tone of this comment", "comment", { options: ["positive", "neutral", "negative"] }],
      ["topics", "array", "topics", "What the comment talks about", "comment"],
      ["topic", "enum", "topic", "One topic", "topics", { options: ["sound_quality", "battery", "comfort", "app", "price", "delivery", "support", "billing", "build_quality", "gift"] }],
      ["point", "string", "key_point", "The main point in one short sentence", "comment"],
      ["order", "string", "order_id", "Order number, if mentioned", "comment", { required: false }],
      ["followup", "boolean", "needs_follow_up", "True when the customer has a problem that needs action", "comment"],
      ["complaints", "array", "top_complaints", "Most repeated problems", "root"],
      ["complaint", "string", "complaint", "One problem", "complaints"],
      ["praises", "array", "top_praises", "Most repeated positives", "root"],
      ["praise", "string", "praise", "One positive", "praises"],
    ]),
  },
  {
    id: "invoice", name: "Invoice extraction", hint: "Vendor, dates, line items and totals from an invoice.",
    text: INVOICE_TEXT, systemPrompt: INVOICE_PROMPT,
    schema: tree([
      ["root", "object", "invoice", "Data of the invoice", null],
      ["number", "string", "invoice_number", "Invoice identifier", "root"],
      ["issued", "string", "issue_date", "Issue date, YYYY-MM-DD", "root"],
      ["due", "string", "due_date", "Due date, YYYY-MM-DD", "root"],
      ["vendor", "object", "vendor", "Who issued the invoice", "root"],
      ["vname", "string", "name", "Company name", "vendor"],
      ["vtax", "string", "tax_id", "VAT or tax number", "vendor", { required: false }],
      ["vmail", "string", "email", "Billing e-mail", "vendor", { required: false }],
      ["customer", "string", "bill_to", "Who is being billed", "root"],
      ["items", "array", "line_items", "Rows of the items table", "root"],
      ["item", "object", "item", "One row", "items"],
      ["idesc", "string", "description", "What was sold", "item"],
      ["iqty", "integer", "quantity", "Units", "item"],
      ["iprice", "number", "unit_price", "Price per unit", "item"],
      ["iamount", "number", "amount", "Row total", "item"],
      ["subtotal", "number", "subtotal", "Total before tax", "root"],
      ["tax", "number", "tax_amount", "Tax charged", "root"],
      ["total", "number", "total_due", "Final amount to pay", "root"],
      ["currency", "enum", "currency", "Currency of the amounts", "root", { options: ["GBP", "EUR", "USD", "BRL", "other"] }],
      ["terms", "string", "payment_terms", "Payment terms as written", "root", { required: false }],
      ["paid", "boolean", "is_paid", "True only if the invoice says it was paid", "root"],
    ]),
  },
];

export const templateById = (id) => TEMPLATES.find((template) => template.id === id) ?? TEMPLATES[0];
