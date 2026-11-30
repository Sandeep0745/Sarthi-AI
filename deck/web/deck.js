// Sarthi deck: arrow keys, space, PageUp/PageDown, Home/End, click the rail. #n in the URL opens slide n.
(() => {
  const deck = document.getElementById("deck");
  const slides = [...deck.querySelectorAll(".slide")];
  const rail = document.getElementById("rail");
  const count = document.getElementById("count");
  let i = 0;

  slides.forEach((s, k) => {
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-label", `Slide ${k + 1}: ${s.getAttribute("aria-label") || ""}`);
    b.addEventListener("click", () => go(k));
    rail.appendChild(b);
  });

  function fit() {
    const s = Math.min(innerWidth / 1920, innerHeight / 1080);
    deck.style.transform = `scale(${s}) translate(-50%, -50%)`;
    deck.style.transformOrigin = "0 0";
    deck.style.left = "50%"; deck.style.top = "50%";
    deck.style.transform = `translate(-50%, -50%) scale(${s})`;
    deck.style.transformOrigin = "center center";
  }

  function go(n) {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, k) => { s.classList.toggle("is-on", k === i); s.setAttribute("aria-hidden", k === i ? "false" : "true"); });
    [...rail.children].forEach((b, k) => b.classList.toggle("on", k <= i));
    count.textContent = `${i + 1} / ${slides.length}`;
    history.replaceState(null, "", `#${i + 1}`);
  }

  addEventListener("keydown", (e) => {
    if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(e.key)) { e.preventDefault(); go(i + 1); }
    else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(e.key)) { e.preventDefault(); go(i - 1); }
    else if (e.key === "Home") go(0);
    else if (e.key === "End") go(slides.length - 1);
  });
  deck.addEventListener("click", (e) => { if (!e.target.closest("a, button")) go(i + (e.clientX > innerWidth / 3 ? 1 : -1)); });
  addEventListener("resize", fit);
  fit();
  go((parseInt(location.hash.slice(1), 10) || 1) - 1);
})();
