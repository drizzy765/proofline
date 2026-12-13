(() => {
  const live = document.querySelector('input[name="mode"][value="live"]');
  const pass = document.getElementById("passcode-field");
  if (live instanceof HTMLInputElement && pass instanceof HTMLElement) {
    const sync = () => {
      const checked = document.querySelector('input[name="mode"][value="live"]');
      pass.hidden = !(checked instanceof HTMLInputElement && checked.checked);
    };
    document.querySelectorAll('input[name="mode"]').forEach((el) => {
      el.addEventListener("change", sync);
    });
    sync();
  }

  const btn = document.querySelector(".menu-btn");
  const nav = document.querySelector(".nav");
  if (!(btn instanceof HTMLButtonElement) || !(nav instanceof HTMLElement)) {
    return;
  }

  function close() {
    nav.classList.remove("is-open");
    btn.setAttribute("aria-expanded", "false");
    btn.focus();
  }

  btn.addEventListener("click", () => {
    const open = nav.classList.toggle("is-open");
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    if (!open) {
      btn.focus();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && nav.classList.contains("is-open")) {
      close();
    }
  });

  document.addEventListener("pointerdown", (event) => {
    if (!nav.classList.contains("is-open")) {
      return;
    }
    const target = event.target;
    if (!(target instanceof Node)) {
      return;
    }
    if (nav.contains(target) || btn.contains(target)) {
      return;
    }
    close();
  });
})();
