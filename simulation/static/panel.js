document.getElementById("reset-demo")?.addEventListener("submit", (event) => {
  const count = event.currentTarget.elements.namedItem("count")?.value ?? "20";
  if (!window.confirm(`Mevcut sipariş, fatura ve gönderiler silinecek. ${count} siparişlik yeni veri seti oluşturulsun mu?`)) {
    event.preventDefault();
  }
});

const orders = document.querySelectorAll("#orders tbody tr");
document.querySelector(".filter input")?.addEventListener("input", (event) => {
  const query = event.target.value.trim();
  let visible = 0;
  for (const row of orders) {
    const [number, customer] = row.cells;
    row.hidden = !number.textContent.toLowerCase().includes(query.toLowerCase()) &&
      !customer.textContent.toLocaleLowerCase("tr").includes(query.toLocaleLowerCase("tr"));
    if (!row.hidden) visible++;
  }
  document.getElementById("list-title").textContent = `${visible} sipariş`;
  document.querySelector(".empty").hidden = visible > 0;
});
