import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import { computed, shallowRef } from "vue";
import dayjs from "dayjs";

const source = (path) =>
  readFileSync(new URL(`../src/${path}`, import.meta.url), "utf8");

test("approval labels and counters refresh when translations arrive after mount", () => {
  let resource;
  const context = vm.createContext({
    window: {},
    shallowRef,
    createResource: (options) => {
      resource = options;
    },
    ApprovalsList: {},
  });
  const code = source("translation.js")
    .replace(/^import .*;$/gm, "")
    .replace("export default function", "function")
    .replaceAll("export ", "");
  vm.runInContext(
    code + "\ntranslationPlugin({ config: { globalProperties: {} } });",
    context,
  );
  vm.runInContext(
    "var __ = window.__;\n" +
      source("data/areas/approvals.js")
        .replace(/^import .*;$/gm, "")
        .replace("export const", "var"),
    context,
  );
  const labels = computed(() =>
    vm.runInContext(
      '[approvalsArea.label, ...approvalsArea.tabs.map(tab => tab.label), __("{0} items in history", [2])]',
      context,
    ),
  );
  assert.deepEqual(Array.from(labels.value), [
    "My Approvals",
    "Pending",
    "History",
    "2 items in history",
  ]);
  resource.transform({
    "My Approvals": "Mes validations",
    Pending: "En attente",
    History: "Historique",
    "{0} items in history": "{0} éléments dans l’historique",
  });
  assert.deepEqual(Array.from(labels.value), [
    "Mes validations",
    "En attente",
    "Historique",
    "2 éléments dans l’historique",
  ]);
});

test("dates follow the account language, preserving empty and invalid values", () => {
  const context = vm.createContext({ window: { lang: "fr" }, dayjs, Intl });
  vm.runInContext(
    source("utils/format.js")
      .replace(/^import .*;$/gm, "")
      .replaceAll("export ", ""),
    context,
  );
  assert.equal(
    vm.runInContext('formatDate("2026-12-14")', context),
    "14 déc. 2026",
  );
  context.window.lang = "en_GB";
  assert.equal(
    vm.runInContext('formatDate("2026-12-14")', context),
    "14 Dec 2026",
  );
  assert.equal(vm.runInContext('formatDate("")', context), "");
  assert.equal(vm.runInContext('formatDate("invalid")', context), "invalid");
});

test("my training labels follow the translations loaded after the module", () => {
  let resource;
  const context = vm.createContext({
    window: {},
    shallowRef,
    createResource: (options) => {
      if (options.url === "hrms.api.dokosrh.get_translations")
        resource = options;
      return options;
    },
  });
  const code = source("translation.js")
    .replace(/^import .*;$/gm, "")
    .replace("export default function", "function")
    .replaceAll("export ", "");
  vm.runInContext(
    code + "\ntranslationPlugin({ config: { globalProperties: {} } });",
    context,
  );
  // The area module is evaluated BEFORE the translations arrive (direct URL load).
  vm.runInContext(
    "var __ = window.__;\n" +
      source("data/areas/employeeTraining.js")
        .replace(/^import .*;$/gm, "")
        .replace("export const", "var"),
    context,
  );
  const labels = computed(() =>
    vm.runInContext(
      "[employeeTrainingArea.label, employeeTrainingArea.header.eyebrow, ...employeeTrainingArea.summary.widgets.flatMap(w => [w.label, w.description])]",
      context,
    ),
  );
  assert.equal(labels.value[0], "My Training");
  assert.equal(labels.value[2], "This year");
  const translations = {
    "My Training": "Ma formation",
    "This year": "Cette année",
    "pending evaluations": "évaluations en attente",
  };
  resource.transform(translations);
  assert.equal(labels.value[0], "Ma formation");
  assert.equal(labels.value[1], "Ma formation");
  assert.equal(labels.value[2], "Cette année");
  assert.ok(labels.value.includes("évaluations en attente"));
});
