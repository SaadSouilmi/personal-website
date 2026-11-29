(() => {
  if (!window.katex) return;
  for (const math of document.querySelectorAll("article math")) {
    const tex = math.querySelector('annotation[encoding="application/x-tex"]')?.textContent;
    if (!tex) continue;
    const rendered = document.createElement("span");
    try {
      window.katex.render(tex, rendered, {
        displayMode: math.getAttribute("display") === "block",
        output: "htmlAndMathml",
        throwOnError: true,
      });
    } catch (error) {
      console.warn("Could not typeset equation:", tex, error);
      continue;
    }
    math.replaceWith(rendered);
  }
})();
