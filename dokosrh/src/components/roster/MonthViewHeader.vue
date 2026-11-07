<template>
	<div class="flex items-center">
		<!-- Month Change -->
		<div class="flex items-center bg-surface-gray-2 rounded-md space-x-0.5">
			<Button icon="lucide-chevron-left" variant="ghost" @click="emit('addToMonth', -1)" />
			<span class="w-32 text-center font-medium text-base">
				{{ __(props.firstOfMonth.format("MMMM")) }}, {{ firstOfMonth.format("YYYY") }}
			</span>
			<Button icon="lucide-chevron-right" variant="ghost" @click="emit('addToMonth', 1)" />
		</div>

		<!-- Filters -->
		<div class="ml-auto space-x-2.5 flex">
			<div v-for="[key, value] of visibleFilters" :key="key" class="w-40">
				<FormControl
					type="autocomplete"
					:placeholder="__(toTitleCase(key))"
					:options="value.options"
					v-model="value.model"
					:disabled="!value.options.length"
				/>
			</div>
			<Button
				icon="lucide-x"
				@click="Object.values(filters).forEach((d) => (d.model = null))"
			/>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from "vue";
import { Button, FormControl, createResource, createListResource } from "frappe-ui";
import { Dayjs } from "dayjs";

import { raiseToast } from "./utils";

const __ = window.__;

export type FilterField =
	| "company"
	| "department"
	| "branch"
	| "designation"
	| "shift_type"
	| "shift_location";

const props = defineProps<{
	firstOfMonth: Dayjs;
}>();

const emit = defineEmits<{
	(e: "addToMonth", change: number): void;
	(e: "updateFilters", newFilters: { [K in FilterField]: string }): void;
}>();

const filters: {
	[K in FilterField]: {
		options: string[];
		model?: { value: string } | null;
	};
} = reactive({
	company: { options: [], model: null },
	department: { options: [], model: null },
	branch: { options: [], model: null },
	designation: { options: [], model: null },
	shift_type: { options: [], model: null },
	shift_location: { options: [], model: null },
});

const visibleFilters = computed(() =>
	Object.entries(filters).filter(([key]) => isPermitted(key as FilterField)),
);

watch(
	() => filters.company.model,
	(val) => {
		if (val?.value && isPermitted("department"))
			getFilterOptions("department", { company: val.value });
		else {
			filters.department.model = null;
			filters.department.options = [];
		}
	},
);

const departmentRoots = new Set<string>();

watch(filters, (val) => {
	const department = val.department.model?.value?.trim() || "";
	const isAllDepartments =
	  /^(all departments|tous les départements)(\s*-\s*.+)?$/i.test(department);
	const newFilters = {
	  company: val.company.model?.value || "",
	  department: isAllDepartments ? "" : department,
	  branch: val.branch.model?.value || "",
	  designation: val.designation.model?.value || "",
	  shift_type: val.shift_type.model?.value || "",
	  shift_location: val.shift_location.model?.value || "",
	};
	emit("updateFilters", newFilters);
});

const toTitleCase = (str: string) =>
	str
		.split("_")
		.map((s) => s.charAt(0).toUpperCase() + s.slice(1))
		.join(" ");

// RESOURCES

const defaultCompany = createResource({
	url: "hrms.api.roster.get_default_company",
	auto: true,
	onSuccess: () => permittedFilterDoctypes.fetch(),
});

const permittedFilterDoctypes = createResource({
	url: "hrms.api.roster.get_permitted_filter_doctypes",
	onSuccess: () => {
		(["company", "branch", "designation", "shift_type", "shift_location"] as FilterField[])
			.filter(isPermitted)
			.forEach((field) => getFilterOptions(field));
	},
});

const isPermitted = (field: FilterField) =>
	(permittedFilterDoctypes.data || []).includes(toTitleCase(field));

const getFilterOptions = (field: FilterField, listFilters: { company?: string } = {}) => {
	createListResource({
		doctype: toTitleCase(field),
		fields: field === "department" ? ["name", "parent_department"] : ["name"],
		filters: listFilters,
		pageLength: 100,
		auto: true,
		onSuccess: (data: { name: string; parent_department?: string | null }[]) => {
			if (field === "department") {
				departmentRoots.clear();
				data.forEach((item) => {
					if (!item.parent_department) departmentRoots.add(item.name);
				});
			}
			const value = field === "company" ? defaultCompany.data : "";
			filters[field].model = { value };
			filters[field].options = data.map((item) => item.name);
		},
		onError(error: { messages: string[] }) {
			raiseToast("error", error.messages[0]);
		},
	});
	};

/* FOR TRANSLATIONS */
/*
	__("January")
	__("February")
	__("March")
	__("April")
	__("May")
	__("June")
	__("July")
	__("August")
	__("September")
	__("October")
	__("November")
	__("December")
*/
</script>
