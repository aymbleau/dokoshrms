<script setup>
import { computed, watch } from "vue";
import { createResource, ErrorMessage } from "frappe-ui";
import { formatAmount, formatDate } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";

const props = defineProps({
	record: { type: Object, required: true },
	values: { type: Object, default: () => ({}) },
});

const lines = createResource({ url: "hrms.api.dokosrh.get_expense_claim_lines" });
const expenses = computed(() => lines.data?.expenses || []);
const isApproved = computed(() => props.values.approval_status === "Approved");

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

function loadLines() {
	return lines.fetch({ name: props.record.name });
}

function sanctionedAmount(line) {
	if (!isApproved.value || line.sanctioned_amount == null) return "—";
	return formatAmount(line.sanctioned_amount, props.values.currency);
}
</script>

<template>
	<section class="space-y-3 rounded-lg border border-outline-gray-2 bg-surface-white p-4">
		<h2 class="text-base font-semibold text-ink-gray-9">{{ __("Expenses and receipts") }}</h2>
		<p v-if="lines.loading && !lines.data" class="text-sm text-ink-gray-5">
			{{ __("Loading…") }}
		</p>
		<div v-else-if="lines.error" class="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-gray-1 p-4" role="alert">
			<ErrorMessage :message="lines.error" />
			<Button variant="subtle" @click="loadLines">{{ __("Retry") }}</Button>
		</div>
		<AppEmptyState
			v-else-if="lines.data && !expenses.length"
			icon="lucide-receipt"
			:title="__('No expense lines')"
		/>
		<div v-else-if="lines.data">
			<ul class="divide-y divide-outline-gray-1 rounded-lg border border-outline-gray-1 md:hidden">
				<li v-for="line in expenses" :key="line.name" class="space-y-3 p-4">
					<div>
						<div class="flex items-start justify-between gap-3">
							<p class="font-medium text-ink-gray-9">{{ __(line.expense_type) }}</p>
							<p class="shrink-0 text-xs text-ink-gray-5">{{ formatDate(line.expense_date) }}</p>
						</div>
						<p v-if="line.description" class="mt-1 whitespace-pre-wrap text-sm text-ink-gray-6">{{ line.description }}</p>
					</div>
					<dl class="grid grid-cols-2 gap-3">
						<div>
							<dt class="text-xs text-ink-gray-5">{{ __("Claimed Amount") }}</dt>
							<dd class="font-medium tabular-nums">{{ formatAmount(line.amount, values.currency) }}</dd>
						</div>
						<div>
							<dt class="text-xs text-ink-gray-5">{{ __("Sanctioned Amount") }}</dt>
							<dd class="font-medium tabular-nums">{{ sanctionedAmount(line) }}</dd>
						</div>
					</dl>
					<p v-if="isApproved && line.sanctioned_amount != null && Number(line.sanctioned_amount) !== Number(line.amount)" class="text-xs text-ink-orange-7">
						{{ __("Approved amount differs from claimed amount.") }}
					</p>
					<div class="flex items-center justify-between">
						<Button v-if="line.receipt" :link="receiptUrl(line)" target="_blank" variant="subtle" size="sm">{{ __("View receipt") }}</Button>
						<span v-else class="text-xs font-medium text-ink-orange-7">{{ __("Missing") }}</span>
					</div>
				</li>
			</ul>
			<div class="hidden overflow-x-auto rounded-lg border border-outline-gray-1 md:block">
			<table class="w-full min-w-[680px] text-sm">
				<thead class="bg-surface-gray-1 text-left text-xs font-medium text-ink-gray-6">
					<tr>
						<th class="px-4 py-3">{{ __("Expense") }}</th>
						<th class="px-4 py-3">{{ __("Date") }}</th>
						<th class="px-4 py-3 text-right">{{ __("Claimed Amount") }}</th>
						<th class="px-4 py-3 text-right">{{ __("Sanctioned Amount") }}</th>
						<th class="px-4 py-3 text-right">{{ __("Supporting document") }}</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="line in expenses" :key="line.name" class="align-top">
						<td class="max-w-md px-4 py-3">
							<p class="font-medium text-ink-gray-9">{{ __(line.expense_type) }}</p>
							<p v-if="line.description" class="mt-1 whitespace-pre-wrap text-sm text-ink-gray-6">{{ line.description }}</p>
							<p v-if="hasDecision && line.sanctioned_amount != null && Number(line.sanctioned_amount) !== Number(line.amount)" class="mt-1 text-xs text-ink-orange-7">
								{{ __("Approved amount differs from claimed amount.") }}
							</p>
						</td>
						<td class="whitespace-nowrap px-4 py-3 text-ink-gray-6">{{ formatDate(line.expense_date) }}</td>
						<td class="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">{{ formatAmount(line.amount, values.currency) }}</td>
						<td class="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">{{ sanctionedAmount(line) }}</td>
						<td class="px-4 py-3 text-right">
							<Button v-if="line.receipt" :link="receiptUrl(line)" target="_blank" variant="subtle" size="sm">{{ __("View receipt") }}</Button>
							<span v-else class="text-xs font-medium text-ink-orange-7">{{ __("Missing") }}</span>
						</td>
					</tr>
				</tbody>
			</table>
			</div>
		</div>
	</section>
</template>
