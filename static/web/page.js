// Small helps only: every page works without this file.
document.addEventListener("submit", (event) => {
  const question = event.target.dataset.ask;
  if (question && !confirm(question)) event.preventDefault();
});

function showTip(event) {
  const mark = event.target.closest?.(".hit");
  if (!mark) return;
  const plot = mark.closest(".plot"), tip = plot.querySelector(".tip");
  const box = plot.getBoundingClientRect(), at = mark.getBoundingClientRect();
  tip.textContent = mark.dataset.tip;
  tip.hidden = false;
  const middle = at.left + at.width / 2 - box.left, half = tip.offsetWidth / 2;
  tip.style.left = `${Math.max(0, Math.min(box.width - 2 * half, middle - half))}px`;
}
function hideTip(event) {
  const plot = event.target.closest?.(".plot");
  if (plot) plot.querySelector(".tip").hidden = true;
}
for (const name of ["pointerover", "focusin"]) document.addEventListener(name, showTip);
for (const name of ["pointerout", "focusout"]) document.addEventListener(name, hideTip);
// The tip replaces the browser's own, slower one.
for (const title of document.querySelectorAll(".hit title")) {
  title.parentNode.setAttribute("aria-label", title.textContent);
  title.parentNode.setAttribute("role", "img");
  title.remove();
}
