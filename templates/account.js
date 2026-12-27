{
  const $ = id => document.getElementById(id), page = $("account"), errors = JSON.parse(page.dataset.errors);
  const words = (code, numbers = {}) => (errors[code] || errors.broken).replace(/{(\w+)}/g, (_, name) => numbers[name]);
  const send = (path, data = {}) => fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
  // one way to run every button: switch it off, do the work, show a problem beside it
  const run = async (button, place, work, input) => {
    const wrong = place.querySelector(".wrong"), good = place.querySelector(".good");
    if (wrong) wrong.textContent = ""; if (good) good.textContent = "";
    place.querySelectorAll("[aria-invalid]").forEach(one => one.removeAttribute("aria-invalid"));
    button.disabled = true;
    try {
      const reply = await work();
      if (!reply.ok) {
        const {code, numbers} = await reply.json().catch(() => ({}));
        wrong.textContent = words(code, numbers);
        const field = input?.(code); if (field) { field.setAttribute("aria-invalid", "true"); field.focus(); }
      }
    } catch { if (wrong) wrong.textContent = words("offline"); }
    button.disabled = false;
  };
  const home = reply => { if (reply.ok) location.assign(page.dataset.home); return reply; };

  $("out").onclick = () => send("/api/logout").then(home);
  if ($("billing")) $("billing").onclick = () => run($("billing"), $("billing").closest("section"), async () => {
    const reply = await send("/api/pay");
    if (!reply.ok) return {ok: false, json: async () => ({code: "billing"})};
    location.assign((await reply.json()).url); return reply;
  });
  // "Choose Professional" on the home page: go straight on to the payment page, once
  if (new URLSearchParams(location.search).has("upgrade")) {
    history.replaceState(null, "", location.pathname);       // so the Back button does not start it again
    if ($("billing")?.hasAttribute("data-buy")) $("billing").click();
  }
  const form = $("password");
  if (form) form.onsubmit = event => {
    event.preventDefault();
    run(form.querySelector("button"), form, async () => {
      const reply = await send("/api/password", {password: $("now").value, new: $("fresh").value});
      if (reply.ok) { $("now").value = $("fresh").value = ""; form.querySelector(".good").textContent = form.dataset.done; }
      return reply;
    }, code => ({wrong: $("now"), password: $("fresh"), common: $("fresh")})[code]);
  };
  $("export").onclick = event => {
    event.preventDefault();
    const link = $("export"), place = link.closest("section"), good = place.querySelector(".good");
    if (link.disabled) return;
    run(link, place, async () => {
      good.textContent = link.dataset.busy;
      const reply = await fetch("/api/export").catch(error => { good.textContent = ""; throw error; });
      good.textContent = "";
      if (reply.ok) {
        const file = document.createElement("a"); file.href = URL.createObjectURL(await reply.blob()); file.download = link.download;
        file.click(); setTimeout(() => URL.revokeObjectURL(file.href), 60000); good.textContent = link.dataset.done;
      }
      return reply;
    });
  };
  const open = yes => { $("delete").hidden = !yes; $("leave").hidden = yes; $("leave").setAttribute("aria-expanded", yes); (yes ? $("sure") || $("stay") : $("leave")).focus(); };
  $("leave").onclick = () => open(true); $("stay").onclick = () => open(false);
  $("delete").onsubmit = event => {
    event.preventDefault();
    run($("delete").querySelector(".danger"), $("delete"), () => send("/api/delete-me", {password: $("sure")?.value}).then(home), code => code === "wrong" && $("sure"));
  };
  for (const one of document.querySelectorAll(".log time")) one.textContent = new Date(one.dateTime).toLocaleString(document.documentElement.lang, {dateStyle: "medium", timeStyle: "short"});
}
