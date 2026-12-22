// The patient's and caregiver's side in a browser, for trying the platform out before the app exists.
// It uses only the public API (docs/api.md), so it also shows how the app will use it.

const TEXTS = {
  language: ["العربية", "English"], signOut: ["Sign out", "تسجيل الخروج"], back: ["Back", "رجوع"],
  intro: ["A test page for patients and caregivers. Use made-up readings only.", "صفحة تجريبية للمرضى ومقدمي الرعاية. استخدم قراءات وهمية فقط."],
  signIn: ["Sign in", "تسجيل الدخول"], register: ["Register", "تسجيل"], newHere: ["I am new here", "أنا جديد هنا"], haveAccount: ["I have an account", "لدي حساب"],
  contact: ["Email or mobile number", "البريد الإلكتروني أو رقم الهاتف"], password: ["Password (at least 10 characters)", "كلمة المرور (10 أحرف على الأقل)"],
  name: ["Name", "الاسم"], iAm: ["I am a", "أنا"], patient: ["Patient", "مريض"], caregiver: ["Caregiver", "مقدم رعاية"],
  birth: ["Birth date", "تاريخ الميلاد"], treatment: ["Treatment", "العلاج"], otp: ["Code from your authenticator app", "الرمز من تطبيق المصادقة"],
  code: ["Code we sent you", "الرمز الذي أرسلناه إليك"], codeHint: ["When the platform runs on your own computer, the code is printed in the server window.", "عند تشغيل المنصة على حاسوبك يظهر الرمز في نافذة الخادم."],
  confirmCode: ["Confirm", "تأكيد"], send: ["Send new readings", "إرسال قراءات جديدة"],
  capd: ["CAPD day", "يوم غسيل يدوي (CAPD)"], apd: ["APD treatment", "غسيل آلي (APD)"], measurement: ["Blood pressure, weight, temperature", "ضغط الدم والوزن والحرارة"],
  photo: ["Take or choose a photo", "التقط صورة أو اخترها"], sample: ["Use a practice photo", "استخدم صورة تدريبية"], type: ["Type it in", "اكتب القيم"],
  forWhom: ["For", "لـ"], reading: ["Reading your photo. This takes a few seconds.", "تجري قراءة صورتك. يستغرق ذلك بضع ثوانٍ."],
  laterRead: ["You can leave this page. We tell you when it is ready.", "يمكنك مغادرة هذه الصفحة. سنخبرك عندما تجهز."],
  check: ["Check the values", "تحقق من القيم"], checkHint: ["Compare each value with your photo or device. Marked values need your attention.", "قارن كل قيمة بالصورة أو الجهاز. القيم المميزة تحتاج إلى انتباهك."],
  notRead: ["The photo could not be read. Please type the values.", "تعذرت قراءة الصورة. يرجى كتابة القيم."],
  exchange: ["Exchange", "تبديل"], cycle: ["Cycle", "دورة"], bag: ["Bag", "كيس"], add: ["Add", "إضافة"], remove: ["Remove", "حذف"], more: ["More fields", "حقول أخرى"],
  right: ["This is right", "هذه صحيحة"], unknown: ["I do not know", "لا أعرف"], unsure: ["Hard to read: is this right?", "صعبة القراءة: هل هي صحيحة؟"],
  unreadable: ["Not readable: please type it", "غير مقروءة: يرجى كتابتها"], photos_disagree: ["Two photos show different values", "الصورتان تعرضان قيمتين مختلفتين"],
  required: ["Needed", "مطلوبة"], in_the_future: ["This date is in the future", "هذا التاريخ في المستقبل"], no_reading: ["Enter at least one reading", "أدخل قراءة واحدة على الأقل"], not_checked: ["Please check this", "يرجى التحقق من هذه"],
  comment: ["Comment for your doctor", "تعليق لطبيبك"], confirm: ["These values are right. Send.", "هذه القيم صحيحة. أرسل."], sendAnyway: ["Send as they are", "أرسلها كما هي"],
  look: ["Please look once more:", "يرجى النظر مرة أخرى:"], out_of_range: ["{f} is unusual", "{f}: قيمة غير معتادة"],
  uf_mismatch: ["{f}: drain minus fill is {a}, but {b} was written", "{f}: التصريف ناقص التعبئة يساوي {a} لكن المكتوب {b}"],
  half_blood_pressure: ["Only one of the two blood pressure values is filled in", "إحدى قيمتي ضغط الدم فقط مكتوبة"],
  same_day_already_sent: ["You already sent readings for this day", "أرسلت قراءات لهذا اليوم من قبل"], photo_already_sent: ["You already sent this photo", "أرسلت هذه الصورة من قبل"],
  discard: ["Throw away", "تجاهل"], discardAsk: ["Throw these readings away?", "هل تريد تجاهل هذه القراءات؟"], sent: ["Sent to your doctors.", "أُرسلت إلى أطبائك."],
  mine: ["Earlier readings", "القراءات السابقة"], none: ["Nothing yet.", "لا شيء بعد."],
  people: ["Who can see my readings", "من يمكنه رؤية قراءاتي"], codeFor: ["Make a code for a", "أنشئ رمزًا لـ"], doctor: ["Doctor", "طبيب"],
  codeText: ["Give them this code. It works once, for three days.", "أعطه هذا الرمز. يعمل مرة واحدة خلال ثلاثة أيام."],
  allow: ["Allow", "سماح"], refuse: ["Refuse", "رفض"], stop: ["Stop access", "إيقاف الوصول"], mayConfirm: ["May confirm values for me", "يمكنه تأكيد القيم نيابة عني"],
  pending: ["Asks for access", "يطلب الوصول"], active: ["Has access", "لديه وصول"], declined: ["Refused", "مرفوض"], revoked: ["Ended", "انتهى"], expired: ["Expired", "انتهت المهلة"],
  verified: ["Verified doctor", "طبيب موثّق"], joinPatient: ["Enter a patient's code", "أدخل رمز المريض"], join: ["Ask to help this patient", "اطلب مساعدة هذا المريض"], waiting: ["Waiting for the patient", "بانتظار المريض"],
  s_pending: ["Not finished", "غير مكتمل"], s_processing: ["Being read", "تجري قراءته"], s_awaiting_confirmation: ["Check and send", "تحقق وأرسل"], s_submitted: ["Sent", "أُرسل"], s_clarification: ["Question from your doctor", "سؤال من طبيبك"], s_reviewed: ["Reviewed", "تمت المراجعة"],
  question: ["Your doctor asks", "يسأل طبيبك"], answer: ["Your answer", "إجابتك"], sendAnswer: ["Send answer", "إرسال الإجابة"], correct: ["Correct the values first", "تصحيح القيم أولًا"],
  messages: ["Messages", "الرسائل"], failed: ["That did not work. Try again.", "لم ينجح ذلك. حاول مرة أخرى."],
  urgent: ["Nobody watches this in real time. If you feel unwell, call your clinic", "لا أحد يراقب هذا في الوقت الفعلي. إذا شعرت بتوعك فاتصل بعيادتك"],
};
const SAMPLES = { capd: ["capd-english.jpg", "capd_log"], apd: ["apd-screen.jpg", "apd_machine"], measurement: ["blood-pressure.jpg", "blood_pressure"] };
const KINDS = Object.keys(SAMPLES), PARTS = ["cycle", "exchange", "bag"];

const main = document.querySelector("#main"), page = document.body.dataset;
const saved = (key) => { try { return JSON.parse(sessionStorage.getItem(`pd-${key}`)); } catch { return null; } };
const save = (key, value) => value ? sessionStorage.setItem(`pd-${key}`, JSON.stringify(value)) : sessionStorage.removeItem(`pd-${key}`);
let tokens = saved("tokens"), language = saved("language") || "en", me = null, fields = [], timer = null, view = 0;
const t = (key) => TEXTS[key]?.[language === "ar" ? 1 : 0] ?? key;

// ---- A little help for building the page. Text always goes in as text, never as HTML. ----

function h(tag, options = {}, ...children) {
  const element = document.createElement(tag);
  for (const [key, value] of Object.entries(options)) {
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (value === true) element.setAttribute(key, "");
    else if (value !== false && value != null) element.setAttribute(key, value);
  }
  element.append(...children.flat().filter((child) => child != null && child !== false));
  return element;
}
const button = (text, action, kind = "") => h("button", { type: "button", class: kind, onclick: (e) => run(action, e.currentTarget) }, text);
const input = (label, name, options = {}) => h("div", { class: "field" }, h("label", {}, label, h("input", { name, required: true, ...options })));
const say = (text, kind = "error") => { main.querySelector(".message.now")?.remove(); main.prepend(h("p", { class: `message now ${kind}`, role: "alert" }, text)); scrollTo(0, 0); };
const show = (...children) => { clearTimeout(timer); view += 1; main.replaceChildren(...children.flat().filter(Boolean)); scrollTo(0, 0); };
const when = (text) => new Intl.DateTimeFormat(language === "ar" ? "ar-u-nu-latn" : "en-GB", { dateStyle: "medium" }).format(new Date(text));

async function run(action, control) {
  if (control) control.disabled = true;
  try { await action(); } catch (error) {
    if (error.status === 401 && me) { me = null; save("tokens", tokens = null); await start(); }
    if (!error.status) console.error(error);
    say(error.message || t("failed"));
  } finally { if (control) control.disabled = false; }
}

// ---- The API ----

async function call(method, path, body, again = true) {
  const headers = { "Accept-Language": language };
  if (tokens) headers.Authorization = `Bearer ${tokens.access}`;
  if (body && !(body instanceof FormData)) { headers["Content-Type"] = "application/json"; body = JSON.stringify(body); }
  const reply = await fetch(`/api/v1/${path}`, { method, headers, body });
  if (reply.status === 401 && tokens && again && await refresh()) return call(method, path, body && headers["Content-Type"] ? JSON.parse(body) : body, false);
  if (reply.ok) {
    const type = reply.headers.get("Content-Type");  // missing when there is nothing to read
    return !type ? null : type.includes("json") ? reply.json() : reply.blob();
  }
  const data = await reply.json().catch(() => ({}));
  const first = (value) => typeof value === "string" ? value : value && typeof value === "object" ? first(Object.values(value)[0]) : "";
  throw Object.assign(new Error(data.fields ? first(data.fields) : data.detail || first(data) || t("failed")), { status: reply.status, code: data.code, data });
}
let refreshing = null;
function refresh() {
  // One at a time: an old refresh token that is used twice ends the session.
  refreshing ??= fetch("/api/v1/account/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh: tokens.refresh }) })
    .then(async (reply) => { if (reply.ok) save("tokens", tokens = await reply.json()); return reply.ok; }).finally(() => { refreshing = null; });
  return refreshing;
}
// crypto.randomUUID is missing on plain http away from localhost.
const uuid = () => "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (+c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> +c / 4).toString(16));

// ---- Signing in ----

function form(title, inputs, text, action) {
  return h("form", { class: "card", onsubmit: (e) => { e.preventDefault(); run(() => action(Object.fromEntries(new FormData(e.target))), e.target.querySelector("button")); } }, h("h2", {}, title), inputs, h("button", {}, text));
}
const contactInput = () => input(t("contact"), "contact", { autocomplete: "username", dir: "ltr" });
const passwordInput = (kind) => input(t("password"), "password", { type: "password", autocomplete: kind, dir: "ltr" });

async function signedIn(data) { save("tokens", tokens = data); await start(); }

function signInPage(typed) {
  const known = [contactInput(), passwordInput("current-password")];
  if (typed) known.forEach((field, i) => { field.querySelector("input").value = [typed.contact, typed.password][i]; });
  show(h("p", {}, t("intro")), form(t("signIn"), [...known, typed && input(t("otp"), "otp", { dir: "ltr", autocomplete: "one-time-code" })], t("signIn"), async (data) => {
    try { await signedIn(await call("POST", "account/sign-in", { ...data, device: "Test page" })); } catch (error) {
      if (error.code === "contact_not_verified") return verifyPage(data);
      if (error.code === "otp_required") signInPage(data);
      throw error;
    }
  }), button(t("newHere"), registerPage, "second"));
}

function registerPage() {
  const role = h("select", { name: "role", onchange: () => { extra.hidden = extra.disabled = role.value !== "patient"; } }, ["patient", "caregiver"].map((r) => h("option", { value: r }, t(r))));
  const extra = h("fieldset", { style: "border:0;padding:0;margin:0" }, input(t("birth"), "birth_date", { type: "date" }), h("div", { class: "field" }, h("label", {}, t("treatment"), h("select", { name: "treatment_type" }, h("option", { value: "capd" }, "CAPD"), h("option", { value: "apd" }, "APD")))));
  show(form(t("register"), [h("div", { class: "field" }, h("label", {}, t("iAm"), role)), input(t("name"), "name"), contactInput(), passwordInput("new-password"), extra], t("register"), async ({ birth_date, treatment_type, ...data }) => {
    await call("POST", "account/register", { ...data, language, ...(data.role === "patient" ? { patient: { birth_date, treatment_type } } : {}) });
    verifyPage(data);
  }), button(t("haveAccount"), () => signInPage(), "second"));
}

function verifyPage({ contact, password }) {
  show(form(t("code"), [h("p", { class: "hint" }, t("codeHint")), input(t("code"), "code", { dir: "ltr", inputmode: "numeric", autocomplete: "one-time-code" })], t("confirmCode"), async ({ code }) =>
    signedIn(await call("POST", "account/verify", { contact, password, code, device: "Test page" }))), button(t("back"), () => signInPage(), "second"));
}

// ---- Home ----

async function home() {
  const [list, links, notes] = await Promise.all([call("GET", "submissions"), call("GET", "relationships"), call("GET", "notifications?unread=1")]);
  const patients = me.role === "patient" ? [null] : links.filter((l) => l.status === "active");
  const whose = patients.length > 1 || me.role === "caregiver" ? h("select", {}, patients.map((l) => h("option", { value: l.patient }, l.patient_name))) : null;
  const begin = (kind, photo, category) => run(() => startSubmission(kind, whose?.value, photo, category));
  const card = (kind) => h("section", { class: "card" }, h("h2", {}, t(kind)), h("div", { class: "row" },
    h("label", { class: "button pick" }, t("photo"), h("input", { type: "file", accept: "image/*", "data-kind": kind, onchange: (e) => e.target.files[0] && begin(kind, e.target.files[0], SAMPLES[kind][1]) })),
    button(t("sample"), async () => begin(kind, await (await fetch(page.samples + SAMPLES[kind][0])).blob(), SAMPLES[kind][1]), "second"),
    button(t("type"), () => begin(kind), "second")));
  show(notes.results.length > 0 && h("section", { class: "card" }, h("h2", {}, t("messages")), h("ul", {}, notes.results.slice(0, 5).map((n) => h("li", {}, n.text)))),
    patients.length ? [h("h1", {}, t("send")), whose && h("p", {}, t("forWhom"), " ", whose), h("div", { class: "kinds" }, KINDS.map(card))] : [],
    h("p", { class: "hint" }, `${t("urgent")}${page.urgent ? `: ${page.urgent}` : "."}`),
    h("h2", {}, t("mine")), list.results.length ? h("ul", { class: "list" }, list.results.map((s) => h("li", {}, h("button", { type: "button", onclick: () => run(() => open(s.id)) },
      h("span", {}, `${when(s.date || s.created_at)}, ${t(s.kind)}`), h("span", { class: `tag ${["awaiting_confirmation", "clarification"].includes(s.status) ? "warn" : ""}` }, t(`s_${s.status}`)))))) : h("p", { class: "empty" }, t("none")),
    me.role === "patient" ? people(links) : helpers(links));
  if (notes.results.length) call("POST", "notifications/read", { ids: notes.results.map((n) => n.id) }).catch(() => {});
}

function people(links) {
  const code = h("div");
  const make = (role) => button(t(role), async () => {
    const made = await call("POST", "invitations", { role });
    code.replaceChildren(h("p", { class: "bigcode", dir: "ltr" }, made.code), h("p", {}, t("codeText")));
  }, "second");
  const decide = (link, what, body = {}) => async () => { await call(what === "end" ? "DELETE" : "POST", `relationships/${link.id}${what === "end" ? "" : `/${what}`}`, what === "end" ? undefined : body); await home(); };
  return h("section", { class: "card" }, h("h2", {}, t("people")), links.map((link) => {
    const may = link.role === "caregiver" && link.status === "pending" && h("input", { type: "checkbox", checked: true });
    return h("div", { class: "note" }, h("b", {}, link.member.name), ` (${t(link.role)}${link.member.specialty ? `, ${link.member.specialty}, ${link.member.organization}` : ""}${link.member.verified ? `, ${t("verified")}` : ""}) `, h("span", { class: "tag" }, t(link.status)),
      may && h("div", { class: "field check" }, h("label", {}, may, t("mayConfirm"))),
      h("div", { class: "row" }, link.status === "pending" && [button(t("allow"), () => decide(link, "approve", may ? { may_confirm: may.checked } : {})()), button(t("refuse"), decide(link, "decline"), "second")], link.status === "active" && button(t("stop"), decide(link, "end"), "second")));
  }), h("p", { class: "row" }, t("codeFor"), make("doctor"), make("caregiver")), code);
}

function helpers(links) {
  return [links.some((l) => l.status === "pending") && h("p", { class: "message" }, t("waiting")),
    form(t("joinPatient"), input(t("joinPatient"), "code", { dir: "ltr", autocomplete: "off" }), t("join"), async (data) => { await call("POST", "invitations/use", data); await home(); })];
}

// ---- Sending ----

async function startSubmission(kind, patient, photo, category) {
  const s = await call("POST", "submissions", { client_id: uuid(), kind, ...(patient ? { patient: +patient } : {}) });
  if (photo) {
    show(h("h1", {}, t("reading")), h("div", { class: "wait" }));
    const data = new FormData();
    data.append("category", category);
    data.append("photo", photo, "photo.jpg");
    await call("POST", `submissions/${s.id}/photos`, data);
  }
  await call("POST", `submissions/${s.id}/read`);
  await open(s.id);
}

async function open(id) {
  let s = await call("GET", `submissions/${id}`);
  if (s.status === "pending") s = await call("POST", `submissions/${id}/read`);
  if (s.status === "processing") {
    show(h("h1", {}, t("reading")), h("div", { class: "wait" }), h("p", {}, t("laterRead")), button(t("back"), home, "second"));
    const now = view;
    timer = setTimeout(() => now === view && run(() => open(id)), 1500);
  } else if (s.status === "awaiting_confirmation") await checkPage(s);
  else await sentPage(s);
}

async function pictures(s) {
  const usable = s.photos.filter((p) => !p.deleted_at);
  const files = await Promise.all(usable.map((p) => call("GET", `photos/${p.id}`)));
  return files.map((file) => h("img", { class: "shot", alt: t("photo"), src: URL.createObjectURL(file) }));
}
const label = (field) => language === "ar" ? field.label_ar : field.label_en;
const place = (key, number) => `${key}:${number}`;

async function checkPage(s) {
  const url = `submissions/${s.id}`, shots = await pictures(s);
  const boxes = new Map();
  const own = fields.filter((f) => f.kind === s.kind), extra = s.kind === "measurement" ? [] : fields.filter((f) => f.kind === "measurement" && f.type !== "date");
  let waiting = Promise.resolve(), wrong = false;
  // Changes are saved one after the other, in the order they were made.
  const store = (item) => { waiting = waiting.then(async () => { try { s = await call("PATCH", `${url}/values`, { values: [item] }); wrong = false; mark(); } catch (error) { wrong = true; say(error.message); } }); return waiting; };

  function box(field, number) {
    const o = s.observations.find((x) => x.key === field.key && x.number === number), attributes = { value: o?.value ?? "", dir: ["text", "choice"].includes(field.type) ? null : "ltr", autocomplete: "off" };
    const change = (e) => store({ key: field.key, number, value: e.target.value, checked: true });
    let control;
    if (field.type === "choice") {
      control = h("select", { onchange: change }, h("option", { value: "" }), field.choices.map(([v, en, ar]) => h("option", { value: v, selected: v === o?.value }, language === "ar" ? ar : en)));
    } else {
      const type = { date: "date", time: "time" }[field.type] || "text";
      if (field.type === "duration" && o?.value) attributes.value = `${Math.floor(o.value / 60)}:${String(o.value % 60).padStart(2, "0")}`;
      control = h("input", { type, inputmode: ["integer", "decimal"].includes(field.type) ? "decimal" : null, onchange: change, ...attributes });
    }
    const why = h("p", { class: "wrong", hidden: true }), ok = button("", () => store({ key: field.key, number, checked: true, ...(control.value ? {} : { value: "" }) }), "second");
    const element = h("div", { class: "field" }, h("label", {}, label(field), field.unit ? ` (${field.unit})` : "", control), why, ok);
    boxes.set(place(field.key, number), { element, why, ok, control });
    return element;
  }

  function mark() {
    const missing = new Map(s.problems.missing.map((m) => [place(m.key, m.number), m.reason]));
    for (const [key, { element, why, ok, control }] of boxes) {
      const reason = missing.get(key), [name, number] = key.split(":");
      const o = s.observations.find((x) => x.key === name && x.number === +number);
      element.classList.toggle("ask", Boolean(reason));
      why.hidden = !reason;
      const day = ["apd_date", "capd_date", "measured_on"].includes(name);  // a submission always needs its day
      ok.hidden = !reason || ["in_the_future", "no_reading"].includes(reason) || (day && !control.value);
      if (reason) { why.textContent = t(reason === "not_checked" && o?.flag ? o.flag : reason); ok.textContent = t(control.value ? "right" : "unknown"); }
    }
  }

  function groups(part) {
    const columns = own.filter((f) => f.part === part);
    if (!columns.length) return null;
    const holder = h("div");
    const numbers = [...new Set(s.observations.filter((o) => o.part === part).map((o) => o.number))].sort((a, b) => a - b);
    if (part === "exchange" && !numbers.length) numbers.push(1);
    const add = (n) => holder.append(h("section", { class: "card" }, h("div", { class: "head" }, h("h2", {}, `${t(part)} ${n}`), button(t("remove"), async () => {
      await waiting;
      if (s.observations.some((o) => o.part === part && o.number === n)) s = await call("DELETE", `${url}/values?part=${part}&number=${n}`);
      await checkPage(s);
    }, "plain")), h("div", { class: "values" }, columns.map((f) => box(f, n)))));
    numbers.forEach(add);
    return [holder, button(`${t("add")}: ${t(part)}`, () => { numbers.push((numbers.at(-1) || 0) + 1); add(numbers.at(-1)); mark(); }, "second")];
  }

  const warnings = h("div"), comment = h("textarea", { rows: 2, maxlength: 1000 });
  comment.value = s.comment;
  const failed = s.photos.length > 0 && !s.observations.length;
  const finish = async (seen) => {
    await waiting;
    if (wrong) return;
    if (comment.value !== s.comment) s = await call("PATCH", `${url}/values`, { values: [], comment: comment.value });
    try {
      await call("POST", `${url}/confirm`, { warnings_seen: seen });
      await home();
      say(t("sent"), "");
    } catch (error) {
      if (error.data?.missing) { s.problems.missing = error.data.missing; mark(); }
      if (error.code !== "look_again") { if (error.data?.missing) { say(error.message); return main.querySelector(".ask")?.scrollIntoView({ block: "center" }); } throw error; }
      warnings.replaceChildren(h("div", { class: "message warning", role: "alert" }, h("b", {}, t("look")), h("ul", {}, error.data.warnings.map((w) => {
        const field = fields.find((f) => f.key === w.key);
        return h("li", {}, t(w.code).replace("{f}", field ? `${label(field)}${w.number ? ` (${w.number})` : ""}` : "").replace("{a}", w.worked_out).replace("{b}", w.written));
      })), button(t("sendAnyway"), () => finish(true))));
      warnings.scrollIntoView({ block: "center" });
    }
  };
  show(h("h1", {}, t("check")), h("p", {}, t(failed ? "notRead" : "checkHint")), shots,
    h("section", { class: "card" }, h("div", { class: "values" }, own.filter((f) => f.part === "main").map((f) => box(f, 0)))),
    PARTS.map(groups).flat(), extra.length > 0 && h("details", { class: "card" }, h("summary", {}, t("measurement")), h("div", { class: "values" }, extra.map((f) => box(f, 0)))),
    h("div", { class: "field" }, h("label", {}, t("comment"), comment)), warnings,
    h("div", { class: "row" }, button(t("confirm"), () => finish(false)), button(t("back"), home, "second"),
      s.status === "awaiting_confirmation" && button(t("discard"), async () => { if (confirm(t("discardAsk"))) { await call("DELETE", url); await home(); } }, "plain")));
  mark();
}

async function sentPage(s) {
  const shots = await pictures(s), names = new Map(fields.map((f) => [f.key, f])), asked = s.clarifications.find((c) => !c.answered_at);
  const shown = (o) => { const f = names.get(o.key); return f?.type === "choice" ? f.choices.find((c) => c[0] === o.value)?.[language === "ar" ? 2 : 1] ?? "–" : o.value ? `${o.value} ${o.unit}` : "–"; };
  show(button(t("back"), home, "second"), h("h1", {}, `${t(s.kind)}, ${when(s.date || s.created_at)}`), h("p", {}, h("span", { class: "tag" }, t(`s_${s.status}`))),
    asked && h("section", {}, h("div", { class: "card" }, h("h2", {}, t("question")), h("p", { class: "text" }, asked.question), h("p", { class: "hint" }, asked.doctor.name), button(t("correct"), () => checkPage(s), "second")),
      form(t("answer"), h("div", { class: "field" }, h("textarea", { name: "answer", rows: 3, required: true, maxlength: 1000, "aria-label": t("answer") })), t("sendAnswer"), async (data) => { await call("POST", `submissions/${s.id}/answer`, data); await home(); say(t("sent"), ""); })),
    s.clarifications.filter((c) => c.answered_at).map((c) => h("div", { class: "card" }, h("p", { class: "text" }, c.question), h("p", { class: "text answer" }, c.answer))),
    h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, s.observations.map((o) => h("tr", {}, h("th", { scope: "row" }, `${names.has(o.key) ? label(names.get(o.key)) : o.key}${o.number ? ` (${o.number})` : ""}`), h("td", {}, h("bdi", {}, shown(o)))))))), shots);
}

// ---- Start ----

async function start() {
  document.documentElement.lang = language;
  document.documentElement.dir = language === "ar" ? "rtl" : "ltr";
  document.querySelector("#language").textContent = t("language");
  const leave = document.querySelector("#leave");
  leave.textContent = t("signOut");
  leave.hidden = !tokens;
  if (!tokens) return signInPage();
  [me, fields] = await Promise.all([call("GET", "me"), call("GET", "fields")]);
  if (!["patient", "caregiver"].includes(me.role)) { save("tokens", tokens = null); location.href = "/"; return; }
  await home();
}
document.querySelector("#language").addEventListener("click", () => { save("language", language = language === "ar" ? "en" : "ar"); run(start); });
document.querySelector("#leave").addEventListener("click", () => run(async () => { await call("POST", "account/sign-out"); me = null; save("tokens", tokens = null); await start(); }));
run(start);
