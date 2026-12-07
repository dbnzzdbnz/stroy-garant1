(() => {
  "use strict";
  const root = document.querySelector("[data-portfolio-grid]");
  if (!root) return;
  const cards = Array.from(root.querySelectorAll("[data-portfolio-item]"));
  const dialog = document.querySelector("[data-portfolio-dialog]");
  const largeImage = dialog && dialog.querySelector("[data-portfolio-view-image]");
  const counter = dialog && dialog.querySelector("[data-portfolio-counter]");
  const closeButton = dialog && dialog.querySelector("[data-portfolio-close]");
  const previousButton = dialog && dialog.querySelector("[data-portfolio-prev]");
  const nextButton = dialog && dialog.querySelector("[data-portfolio-next]");
  const swipeArea = dialog && dialog.querySelector("[data-portfolio-swipe]");
  if (!cards.length || !dialog || !largeImage || !counter ||
      !closeButton || !previousButton || !nextButton || !swipeArea ||
      typeof dialog.showModal !== "function") return;

  let currentIndex = 0;
  let pointerStart = null;

  function setCurrent(index) {
    currentIndex = (index + cards.length) % cards.length;
    const thumbnail = cards[currentIndex].querySelector("img");
    if (!thumbnail) return;
    largeImage.src = thumbnail.currentSrc || thumbnail.src;
    largeImage.alt = thumbnail.alt || ("Фотография выполненной работы " + (currentIndex + 1));
    counter.textContent = String(currentIndex + 1) + " / " + String(cards.length);
  }

  function openAt(index) {
    setCurrent(index);
    if (!dialog.open) dialog.showModal();
    closeButton.focus({ preventScroll: true });
  }
  function close() { if (dialog.open) dialog.close(); }
  function previous() { setCurrent(currentIndex - 1); }
  function next() { setCurrent(currentIndex + 1); }

  cards.forEach((card, index) => card.addEventListener("click", () => openAt(index)));
  closeButton.addEventListener("click", close);
  previousButton.addEventListener("click", previous);
  nextButton.addEventListener("click", next);
  dialog.addEventListener("click", (event) => { if (event.target === dialog) close(); });
  dialog.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") { event.preventDefault(); previous(); }
    else if (event.key === "ArrowRight") { event.preventDefault(); next(); }
  });
  swipeArea.addEventListener("dragstart", (event) => event.preventDefault());
  swipeArea.addEventListener("pointerdown", (event) => {
    if (!event.isPrimary || event.button !== 0) return;
    pointerStart = { x: event.clientX, y: event.clientY, id: event.pointerId };
    try { swipeArea.setPointerCapture(event.pointerId); } catch (_) {}
  });
  swipeArea.addEventListener("pointerup", (event) => {
    if (!pointerStart || event.pointerId !== pointerStart.id) return;
    const deltaX = event.clientX - pointerStart.x;
    const deltaY = event.clientY - pointerStart.y;
    pointerStart = null;
    if (Math.abs(deltaX) >= 55 && Math.abs(deltaX) > Math.abs(deltaY) * 1.2) {
      if (deltaX < 0) next(); else previous();
    }
  });
  swipeArea.addEventListener("pointercancel", () => { pointerStart = null; });
  swipeArea.addEventListener("lostpointercapture", () => { pointerStart = null; });
})();
