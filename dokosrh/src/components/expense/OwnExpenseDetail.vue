<script setup>
import { computed, watch } from "vue";
import { createResource, ErrorMessage } from "frappe-ui";
import StatusBadge from "@/components/StatusBadge.vue";
import { formatAmount, formatDate, formatPercent } from "@/utils/format";

const props = defineProps({ record: Object, values: Object });
defineEmits(["edit"]);
const lines = createResource({ url: "hrms.api.dokosrh.get_expense_claim_lines" });
watch(
	() => [props.record.name, props.record.modified],
	() => lines.fetch({ name: props.record.name }),
	{ immediate: true },
);
const editable = computed(
	() =>
		props.record.docstatus === 0 &&
		props.values.approval_status === "Draft" &&
		!props.values.expense_approver,
);
const status = computed(() =>
	props.values.approval_status === "Draft" && props.values.expense_approver
		? "Pending Approval"
		: props.values.status || props.values.approval_status,
);
</script>

<template>
	<div class="mx-auto w-full max-w-5xl space-y-6 p-4 sm:p-6 lg:space-y-4 lg:py-4">
		<div
			class="flex flex-wrap items-center justify-between gap-4 lg:border-b lg:border-outline-gray-2 lg:pb-4"
		>
			<div class="space-y-2 lg:flex lg:items-center lg:gap-5 lg:space-y-0">
				<p class="hidden text-sm font-medium text-ink-gray-5 lg:block">
					{{ __("Total déclaré") }}
				</p>
				<StatusBadge :status="status" />
				<p class="text-sm text-ink-gray-5">{{ formatDate(values.posting_date) }}</p>
				<p class="text-2xl font-semibold text-ink-gray-9">
					{{ formatAmount(values.total_claimed_amount, values.currency) }}
				</p>
			</div>
			<Button v-if="editable" variant="solid" @click="$emit('edit')"
				><span class="lg:hidden">{{ __("Modifier les dépenses et justificatifs") }}</span
				><span class="hidden lg:inline">{{ __("Modifier la note") }}</span></Button
			>
		</div>
		<section class="min-w-0 space-y-3">
			<h2 class="text-base font-semibold text-ink-gray-9">
				{{ __("Dépenses et justificatifs") }}
			</h2>
			<ErrorMessage v-if="lines.error" :message="lines.error" />
			<p v-if="lines.loading" class="text-sm text-ink-gray-5">{{ __("Loading…") }}</p>
			<div
				v-else
				v-for="line in lines.data?.expenses || []"
				:key="line.name"
				class="rounded-lg border border-outline-gray-2 bg-surface-white p-4 lg:grid lg:grid-cols-[minmax(0,1fr)_190px] lg:items-center lg:gap-5 lg:px-4 lg:py-3"
			>
				<div class="flex items-start justify-between gap-4">
					<div class="min-w-0 space-y-1">
						<p class="font-medium text-ink-gray-9">{{ __(line.expense_type) }}</p>
						<p class="text-sm text-ink-gray-5">{{ formatDate(line.expense_date) }}</p>
						<p
							v-if="line.description"
							class="whitespace-pre-wrap text-sm text-ink-gray-7"
						>
							{{ line.description }}
						</p>
					</div>
					<div class="shrink-0 text-right">
						<p class="font-medium">{{ formatAmount(line.amount, values.currency) }}</p>
						<p v-if="line.tax_rate != null" class="text-xs text-ink-gray-5">
							{{ formatPercent(line.tax_rate) }} TVA
						</p>
					</div>
				</div>
				<Button
					v-if="line.receipt"
					class="mt-3 lg:mt-0 lg:justify-self-end"
					:link="line.receipt"
					target="_blank"
					variant="subtle"
					icon-left="paperclip"
					>{{ __("Voir le justificatif") }}</Button
				>
				<p v-else class="mt-3 text-sm text-ink-gray-5 lg:mt-0 lg:text-right">
					{{ __("Justificatif manquant") }}
				</p>
			</div>
		</section>
	</div>
</template>
