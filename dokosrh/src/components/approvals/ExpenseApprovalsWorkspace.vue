<script setup>
import { computed, ref, watch } from "vue";
import { createResource, toast } from "frappe-ui";
import { approvalsInbox, approveRequest, rejectRequest } from "@/data/approvals";
import { formatAmount, formatDate } from "@/utils/format";

const props = defineProps({
	claims: { type: Array, default: () => [] },
	view: { type: String, default: "pending" },
	initialName: { type: String, default: null },
});

const claimLinesResource = createResource({ url: "hrms.api.dokosrh.get_expense_claim_lines" });
const selectedName = ref(null);
const claimDetail = ref(null);
const previewReceipt = ref(null);
const error = ref(null);
const busy = ref(false);

const claim = computed(() => {
	const item = props.claims.find((row) => row.name === selectedName.value);
	return item ? { ...item, ...(claimDetail.value || {}) } : null;
});
const lines = computed(() => claimDetail.value?.expenses || []);
const receiptLines = computed(() => lines.value.filter((line) => line.receipt));
const canDecide = computed(() => props.view === "pending" && claim.value?.pending === true);

function receiptUrl(line) {
	const params = new URLSearchParams({ expense_claim: claim.value.name, expense_detail: line.name });
	return `/api/method/hrms.api.dokosrh.get_expense_receipt?${params.toString()}`;
}

function receiptKind(url) {
	const path = String(url || "").split("?")[0].split("#")[0];
	if (/\.pdf$/i.test(path)) return "pdf";
	if (/\.(png|jpe?g|gif|webp|bmp|svg|avif|heic)$/i.test(path)) return "image";
	return "file";
}

const selectedLine = computed(() => lines.value.find((line) => line.name === previewReceipt.value));
const previewUrl = computed(() => selectedLine.value ? receiptUrl(selectedLine.value) : "");
const previewType = computed(() => receiptKind(selectedLine.value?.receipt));
const previewName = computed(() => String(selectedLine.value?.receipt || "").split("/").pop() || "");

async function selectClaim(name) {
	selectedName.value = name;
	claimDetail.value = null;
	previewReceipt.value = null;
	error.value = null;
	if (!name) return;
	try {
		const detail = await claimLinesResource.fetch({ name });
		if (selectedName.value !== name) return;
		claimDetail.value = detail;
		previewReceipt.value = detail?.expenses?.find((line) => line.receipt)?.name || null;
	} catch (e) {
		if (selectedName.value === name) error.value = e?.messages?.[0] || e?.message || __("Could not load expense details");
	}
}

watch(
	() => `${props.claims.map((row) => row.name).join("\n")}\u0000${props.initialName || ""}`,
	() => {
		const preferred = props.claims.some((row) => row.name === props.initialName)
			? props.initialName
			: null;
		if (preferred && selectedName.value !== preferred) return selectClaim(preferred);
		if (!props.claims.some((row) => row.name === selectedName.value)) return selectClaim(props.claims[0]?.name || null);
	},
	{ immediate: true },
);

async function decide(approve) {
	if (!claim.value || !canDecide.value) return;
	busy.value = true;
	error.value = null;
	try {
		const action = approve ? approveRequest : rejectRequest;
		await action.submit({ doctype: "Expense Claim", name: claim.value.name });
		toast.success(approve ? __("Approved") : __("Rejected"));
		await approvalsInbox.reload();
	} catch (e) {
		const action = approve ? approveRequest : rejectRequest;
		error.value = action.error?.messages?.[0] || e?.message || __("Action failed");
	} finally {
		busy.value = false;
	}
}
</script>

<template>
	<BDocumentWorkspace rail-width="26rem" :pane-label="__('Receipt')">
		<template #header>
			<div class="flex items-baseline justify-between gap-2">
				<p class="font-medium text-ink-gray-9">{{ __("Expense claims") }}</p>
				<p class="text-sm text-ink-gray-5">{{ claims.length }} {{ __("total") }}</p>
			</div>
		</template>

		<template #default>
			<BEmptyList
				v-if="!claims.length"
				icon="lucide-receipt-text"
				:title="view === 'pending' ? __('No expense claims awaiting approval') : __('No expense claims in history')"
			/>
			<ul v-else class="flex flex-col gap-2">
				<li v-for="item in claims" :key="item.name">
					<BButton
						theme="gray"
						:variant="selectedName === item.name ? 'soft' : 'outline'"
						class="w-full"
						:aria-current="selectedName === item.name ? 'true' : undefined"
						@click="selectClaim(item.name)"
					>
						<template #body>
							<div class="flex w-full flex-col items-start gap-1 text-left">
								<div class="flex w-full items-baseline justify-between gap-2">
									<span class="truncate font-semibold">{{ item.employee_name || item.employee }}</span>
									<BBadge :theme="item.pending ? 'amber' : 'gray'" variant="soft" size="sm">
										{{ item.pending ? __('Pending') : __(item.approval_status || item.status || __('Decided')) }}
									</BBadge>
								</div>
								<span class="w-full truncate text-sm text-ink-gray-6">{{ item.name }}</span>
								<div class="flex w-full items-baseline justify-between gap-2 text-sm">
									<span class="text-ink-gray-7">{{ formatDate(item.posting_date) }}</span>
									<span class="font-medium tabular-nums">{{ formatAmount(item.total_claimed_amount, item.currency) }}</span>
								</div>
							</div>
						</template>
					</BButton>
				</li>
			</ul>
		</template>

		<template #pane>
			<div class="flex h-full min-h-0 flex-col">
				<BEmptyList
					v-if="!claim"
					icon="lucide-file-search"
					:title="__('Select an expense claim')"
					:description="__('Claim details and receipts will appear here.')"
				/>
				<div v-else class="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4">
					<div class="flex flex-wrap items-start justify-between gap-2">
						<div class="flex min-w-0 flex-col">
							<p class="truncate text-xl font-semibold">{{ claim.employee_name || claim.employee }}</p>
							<p class="truncate text-sm text-ink-gray-6">{{ claim.name }}</p>
						</div>
						<BBadge :theme="claim.pending ? 'amber' : 'gray'" variant="soft" size="lg">
							{{ claim.pending ? __('Pending approval') : __(claim.approval_status || claim.status || __('Decided')) }}
						</BBadge>
					</div>

					<dl class="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
						<div><dt class="text-sm text-ink-gray-6">{{ __('Date') }}</dt><dd class="font-medium">{{ formatDate(claim.posting_date) }}</dd></div>
						<div><dt class="text-sm text-ink-gray-6">{{ __('Amount') }}</dt><dd class="font-medium tabular-nums">{{ formatAmount(claim.total_claimed_amount, claim.currency) }}</dd></div>
						<div><dt class="text-sm text-ink-gray-6">{{ __('Cost center') }}</dt><dd class="font-medium">{{ claimDetail?.cost_center || __('Not specified') }}</dd></div>
					</dl>

					<p v-if="error" role="alert" class="rounded-md bg-surface-red-1 p-3 text-sm text-ink-red-3">{{ error }}</p>
					<section class="flex flex-col gap-2">
						<h2 class="text-base font-semibold">{{ __('Expenses ({0})', [lines.length]) }}</h2>
						<p v-if="claimLinesResource.loading && !claimDetail" class="text-sm text-ink-gray-5">{{ __('Loading…') }}</p>
						<BEmptyList v-else-if="!lines.length" icon="lucide-receipt" :title="__('No expense lines')" />
						<ul v-else class="flex flex-col gap-2">
							<li v-for="line in lines" :key="line.name">
								<BButton theme="gray" :variant="previewReceipt === line.name ? 'soft' : 'outline'" class="w-full" :disabled="!line.receipt" @click="previewReceipt = line.name">
									<template #body>
										<div class="flex w-full flex-col items-start gap-1 text-left">
											<div class="flex w-full items-baseline justify-between gap-2"><span class="truncate font-medium">{{ line.expense_type || __('Unspecified type') }}</span><span class="shrink-0 tabular-nums">{{ formatAmount(line.amount, claim.currency) }}</span></div>
											<p v-if="line.description" class="w-full whitespace-pre-wrap text-sm text-ink-gray-6">{{ line.description }}</p>
											<div class="flex w-full items-baseline justify-between gap-2 text-sm"><span>{{ formatDate(line.expense_date) }}</span><span class="text-ink-gray-6">{{ line.receipt ? __('View receipt') : __('No receipt') }}</span></div>
										</div>
									</template>
								</BButton>
							</li>
						</ul>
					</section>

					<section class="flex flex-col gap-2">
						<h2 class="text-base font-semibold">{{ __('Receipt') }}</h2>
						<BEmptyList v-if="!receiptLines.length" icon="lucide-paperclip" :title="__('No receipt attached')" />
						<template v-else-if="selectedLine">
							<img v-if="previewType === 'image'" :src="previewUrl" :alt="previewName" class="max-h-[60vh] w-full rounded border border-outline-gray-2 object-contain" />
							<iframe v-else-if="previewType === 'pdf'" :src="previewUrl" :title="previewName" class="h-[60vh] w-full rounded border border-outline-gray-2"></iframe>
							<div v-else class="flex flex-col items-start gap-3">
								<BEmptyList icon="lucide-file" :title="__('Preview unavailable')" :description="__('This file format cannot be previewed here.')" />
								<BButton :href="previewUrl" target="_blank" variant="outline" leading-icon="lucide-external-link">{{ __('Open receipt') }}</BButton>
							</div>
						</template>
						<div v-if="receiptLines.length > 1" class="flex flex-wrap gap-2">
							<BButton v-for="line in receiptLines" :key="line.name" size="sm" theme="gray" :variant="previewReceipt === line.name ? 'soft' : 'outline'" @click="previewReceipt = line.name">{{ line.expense_type || __('Expense') }}</BButton>
						</div>
					</section>

					<div class="flex flex-wrap items-center justify-end gap-2 border-t border-outline-gray-2 pt-3">
						<template v-if="canDecide">
							<BButton variant="outline" theme="red" :disabled="busy" @click="decide(false)">{{ __('Reject') }}</BButton>
							<BButton variant="solid" theme="primary" :loading="busy" @click="decide(true)">{{ __('Approve') }}</BButton>
						</template>
						<p v-else class="text-sm text-ink-gray-6">{{ __('This claim is not awaiting a decision.') }}</p>
					</div>
				</div>
			</div>
		</template>
	</BDocumentWorkspace>
</template>
