{
  const report = document.getElementById("report"), copy = document.getElementById("copy");
  if (copy) copy.onclick = async () => {
    const said = document.getElementById("copied");
    try { await navigator.clipboard.writeText(document.getElementById("letter").textContent); said.textContent = said.dataset.yes; }
    catch { said.textContent = said.dataset.no; }
  };
  // still working? ask every few seconds, and show the page again when something changed
  const names = {waiting: "queued", working: "running"};
  const ask = async wait => {
    try {
      const reply = await fetch("/api/jobs/" + report.dataset.id);
      if (reply.ok && names[(await reply.json()).status] !== report.dataset.state) return location.reload();
    } catch { /* no internet for a moment: ask again */ }
    setTimeout(ask, wait, Math.min(wait * 1.2, 8000));
  };
  if (["queued", "running"].includes(report.dataset.state)) setTimeout(ask, 1500, 1500);
}
