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
const priceDescription = document.querySelector("#price-description");
const priceAppearance = document.querySelector("#price-appearance");
const priceInflowOccurrences = document.querySelector("#price-inflow-occurrences");
const priceOutflowOccurrences = document.querySelector("#price-outflow-occurrences");
const addInflowPriceRule = document.querySelector("#add-inflow-price-rule");
const addOutflowPriceRule = document.querySelector("#add-outflow-price-rule");
const priceRulesContainer = document.querySelector("#price-rules");
let approvedPreview = null;
let priceRules = [];
const priceCategoryLabels = new Map();
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const priceAppearances = [
  ["business-restocking", "Business restocking"],
  ["business-expenses", "Business expenses"],
  ["purchase", "Purchase"],
];

priceAppearance.replaceChildren(new Option("Choose a transaction type", "", true, true), ...priceAppearances.map(([value, label]) => new Option(label, value)));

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
    result.categories.forEach((category) => priceCategoryLabels.set(category.key, category.label));
    priceDescription.replaceChildren(new Option("Choose a category", "", true, true), ...result.categories.map((category) => new Option(category.label, category.key)));
    return result.total;
  } catch (_) {
    priceDescription.replaceChildren(new Option("Price categories unavailable", "", true, true));
    return 0;
  }
}

loadPriceStatus();

function renderPriceRules() {
  priceRulesContainer.replaceChildren(...priceRules.map((rule, index) => {
    const entry = document.createElement("div");
    entry.className = "price-rule";
    const flow = rule.direction === "inflow" ? "Inflow" : "Outflow";
    entry.innerHTML = `<strong></strong><span></span><span></span><span>${rule.occurrences_per_month} time(s) each month</span><button class="remove" type="button" aria-label="Remove ${rule.description}">×</button>`;
    entry.querySelector("strong").textContent = priceCategoryLabels.get(rule.description) || rule.description;
    entry.querySelector("span").textContent = flow;
    entry.querySelectorAll("span")[1].textContent = rule.direction === "inflow" ? "Price category" : priceAppearances.find(([value]) => value === rule.appearance)?.[1] || rule.appearance;
    entry.querySelector("button").addEventListener("click", () => {
      priceRules.splice(index, 1);
      renderPriceRules();
      hidePreview();
      updateAllocation();
    });
    return entry;
  }));
}

function addPriceRule(direction) {
  const description = priceDescription.value;
  const occurrences_per_month = Number((direction === "inflow" ? priceInflowOccurrences : priceOutflowOccurrences).value);
  if (!description) { status.textContent = "Choose a price category."; return; }
  if (!Number.isInteger(occurrences_per_month) || occurrences_per_month < 1 || occurrences_per_month > 31) { status.textContent = "Times each month must be between 1 and 31."; return; }
  const appearance = direction === "inflow" ? "customer-sales" : priceAppearance.value;
  if (direction === "outflow" && !appearance) { status.textContent = "Choose a transaction type for the outflow."; return; }
  if (priceRules.some((rule) => rule.description === description && rule.direction === direction)) {
    status.textContent = "This category is already scheduled for that flow. Change its monthly count instead of adding it again.";
    return;
  }
  priceRules.push({ description, direction, appearance, occurrences_per_month });
  (direction === "inflow" ? priceInflowOccurrences : priceOutflowOccurrences).value = "1";
  renderPriceRules();
  hidePreview();
  updateAllocation();
}

addInflowPriceRule.addEventListener("click", () => addPriceRule("inflow"));
addOutflowPriceRule.addEventListener("click", () => addPriceRule("outflow"));

function setSalaryDay(enabled) {
  salaryControl.innerHTML = enabled
    ? `<label>Salary day<select name="salary_day"><option value="20">20th</option><option value="25" selected>25th</option><option value="28">28th</option></select></label><label>Salary price (₦)<input name="salary_price" type="number" min="0.01" step="0.01" value="500000" required></label><label>Salary description<input name="salary_description" value="Salary" maxlength="250" required></label><button id="remove-salary" class="small secondary" type="button">Remove salary</button>`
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
        if (candidate >= start && candidate <= end) salary += rowCost("Salary", Number(form.elements.salary_price.value), "inflow");
      }
    }
  }
  return { scheduled, salary };
}

function updateAllocation() {
  // New logic: inflow + outflow drive the total — total is read-only display
  const { scheduled, salary } = configuredRowCount();
  const inflow = Number(inflowCount.value) || 0;
  const outflow = Number(outflowCount.value) || 0;
  const total = scheduled + salary + inflow + outflow;
  totalRows.value = total;
  rowSummary.textContent = `${total} statement rows: ${scheduled} scheduled rows + ${salary} salary rows + ${inflow} automatic money-in rows + ${outflow} automatic money-out rows.`;
}

inflowCount.addEventListener("input", () => updateAllocation());
outflowCount.addEventListener("input", () => updateAllocation());
form.addEventListener("input", (event) => {
  if (event.target.matches(".rule-occurrences, .rule-amount, .rule-narration, .month-checks input") || ["start_date", "end_date", "salary_day", "salary_price"].includes(event.target.name)) updateAllocation();
});

form.elements.start_date.addEventListener("change", setStartToFirstOfMonth);
form.addEventListener("change", (event) => {
  if (["start_date", "end_date"].includes(event.target.name)) renderMonthlyEndingBalances();
  if (event.target.matches(".rule-occurrences, .rule-amount, .rule-narration, .month-checks input") || ["start_date", "end_date", "salary_day", "salary_price", "sms_enabled", "stamp_duty_enabled", "transfer_charge_enabled"].includes(event.target.name)) updateAllocation();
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
    salary_enabled: Boolean(form.elements.salary_day), salary_price: form.elements.salary_price ? Number(fields.salary_price) : 500000, sms_enabled: form.elements.sms_enabled.checked,
    stamp_duty_enabled: form.elements.stamp_duty_enabled.checked, transfer_charge_enabled: form.elements.transfer_charge_enabled.checked,
    show_inflow_ending_balances: form.elements.show_inflow_ending_balances.checked,
    show_outflow_ending_balances: form.elements.show_outflow_ending_balances.checked,
    inflow_ending_balance: form.elements.show_inflow_ending_balances.checked ? Number(form.elements.inflow_ending_balance.value) : null,
    outflow_ending_balance: form.elements.show_outflow_ending_balances.checked ? Number(form.elements.outflow_ending_balance.value) : null,
    use_scraped_prices: form.elements.use_scraped_prices.checked,
    price_categories: [],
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
