const form = document.querySelector("#statement-form");
const status = document.querySelector("#status");
const totalRows = document.querySelector("#total-rows");
const inflowCount = document.querySelector("#inflow-count");
const outflowCount = document.querySelector("#outflow-count");
const rowSummary = document.querySelector("#row-summary");
const template = document.querySelector("#rule-template");
const salaryControl = document.querySelector("#salary-control");
const preview = document.querySelector("#preview");
const previewRows = document.querySelector("#preview-rows");
const previewSummary = document.querySelector("#preview-summary");
const downloadPreview = document.querySelector("#download-preview");
const endingBalanceMonths = document.querySelector("#ending-balance-months");
const priceStatus = document.querySelector("#price-status");
const refreshPrices = document.querySelector("#refresh-prices");
const priceCategories = document.querySelector("#price-categories");
const priceDescription = document.querySelector("#price-description");
const priceDirection = document.querySelector("#price-direction");
const priceOccurrences = document.querySelector("#price-occurrences");
const addPriceRule = document.querySelector("#add-price-rule");
const priceRulesContainer = document.querySelector("#price-rules");
let approvedPreview = null;
let priceRules = [];
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function setStartToFirstOfMonth() {
  const startDate = form.elements.start_date;
  if (!startDate.value) return;
  const selected = new Date(`${startDate.value}T00:00:00`);
  selected.setDate(1);
  startDate.value = `${selected.getFullYear()}-${String(selected.getMonth() + 1).padStart(2, "0")}-01`;
}

function statementMonths() {
  const start = form.elements.start_date.value ? new Date(`${form.elements.start_date.value}T00:00:00`) : null;
  const end = form.elements.end_date.value ? new Date(`${form.elements.end_date.value}T00:00:00`) : null;
  if (!start || !end || end < start) return [];
  const result = [];
  let year = start.getFullYear();
  let month = start.getMonth();
  while (year < end.getFullYear() || (year === end.getFullYear() && month <= end.getMonth())) {
    result.push({ year, month: month + 1, label: `${months[month]} ${year}` });
    month += 1;
    if (month === 12) { month = 0; year += 1; }
  }
  return result;
}

function syncEndingBalanceControls() {
  ["inflow", "outflow"].forEach((direction) => {
    const enabled = form.elements[`show_${direction}_ending_balances`].checked;
    const amount = form.elements[`${direction}_ending_balance`];
    amount.disabled = !enabled;
    amount.required = enabled;
  });
  endingBalanceMonths.querySelectorAll(".ending-balance-month").forEach((target) => {
    const enabled = target.querySelector(".ending-balance-enabled").checked;
    const amount = target.querySelector(".ending-balance-amount");
    amount.disabled = !enabled;
    amount.required = enabled;
  });
}

function renderMonthlyEndingBalances() {
  const current = new Map([...endingBalanceMonths.querySelectorAll(".ending-balance-month")].map((target) => [
    target.dataset.key,
    { enabled: target.querySelector(".ending-balance-enabled").checked, amount: target.querySelector(".ending-balance-amount").value },
  ]));
  endingBalanceMonths.replaceChildren(...statementMonths().map(({ year, month, label }) => {
    const key = `${year}-${month}`;
    const saved = current.get(key);
    const target = document.createElement("div");
    target.className = "ending-balance-month";
    target.dataset.key = key;
    target.dataset.year = year;
    target.dataset.month = month;
    target.innerHTML = `<label class="toggle"><input class="ending-balance-enabled" type="checkbox"><span>${label}</span></label><label>Ending balance (₦)<input class="ending-balance-amount" type="number" min="0" step="0.01" placeholder="0.00"></label>`;
    target.querySelector(".ending-balance-enabled").checked = saved?.enabled || false;
    target.querySelector(".ending-balance-amount").value = saved?.amount || "";
    return target;
  }));
  syncEndingBalanceControls();
}

endingBalanceMonths.addEventListener("change", (event) => {
  if (event.target.matches(".ending-balance-enabled")) syncEndingBalanceControls();
});
form.elements.show_inflow_ending_balances.addEventListener("change", syncEndingBalanceControls);
form.elements.show_outflow_ending_balances.addEventListener("change", syncEndingBalanceControls);
renderMonthlyEndingBalances();

async function loadPriceStatus() {
  try {
    const response = await fetch("/api/prices/status");
    if (!response.ok) throw new Error("Price status is unavailable.");
    const result = await response.json();
    const date = result.last_scraped ? new Date(result.last_scraped).toLocaleString() : "never";
    priceStatus.textContent = result.total ? `${result.total} products in database · Last updated: ${date}` : "No price data — click Refresh to scrape.";
    form.elements.use_scraped_prices.checked = result.total > 0;
    const categories = Object.entries(result.by_category || {});
    const samples = await Promise.all(categories.map(async ([category]) => {
      const products = await fetch(`/api/prices/products?category=${encodeURIComponent(category)}&limit=2`).then((response) => response.ok ? response.json() : []);
      return [category, products.map((product) => product.product_name).join(", ") || "—"];
    }));
    const sampleByCategory = new Map(samples);
    priceCategories.replaceChildren(...categories.map(([category, count]) => {
      const row = document.createElement("tr");
      [category, count, sampleByCategory.get(category)].forEach((value) => { const cell = document.createElement("td"); cell.textContent = value; row.append(cell); });
      return row;
    }));
    return result.total;
  } catch (_) {
    priceStatus.textContent = "Price data is unavailable; statements will use the standard narrations.";
    return 0;
  }
}

refreshPrices.addEventListener("click", async () => {
  refreshPrices.disabled = true;
  priceStatus.textContent = "Scraping marketplace prices in the background…";
  try {
    const response = await fetch("/api/prices/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ search_terms: priceRules.map((rule) => rule.description) }),
    });
    if (!response.ok) throw new Error("Could not start the price refresh.");
    const initialTotal = await loadPriceStatus();
    let attempts = 0;
    const timer = setInterval(async () => {
      attempts += 1;
      const total = await loadPriceStatus();
      if (total > initialTotal || attempts >= 24) { clearInterval(timer); refreshPrices.disabled = false; }
    }, 5000);
  } catch (error) { priceStatus.textContent = error.message; refreshPrices.disabled = false; }
});

loadPriceStatus();

function renderPriceRules() {
  priceRulesContainer.replaceChildren(...priceRules.map((rule, index) => {
    const entry = document.createElement("div");
    entry.className = "price-rule";
    const flow = rule.direction === "inflow" ? "Inflow — customer sales" : "Outflow — restocking";
    entry.innerHTML = `<strong></strong><span></span><span>${rule.occurrences_per_month} time(s) each month</span><button class="remove" type="button" aria-label="Remove ${rule.description}">×</button>`;
    entry.querySelector("strong").textContent = rule.description;
    entry.querySelector("span").textContent = flow;
    entry.querySelector("button").addEventListener("click", () => {
      priceRules.splice(index, 1);
      renderPriceRules();
      hidePreview();
      updateAllocation();
    });
    return entry;
  }));
}

addPriceRule.addEventListener("click", () => {
  const description = priceDescription.value.trim();
  const occurrences_per_month = Number(priceOccurrences.value);
  if (description.length < 2) { status.textContent = "Enter at least two characters for the item to search."; return; }
  if (!Number.isInteger(occurrences_per_month) || occurrences_per_month < 1 || occurrences_per_month > 31) { status.textContent = "Times each month must be between 1 and 31."; return; }
  priceRules.push({ description, direction: priceDirection.value, occurrences_per_month });
  priceDescription.value = "";
  priceOccurrences.value = "1";
  renderPriceRules();
  hidePreview();
  updateAllocation();
  // Adding an item immediately starts a targeted marketplace search.  The
  // Refresh button can still be used later to update all selected items.
  refreshPrices.click();
});

function setSalaryDay(enabled) {
  salaryControl.innerHTML = enabled
    ? `<label>Salary day<select name="salary_day"><option value="20">20th</option><option value="25" selected>25th</option><option value="28">28th</option></select></label><label>Salary description<input name="salary_description" value="Salary" maxlength="250" required></label><button id="remove-salary" class="small secondary" type="button">Remove salary</button>`
    : `<button id="add-salary" class="small" type="button">+ Add salary day</button>`;
  salaryControl.querySelector("button").addEventListener("click", () => {
    hidePreview();
    setSalaryDay(!enabled);
    updateAllocation();
  });
}

setSalaryDay(false);

function addRule(kind, values) {
  const rule = template.content.firstElementChild.cloneNode(true);
  rule.querySelector(".rule-narration").value = values.narration;
  rule.querySelector(".rule-amount").value = values.amount;
  rule.querySelector(".rule-occurrences").value = values.occurrences_per_month;
  rule.querySelector(".month-checks").replaceChildren(...months.map((label, index) => {
    const month = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = index + 1;
    checkbox.checked = values.months.includes(index + 1);
    month.append(checkbox, document.createTextNode(label));
    return month;
  }));
  rule.querySelector(".remove").addEventListener("click", () => {
    hidePreview();
    const container = rule.parentElement;
    if (container.children.length > 1) {
      rule.remove();
      updateAllocation();
    }
    else status.textContent = "Keep at least one rule for each direction.";
  });
  document.querySelector(`#${kind}-rules`).append(rule);
}

addRule("inflow", { narration: "Ft from {name}", amount: 10000, months: months.map((_, index) => index + 1), occurrences_per_month: 1 });
addRule("outflow", { narration: "Ft to {name}", amount: 5000, months: months.map((_, index) => index + 1), occurrences_per_month: 1 });

document.querySelectorAll("[data-add]").forEach((button) => button.addEventListener("click", () => {
  hidePreview();
  const kind = button.dataset.add;
  addRule(kind, kind === "inflow"
    ? { narration: "Ft from {name}", amount: 10000, months: months.map((_, index) => index + 1), occurrences_per_month: 1 }
    : { narration: "Ft to {name}", amount: 5000, months: months.map((_, index) => index + 1), occurrences_per_month: 1 });
  updateAllocation();
}));

function calendarDaysInRange(year, month, start, end) {
  const first = new Date(year, month - 1, 1);
  const last = new Date(year, month, 0);
  const from = first > start ? first : start;
  const to = last < end ? last : end;
  return from <= to;
}

function rowCost(narration, amount, direction) {
  const text = narration.trim().toLowerCase();
  const isSalary = text.startsWith("salary");
  let count = 1;
  if (form.elements.stamp_duty_enabled.checked && (isSalary || text.startsWith("ft from")) && amount >= 10000) count += 1;
  if (form.elements.sms_enabled.checked && (isSalary || text.startsWith("ft from") || text.startsWith("ft to"))) count += 1;
  if (form.elements.transfer_charge_enabled.checked && text.startsWith("ft to")) count += 1;
  return count;
}

function automaticRowCost(direction) {
  return rowCost(direction === "inflow" ? "Ft from {name}" : "Ft to {name}", direction === "inflow" ? 10000 : 5000, direction);
}

function configuredRowCount() {
  const start = form.elements.start_date.value ? new Date(`${form.elements.start_date.value}T00:00:00`) : null;
  const end = form.elements.end_date.value ? new Date(`${form.elements.end_date.value}T00:00:00`) : null;
  if (!start || !end || end < start) return { scheduled: 0, salary: 0 };
  let scheduled = 0;
  for (const rule of document.querySelectorAll("#inflow-rules .rule, #outflow-rules .rule")) {
    const occurrences = Number(rule.querySelector(".rule-occurrences").value) || 0;
    const direction = rule.closest("#inflow-rules") ? "inflow" : "outflow";
    const cost = rowCost(rule.querySelector(".rule-narration").value, Number(rule.querySelector(".rule-amount").value), direction);
    const selectedMonths = [...rule.querySelectorAll(".month-checks input:checked")].map((input) => Number(input.value));
    for (let year = start.getFullYear(); year <= end.getFullYear(); year += 1) {
      for (const month of selectedMonths) {
        if (calendarDaysInRange(year, month, start, end)) scheduled += occurrences * cost;
      }
    }
  }
  for (const rule of priceRules) {
    const cost = rowCost(rule.direction === "inflow" ? "Ft from price item" : "Ft to price item", 10000, rule.direction);
    let year = start.getFullYear();
    let month = start.getMonth() + 1;
    while ((year < end.getFullYear()) || (year === end.getFullYear() && month <= end.getMonth())) {
      if (calendarDaysInRange(year, month, start, end)) scheduled += rule.occurrences_per_month * cost;
      month += 1;
      if (month === 13) { year += 1; month = 1; }
    }
  }
  let salary = 0;
  if (form.elements.salary_day) {
    const salaryDay = Number(form.elements.salary_day.value);
    for (let year = start.getFullYear(); year <= end.getFullYear(); year += 1) {
      for (let month = 1; month <= 12; month += 1) {
        const candidate = new Date(year, month - 1, salaryDay);
        if (candidate >= start && candidate <= end) salary += rowCost("Salary", 500000, "inflow");
      }
    }
  }
  return { scheduled, salary };
}

function nearestAllocation(remaining, preferredInflow) {
  const inflowCost = automaticRowCost("inflow");
  const outflowCost = automaticRowCost("outflow");
  let best = null;
  for (let inflow = 0; inflow <= remaining; inflow += inflowCost) {
    const outflow = remaining - inflow;
    if (outflow % outflowCost === 0 && (!best || Math.abs(inflow - preferredInflow) < Math.abs(best - preferredInflow))) best = inflow;
  }
  return best;
}

function updateAllocation(changed) {
  const total = Number(totalRows.value) || 0;
  const { scheduled, salary } = configuredRowCount();
  const remaining = Math.max(0, total - scheduled - salary);
  const requestedInflow = changed === "outflow" ? remaining - (Number(outflowCount.value) || 0)
    : changed === "total" ? Math.ceil(remaining / 2) : Number(inflowCount.value) || 0;
  const inflow = nearestAllocation(remaining, Math.max(0, Math.min(requestedInflow, remaining)));
  const overflow = Math.max(0, scheduled + salary - total);
  if (inflow === null && !overflow) {
    rowSummary.textContent = `The selected charge settings cannot make exactly ${remaining} remaining rows. Change the total or charge settings.`;
    return;
  }
  inflowCount.value = inflow || 0;
  outflowCount.value = remaining - (inflow || 0);
  rowSummary.textContent = overflow
    ? `${scheduled} scheduled rows + ${salary} salary rows already exceed your total by ${overflow}. Increase Total statement rows or remove entries.`
    : `${total} statement rows: ${scheduled} scheduled rows + ${salary} salary rows + ${Number(inflowCount.value)} automatic money-in rows + ${Number(outflowCount.value)} automatic money-out rows.`;
}

totalRows.addEventListener("input", () => updateAllocation("total"));
inflowCount.addEventListener("input", () => updateAllocation("inflow"));
outflowCount.addEventListener("input", () => updateAllocation("outflow"));
form.addEventListener("input", (event) => {
  if (event.target.matches(".rule-occurrences, .rule-amount, .rule-narration, .month-checks input") || ["start_date", "end_date", "salary_day"].includes(event.target.name)) updateAllocation();
});

form.elements.start_date.addEventListener("change", setStartToFirstOfMonth);
form.addEventListener("change", (event) => {
  if (["start_date", "end_date"].includes(event.target.name)) renderMonthlyEndingBalances();
  if (event.target.matches(".rule-occurrences, .rule-amount, .rule-narration, .month-checks input") || ["start_date", "end_date", "salary_day", "sms_enabled", "stamp_duty_enabled", "transfer_charge_enabled"].includes(event.target.name)) updateAllocation();
});

updateAllocation();

function rulesFor(kind) {
  return [...document.querySelectorAll(`#${kind}-rules .rule`)].map((rule) => ({
    narration: rule.querySelector(".rule-narration").value.trim(),
    amount: Number(rule.querySelector(".rule-amount").value),
    occurrences_per_month: Number(rule.querySelector(".rule-occurrences").value),
    months: [...rule.querySelectorAll(".month-checks input:checked")].map((input) => Number(input.value)),
  }));
}

function money(value) {
  return Number(value || 0).toLocaleString("en-NG", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function hidePreview() {
  approvedPreview = null;
  preview.hidden = true;
}

function showPreview(result, request) {
  approvedPreview = { result, request };
  const allocation = result.summary.allocation;
  if (allocation) {
    inflowCount.value = allocation.automatic_inflow_rows;
    outflowCount.value = allocation.automatic_outflow_rows;
    rowSummary.textContent = `${request.total_rows} statement rows: ${allocation.scheduled_and_salary_rows} scheduled/salary rows + ${allocation.automatic_inflow_rows} automatic money-in rows + ${allocation.automatic_outflow_rows} automatic money-out rows.`;
  }
  previewSummary.textContent = `${result.summary.rows} total rows · ${money(result.summary.total_credit)} total credit · ${money(result.summary.total_debit)} total debit · closing balance ${money(result.summary.closing_balance)}`;
  previewRows.replaceChildren(...result.transactions.map((row) => {
    const tr = document.createElement("tr");
    [row.transaction_date, row.narration, row.reference, money(row.debit), money(row.credit), money(row.ending_balance_value ?? row.running_balance)].forEach((value) => {
      const td = document.createElement("td"); td.textContent = value; tr.append(td);
    });
    const selected = document.createElement("input");
    selected.type = "checkbox";
    selected.checked = Boolean(row.show_ending_balance);
    selected.setAttribute("aria-label", `Show ending balance for ${row.reference} in the file`);
    selected.addEventListener("change", () => { row.show_ending_balance = selected.checked; });
    const selectCell = document.createElement("td");
    selectCell.className = "preview-select";
    selectCell.append(selected);
    tr.append(selectCell);
    return tr;
  }));
  preview.hidden = false;
  preview.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector("button[type=submit]");
  const fields = Object.fromEntries(new FormData(form));
  const data = {
    ...fields,
    opening_balance: Number(fields.opening_balance), total_rows: Number(fields.total_rows),
    inflow_count: Number(fields.inflow_count), outflow_count: Number(fields.outflow_count),
    salary_enabled: Boolean(form.elements.salary_day), sms_enabled: form.elements.sms_enabled.checked,
    stamp_duty_enabled: form.elements.stamp_duty_enabled.checked, transfer_charge_enabled: form.elements.transfer_charge_enabled.checked,
    show_inflow_ending_balances: form.elements.show_inflow_ending_balances.checked,
    show_outflow_ending_balances: form.elements.show_outflow_ending_balances.checked,
    inflow_ending_balance: form.elements.show_inflow_ending_balances.checked ? Number(form.elements.inflow_ending_balance.value) : null,
    outflow_ending_balance: form.elements.show_outflow_ending_balances.checked ? Number(form.elements.outflow_ending_balance.value) : null,
    use_scraped_prices: form.elements.use_scraped_prices.checked,
    price_rules: priceRules,
    monthly_ending_balances: [...endingBalanceMonths.querySelectorAll(".ending-balance-month")]
      .filter((target) => target.querySelector(".ending-balance-enabled").checked)
      .map((target) => ({
        year: Number(target.dataset.year), month: Number(target.dataset.month),
        amount: Number(target.querySelector(".ending-balance-amount").value),
      })),
    inflow_rules: rulesFor("inflow"), outflow_rules: rulesFor("outflow"),
  };
  delete data.salary_day;
  if (data.salary_enabled) data.salary_day = Number(fields.salary_day);
  if (!data.seed) delete data.seed;
  button.disabled = true;
  status.textContent = "Building your statement preview…";
  try {
    const endpoint = location.protocol === "file:" ? "http://127.0.0.1:8000/statement/preview" : "/statement/preview";
    const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
    if (!response.ok) { const error = await response.json(); throw new Error(error.message || error.detail || "Statement generation failed."); }
    showPreview(await response.json(), data);
    status.textContent = "Preview ready. Review it, then download this exact statement.";
  } catch (error) { status.textContent = error.message; }
  finally { button.disabled = false; }
});

form.addEventListener("input", hidePreview);
form.addEventListener("change", hidePreview);

downloadPreview.addEventListener("click", async () => {
  if (!approvedPreview) return;
  const button = downloadPreview;
  button.disabled = true;
  status.textContent = "Downloading the approved preview…";
  try {
    const { request, result } = approvedPreview;
    const endpoint = location.protocol === "file:" ? "http://127.0.0.1:8000/statement/export" : "/statement/export";
    const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request, transactions: result.transactions }) });
    if (!response.ok) { const error = await response.json(); throw new Error(error.message || error.detail || "Statement export failed."); }
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = Object.assign(document.createElement("a"), { href: objectUrl, download: `${request.customer_name.trim().replaceAll(" ", "_")}_statement.xlsx` });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    status.textContent = "Your approved statement has been downloaded.";
  } catch (error) { status.textContent = error.message; }
  finally { button.disabled = false; }
});
