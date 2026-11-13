<template>
	<div class="flex flex-col gap-3 lg:flex-row lg:items-center">
		<!-- Month Change -->
		<div class="flex w-full items-center justify-between rounded-md bg-surface-gray-2 sm:w-auto sm:justify-start sm:space-x-0.5">
			<Button :aria-label="props.viewMode === 'week' ? __('Previous week') : __('Previous month')" icon="lucide-chevron-left" variant="ghost" @click="emit('addToPeriod', -1)" />
			<span class="min-w-0 flex-1 px-2 text-center text-sm font-medium sm:min-w-36 sm:flex-none sm:text-base">
				{{ periodLabel }}
			</span>
			<Button :aria-label="props.viewMode === 'week' ? __('Next week') : __('Next month')" icon="lucide-chevron-right" variant="ghost" @click="emit('addToPeriod', 1)" />
		</div>

		<!-- Filters -->
		<div v-if="visibleFilters.length" class="grid w-full grid-cols-2 gap-2 sm:flex sm:flex-wrap lg:ml-auto lg:w-auto">
			<div v-for="[key, value] of visibleFilters" :key="key" class="min-w-0 sm:w-40">
				<FormControl
					type="combobox"
					:placeholder="__(toTitleCase(key))"
					:options="value.options"
					v-model="value.model"
					:disabled="!value.options.length"
				/>
			</div>
			<Button
				icon="lucide-x"
				class="col-span-2 justify-self-end sm:col-span-1"
				:aria-label="__('Clear filters')"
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
	viewMode?: "month" | "week";
}>();

const emit = defineEmits<{
	(e: "addToPeriod", change: number): void;
	(e: "updateFilters", newFilters: { [K in FilterField]: string }): void;
}>();

const periodLabel = computed(() => {
	if (props.viewMode !== "week")
		return `${__(props.firstOfMonth.format("MMMM"))}, ${props.firstOfMonth.format("YYYY")}`;

	const end = props.firstOfMonth.add(6, "day");
	const startLabel = `${props.firstOfMonth.format("D")} ${__(props.firstOfMonth.format("MMMM"))}`;
	const endLabel = `${end.format("D")} ${__(end.format("MMMM"))}`;
	return props.firstOfMonth.year() === end.year()
		? `${startLabel} – ${endLabel}, ${end.format("YYYY")}`
		: `${startLabel}, ${props.firstOfMonth.format("YYYY")} – ${endLabel}, ${end.format("YYYY")}`;
});

const filters: {
	[K in FilterField]: {
		options: string[];
		model: string | null;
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
		if (val && isPermitted("department"))
			getFilterOptions("department", { company: val });
		else {
			filters.department.model = null;
			filters.department.options = [];
		}
	},
);

const departmentRoots = new Set<string>();

watch(filters, (val) => {
	const department = val.department.model?.trim() || "";
	const isAllDepartments =
	  /^(all departments|tous les départements)(\s*-\s*.+)?$/i.test(department);
	const newFilters = {
	  company: val.company.model || "",
	  department: isAllDepartments ? "" : department,
	  branch: val.branch.model || "",
	  designation: val.designation.model || "",
	  shift_type: val.shift_type.model || "",
	  shift_location: val.shift_location.model || "",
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
			filters[field].model = value || null;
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
