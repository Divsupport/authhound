{
  const tabs = [...document.querySelectorAll("[role=tab]")];
  const pick = tab => tabs.forEach(one => {
    const on = one === tab;
    one.setAttribute("aria-selected", on); one.tabIndex = on ? 0 : -1;
    document.getElementById(one.getAttribute("aria-controls")).hidden = !on;
  });
  tabs.forEach((tab, i) => {
    tab.onclick = () => pick(tab);
    tab.onkeydown = event => {
      const step = {ArrowRight: 1, ArrowLeft: -1}[event.key] * (document.dir === "rtl" ? -1 : 1);
      if (step) { const next = tabs[(i + step + tabs.length) % tabs.length]; next.focus(); pick(next); }
    };
  });
  const drops = [...document.querySelectorAll("details.drop")];
  document.addEventListener("click", event => drops.forEach(one => { if (!one.contains(event.target) || event.target.closest(".drop > div a")) one.open = false; }));
  document.addEventListener("keydown", event => { if (event.key === "Escape") drops.forEach(one => { if (one.open) { one.open = false; one.querySelector("summary").focus(); } }); });
}
