{
  const $ = id => document.getElementById(id), page = $("intake"), form = $("case"), list = $("notes");
  const errors = JSON.parse(page.dataset.errors), samples = JSON.parse(page.dataset.samples), most = Number(page.dataset.most);
  const fill = (text, numbers = {}) => text.replace(/{(\w+)}/g, (_, name) => numbers[name]);
  const words = (code, numbers = {}) => {
    if (numbers.date) numbers = {...numbers, date: new Date(numbers.date).toLocaleDateString(document.documentElement.lang, {dateStyle: "long", timeZone: "UTC"})};
    return fill(errors[code] || errors.broken, numbers);
  };
  let key = crypto.randomUUID?.() || String(Math.random()).slice(2), changed = false, unique = 0;

  // ---------- the list of notes
  const tidy = () => [...list.children].forEach((row, i) => { row.querySelector(".remove").textContent = fill(page.dataset.remove, {number: i + 1}); });
  const addNote = (date = "", text = "") => {
    const row = $("row").content.cloneNode(true).firstElementChild;
    for (const box of row.querySelectorAll("div")) { const input = box.querySelector("input, textarea"); input.id = "note-" + ++unique; box.querySelector("label").htmlFor = input.id; }
    row.querySelector("input").value = date; row.querySelector("textarea").value = text;
    row.querySelector(".remove").onclick = () => {
      const near = row.nextElementSibling || row.previousElementSibling;
      row.remove(); changed = true; tidy(); (near?.querySelector("input") || $("add")).focus();
    };
    list.append(row); tidy(); return row;
  };
  const notes = () => [...list.children].map(row => ({date: row.querySelector("input").value, text: row.querySelector("textarea").value, half: row.querySelector("input").validity.badInput}));
  const dropEmpty = () => [...list.children].forEach((row, i) => { const n = notes()[[...list.children].indexOf(row)]; if (!n.date && !n.text.trim() && !n.half) row.remove(); });

  // ---------- problems appear beside the field they are about
  const clear = () => { page.querySelectorAll(".wrong").forEach(one => one.textContent = ""); page.querySelectorAll("[aria-invalid]").forEach(one => { one.removeAttribute("aria-invalid"); one.removeAttribute("aria-errormessage"); }); };
  const mark = (input, place, text) => {
    place.id ||= "wrong-" + ++unique; place.textContent = text;
    input.setAttribute("aria-invalid", "true"); input.setAttribute("aria-errormessage", place.id); input.focus();
  };
  const say = (code, numbers) => {
    const text = words(code, numbers), row = numbers?.number && list.children[numbers.number - 1];
    if (row) { $("tab-form").click(); const n = notes()[numbers.number - 1]; mark(row.querySelector(code === "future" || (code === "note" && !n.date) ? "input" : "textarea"), row.querySelector(".wrong"), text); }
    else if (code === "date" || code === "reference") mark($(code), $(code + "-wrong"), text);
    else if (code === "synthetic") mark($(code), $("wrong"), text);
    else $("wrong").textContent = text;
  };

  // ---------- samples and pasted lines
  for (const button of page.querySelectorAll("[data-sample]")) button.onclick = () => {
    if (changed && notes().some(n => n.text.trim()) && !confirm(page.dataset.replace)) return;
    clear(); list.replaceChildren(); $("date").value = page.dataset.asked;
    const found = samples.find(one => one.key === button.dataset.sample).notes;
    found.forEach(n => addNote(n.date, n.text)); changed = false;
    $("tab-form").click(); $("said").textContent = fill(page.dataset.imported, {count: found.length});
  };
  const realDate = iso => { const day = new Date(iso + "T00:00:00Z"); return !isNaN(day) && day.toISOString().startsWith(iso); };
  $("import").onclick = () => {
    clear(); const ready = [], box = $("lines"), wrong = $("lines-wrong");
    for (const [i, line] of box.value.split("\n").entries()) if (line.trim()) {
      const found = line.match(/^\s*(\d{4}-\d\d-\d\d)(?!\d)\s*[|,;:\u2013-]?\s*(\S.*?)\s*$/);
      if (!found || !realDate(found[1])) return mark(box, wrong, words("line", {number: i + 1}));
      ready.push(found);
    }
    if (!ready.length) return mark(box, wrong, words("empty"));
    dropEmpty();
    if (list.children.length + ready.length > most) return mark(box, wrong, words("limit", {count: most}));
    ready.forEach(([, date, text]) => addNote(date, text)); box.value = ""; changed = true;
    $("tab-form").click(); $("said").textContent = fill(page.dataset.imported, {count: ready.length}); $("tab-form").focus();
  };

  $("add").onclick = () => { if (list.children.length < most) addNote().querySelector("input").focus(); else $("wrong").textContent = words("limit", {count: most}); };
  page.addEventListener("input", () => { changed = true; });
  window.addEventListener("beforeunload", event => { if (changed && notes().some(n => n.text.trim())) event.preventDefault(); });

  form.onsubmit = async event => {
    event.preventDefault(); clear();
    if ($("lines").value.trim()) { $("tab-lines").click(); return $("import").click(); }     // pasted, but not reviewed yet
    const button = $("go"), label = button.textContent;
    button.disabled = true; button.textContent = button.dataset.busy;
    try {
      const reply = await fetch("/api/cases", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({key, reference: $("reference").value, date: $("date").value, notes: notes(), synthetic: $("synthetic").checked})});
      const data = await reply.json().catch(() => ({}));
      if (reply.ok) { changed = false; return location.assign(location.pathname + "/runs/" + data.id); }
      say(data.code, data.numbers);
    } catch { say("offline"); }
    button.disabled = false; button.textContent = label;
  };
  window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
  addNote();
}
