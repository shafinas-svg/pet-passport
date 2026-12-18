const cards = [...document.querySelectorAll(".card")];
const search = document.querySelector("#search");
const filters = document.querySelectorAll(".filter");
let favoritesOnly = false;

function filterCards() {
  const query = search.value.trim().toLocaleLowerCase("ru");
  let visible = 0;
  let favorites = 0;
  for (const card of cards) {
    const marked = card.querySelector("button").getAttribute("aria-pressed") === "true";
    if (marked) favorites++;
    card.hidden = (favoritesOnly && !marked) || !card.dataset.search.toLocaleLowerCase("ru").includes(query);
    if (!card.hidden) visible++;
  }
  document.querySelector("#empty").hidden = visible > 0;
  document.querySelector("#count").textContent = favorites;
}

search?.addEventListener("input", filterCards);
for (const tab of filters) {
  tab.addEventListener("click", () => {
    favoritesOnly = tab.dataset.filter === "favorites";
    for (const item of filters) {
      item.classList.toggle("selected", item === tab);
      item.setAttribute("aria-pressed", String(item === tab));
    }
    filterCards();
  });
}

for (const form of document.querySelectorAll(".favorite")) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector("button");
    const error = document.querySelector("#fetch-error");
    button.disabled = true;
    error.hidden = true;
    try {
      const response = await fetch(form.action, {
        method: "POST", body: new FormData(form), headers: {Accept: "application/json"}
      });
      if (!response.ok) throw new Error(response.status);
      const data = await response.json();
      button.setAttribute("aria-pressed", String(data.favorite));
      filterCards();
    } catch {
      error.hidden = false;
    } finally {
      button.disabled = false;
    }
  });
}

document.querySelector("#print")?.addEventListener("click", () => window.print());
document.querySelector("#open-record")?.addEventListener("click", () => {
  const form = document.querySelector("#record");
  form.hidden = !form.hidden;
  if (!form.hidden) form.querySelector("select").focus();
});
for (const form of document.querySelectorAll("[data-confirm]")) {
  form.addEventListener("submit", event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
}
const file = document.querySelector('input[type="file"]');
file?.addEventListener("change", () => {
  file.setCustomValidity(file.files[0]?.size > 262144 ? "Размер CSV превышает 256 КБ." : "");
  file.reportValidity();
});
