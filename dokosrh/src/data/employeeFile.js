// Resources for the Employee file (/directory/:employee).
//
// The manifest is cheap (identity + per-tab counts); each tab's contents are
// fetched the first time that tab is opened and then cached, because the file
// spans ~30 doctypes and most visits read one tab.
import { reactive, ref } from "vue";
import { createResource } from "frappe-ui";

export const employeeFile = createResource({ url: "hrms.api.employee_file.get_employee_file" });
export const saveEmployeeSection = createResource({ url: "hrms.api.forms.save_area_doc" });

// employee -> { tabKey: payload }. Keyed by employee so navigating between two
// people never shows the previous one's data.
const cache = reactive({});
export const tabLoading = ref(false);
export const tabError = ref(null);

export function fetchEmployeeFile(employee) {
	employeeFile.fetch({ employee });
}

export function cachedTab(employee, tab) {
	return cache[employee]?.[tab] ?? null;
}

export async function fetchEmployeeTab(employee, tab, { force = false } = {}) {
	if (!force && cachedTab(employee, tab)) return cachedTab(employee, tab);
	tabLoading.value = true;
	tabError.value = null;
	try {
		const payload = await createResource({
			url: "hrms.api.employee_file.get_employee_file_tab",
		}).submit({ employee, tab });
		if (!cache[employee]) cache[employee] = {};
		cache[employee][tab] = payload;
		return payload;
	} catch (error) {
		tabError.value = error;
		return null;
	} finally {
		tabLoading.value = false;
	}
}

export function invalidateTab(employee, tab) {
	if (cache[employee]) delete cache[employee][tab];
}
