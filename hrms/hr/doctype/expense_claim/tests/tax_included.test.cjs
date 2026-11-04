const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { test } = require("node:test");
const vm = require("node:vm");
const path = require("node:path");

for (const [amount, rate, included, expected] of [
  [120, 20, true, 20],
  [100, 20, true, 16.67],
  [110, 10, true, 10],
  [105.5, 5.5, true, 5.5],
  [120, 0, true, 0],
  [100, 20, false, 20],
]) {
  test(`${amount} at ${rate}% (included=${included}) gives ${expected}`, () => {
    const handlers = {};
    const row = { rate };
    const context = {
      frappe: {
        provide() {},
        ui: {
          form: {
            on: (name, events) => {
              handlers[name] = events;
            },
          },
        },
      },
      locals: { "Expense Taxes and Charges": { tax: row } },
      flt: (value, digits) =>
        digits == null
          ? Number(value || 0)
          : Number(Number(value || 0).toFixed(digits)),
      precision: () => 2,
    };
    vm.runInNewContext(
      readFileSync(path.join(__dirname, "../expense_claim.js"), "utf8"),
      context,
    );
    const events = handlers["Expense Taxes and Charges"];
    const frm = {
      doc: { total_sanctioned_amount: amount, tax_included: included },
      trigger(name, cdt, cdn) {
        if (name === "calculate_total_tax") events[name](frm, cdt, cdn);
      },
    };
    events.rate(frm, "Expense Taxes and Charges", "tax");
    assert.equal(row.tax_amount, expected);
    assert.equal(row.total, included ? amount : amount + expected);
  });
}
