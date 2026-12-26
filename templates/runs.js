{
  const status = document.getElementById("status");
  if (status) status.onchange = () => status.form.requestSubmit();
  // show times in the reader's own time zone
  const local = () => { for (const one of document.querySelectorAll("#list time")) one.textContent = new Date(one.dateTime).toLocaleString(document.documentElement.lang, {dateStyle: "medium", timeStyle: "short"}); };
  // while a case is still working, bring in the new list without touching the search box
  const refresh = async () => {
    if (!document.querySelector("[data-busy]")) return;
    try {
      const reply = await fetch(location.href), fresh = reply.ok && !reply.redirected && new DOMParser().parseFromString(await reply.text(), "text/html").getElementById("list");
      const list = document.getElementById("list");
      if (fresh && !list.contains(document.activeElement)) { list.replaceWith(document.adoptNode(fresh)); local(); }
    } catch { /* no internet for a moment: try again */ }
    setTimeout(refresh, 4000);
  };
  local(); setTimeout(refresh, 3000);
}
