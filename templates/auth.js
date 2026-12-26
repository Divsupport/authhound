{
  const page = document.getElementById("auth"), errors = JSON.parse(page.dataset.errors);
  const field = {email: "email", password: "password", common: "password", terms: "terms", exists: "email", credentials: "password"};
  const words = (code, numbers = {}) => (errors[code] || errors.broken).replace(/{(\w+)}/g, (_, name) => numbers[name]);
  for (const button of page.querySelectorAll(".peek")) button.onclick = () => {
    const input = document.getElementById(button.getAttribute("aria-controls")), show = input.type === "password";
    input.type = show ? "text" : "password"; button.textContent = show ? button.dataset.hide : button.dataset.show;
  };
  for (const form of page.querySelectorAll("form")) form.onsubmit = async event => {
    event.preventDefault();
    const button = form.querySelector("button:not(.peek)"), wrong = form.querySelector(".wrong"), {email, password, terms} = form.elements;
    const say = (code, numbers) => {
      wrong.textContent = words(code, numbers);
      const input = form.elements[field[code]];
      if (input) { input.setAttribute("aria-invalid", "true"); input.focus(); }
    };
    wrong.textContent = ""; for (const input of form.querySelectorAll("[aria-invalid]")) input.removeAttribute("aria-invalid");
    button.disabled = true;
    try {
      const reply = await fetch(form.getAttribute("action"), {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({email: email?.value, password: password?.value, terms: terms?.checked})});
      if (reply.ok) return location.assign(page.dataset.next);
      const {code, numbers} = await reply.json().catch(() => ({}));
      say(code, numbers);
    } catch { say("offline"); }
    button.disabled = false;
  };
}
