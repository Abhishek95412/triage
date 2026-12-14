/* Client-side finding filters; all filtering is repeated from the stored scan result. */
document.addEventListener("DOMContentLoaded", () => {
  const table = document.getElementById("findings-table");
  if (!table) return;
  const search = document.getElementById("finding-search");
  const type = document.getElementById("type-filter");
  const date = document.getElementById("date-filter");
  const folder = document.getElementById("folder-filter");
  const rows = [...table.querySelectorAll("tbody tr[data-name]")];
  const apply = () => {
    const query = search.value.trim().toLowerCase();
    const selectedType = type.value;
    const startDate = date.value;
    const folderQuery = folder.value.trim().toLowerCase();
    rows.forEach((row) => {
      const visible =
        (!query || row.dataset.name.includes(query) || row.dataset.path.includes(query)) &&
        (!selectedType || row.dataset.category === selectedType) &&
        (!startDate || row.dataset.modified >= startDate) &&
        (!folderQuery || row.dataset.path.includes(folderQuery));
      row.hidden = !visible;
    });
  };
  [search, type, date, folder].forEach((input) => input.addEventListener("input", apply));
});
