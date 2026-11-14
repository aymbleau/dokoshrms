<script setup>
import { computed, ref } from "vue";
import RecordChildTable from "@/components/record/RecordChildTable.vue";
import RecordSections from "@/components/record/RecordSections.vue";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, default: () => ({}) },
	sections: { type: Array, default: () => [] },
	editable: { type: Boolean, default: false },
	editing: { type: String, default: null },
	saving: { type: Boolean, default: false },
	error: { type: String, default: "" },
});

const emit = defineEmits(["edit", "cancel", "save"]);
const sectionsRef = ref(null);

// Company-currency totals repeat the claim-currency totals when both currencies
// are the same (or the exchange rate is 1). Keep the converted values only when
// they actually add information.
const equivalentAmounts = {
	base_total_sanctioned_amount: "total_sanctioned_amount",
	base_grand_total: "grand_total",
	base_total_advance_amount: "total_advance_amount",
	base_total_taxes_and_charges: "total_taxes_and_charges",
	base_total_claimed_amount: "total_claimed_amount",
};

const visibleSections = computed(() => {
	const fieldsByName = new Map(
		(props.record.sections || []).flatMap((section) => section.fields || []).map((field) => [field.fieldname, field]),
	);
	const redundantBaseFields = new Set(
		Object.entries(equivalentAmounts)
			.filter(([baseField, claimField]) => {
				const base = Number(fieldsByName.get(baseField)?.value);
				const claim = Number(fieldsByName.get(claimField)?.value);
				return Number.isFinite(base) && Number.isFinite(claim) && Math.abs(base - claim) < 0.000001;
			})
			.map(([baseField]) => baseField),
	);

	return props.sections
		.map((section) => ({
			...section,
			fields: section.fields.filter((field) => !redundantBaseFields.has(field.fieldname)),
		}))
		.filter((section) => section.fields.length);
});

const detailTables = computed(() =>
	(props.record.child_tables || []).filter(
		(table) => ["taxes", "advances"].includes(table.fieldname) && table.rows?.length,
	),
);

function isDirty() {
	return !!sectionsRef.value?.isDirty();
}

defineExpose({ isDirty });
</script>

<template>
	<div class="space-y-4">
		<RecordSections
			ref="sectionsRef"
			:sections="visibleSections"
			:record="values"
			:status-field="'status'"
			:locked-fields="['approval_status']"
			:editable="editable"
			:editing="editing"
			:saving="saving"
			:error="error"
			:columns="2"
			@edit="emit('edit', $event)"
			@cancel="emit('cancel')"
			@save="emit('save', $event)"
		/>

		<div v-if="detailTables.length" class="grid gap-4 xl:grid-cols-2">
			<RecordChildTable
				v-for="table in detailTables"
				:key="table.fieldname"
				:table="table"
				:record="values"
			/>
		</div>

	</div>
</template>
