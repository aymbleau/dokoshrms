<script setup>
import { computed, watch } from "vue";
import { createResource, ErrorMessage } from "frappe-ui";
import { formatAmount, formatDate, formatPercent } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, default: () => ({}) },
});

const lines = createResource({ url: "hrms.api.dokosrh.get_expense_claim_lines" });
const expenses = computed(() => lines.data?.expenses || []);

watch(
	() => props.record?.name,
	(name) => {
		if (name) lines.fetch({ name });
	},
	{ immediate: true },
);

function receiptUrl(line) {
	const params = new URLSearchParams({ expense_claim: props.record.name, expense_detail: line.name });
	return `/api/method/hrms.api.dokosrh.get_expense_receipt?${params.toString()}`;
}
</script>

<template>
	<section class="space-y-3 rounded-lg border border-outline-gray-2 bg-surface-white p-4">
		<h2 class="text-base font-semibold text-ink-gray-9">{{ __("Expenses and receipts") }}</h2>
		<ErrorMessage v-if="lines.error" :message="lines.error" />
		<p v-if="lines.loading && !lines.data" class="text-sm text-ink-gray-5">
			{{ __("Loading…") }}
		</p>
		<AppEmptyState
			v-else-if="!expenses.length"
			icon="lucide-receipt"
			:title="__('No expense lines')"
		/>
		<div
			v-for="line in expenses"
			:key="line.name"
			class="flex flex-wrap items-start justify-between gap-4 rounded-md border border-outline-gray-1 p-3"
		>
			<div class="min-w-0 space-y-1">
				<p class="font-medium text-ink-gray-9">{{ __(line.expense_type) }}</p>
				<p class="text-xs text-ink-gray-5">{{ formatDate(line.expense_date) }}</p>
				<p v-if="line.description" class="whitespace-pre-wrap text-sm text-ink-gray-7">
					{{ line.description }}
				</p>
			</div>
			<div class="flex shrink-0 items-center gap-3">
				<div class="text-right">
					<p class="font-medium">{{ formatAmount(line.amount, values.currency) }}</p>
					<p v-if="line.tax_rate != null" class="text-xs text-ink-gray-5">
						{{ formatPercent(line.tax_rate) }} VAT
					</p>
				</div>
				<Button
					v-if="line.receipt"
					:link="receiptUrl(line)"
					target="_blank"
					variant="subtle"
				>
					{{ __("View receipt") }}
				</Button>
				<span v-else class="text-sm text-ink-gray-5">{{ __("No receipt") }}</span>
			</div>
		</div>
	</section>
</template>
