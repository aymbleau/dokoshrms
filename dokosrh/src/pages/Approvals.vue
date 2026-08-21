<script setup>
// Approvals inbox (HR / managers) — one place for everything pending the
// current user's approval, with inline approve / reject and a desk deep-link.
import { ref, computed } from "vue";
import { toast } from "frappe-ui";
import { Check, X, ExternalLink } from "lucide-vue-next";
import { approvalsInbox, approveRequest, rejectRequest } from "@/data/approvals";
import { formatDateRange, formatDate } from "@/utils/format";
import AppEmptyState from "@/components/AppEmptyState.vue";
import { BBadge } from "dokos-ui";

const items = computed(() => approvalsInbox.data || []);
const busy = ref(""); // name of the row currently being actioned

async function decide(item, approve) {
	busy.value = item.name;
	try {
		const fn = approve ? approveRequest : rejectRequest;
		await fn.submit({ doctype: item.doctype, name: item.name });
		toast.success(approve ? __("Approved") : __("Rejected"));
		approvalsInbox.reload();
	} catch (e) {
		const err = (approve ? approveRequest : rejectRequest).error;
		toast.error(err?.messages?.[0] || __("Action failed"));
	} finally {
		busy.value = "";
	}
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Approvals')" />

		<div
			v-if="approvalsInbox.loading && !items.length"
			class="py-8 text-center text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>
		<AppEmptyState
			v-else-if="!items.length"
			icon="lucide-inbox"
			:title="__('All caught up')"
			:description="__('Nothing is waiting for your approval.')"
		/>
		<ul v-else class="space-y-2">
			<li
				v-for="item in items"
				:key="`${item.doctype}:${item.name}`"
				class="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-outline-gray-2 bg-white px-3 py-2.5"
			>
				<div class="min-w-0 flex-1">
					<div class="flex items-center gap-2">
						<BBadge theme="gray" variant="subtle">{{ __(item.doctype) }}</BBadge>
						<span class="truncate text-sm font-medium text-ink-gray-9">
							{{ item.employee_name || item.employee }}
						</span>
					</div>
					<div class="mt-0.5 text-xs text-ink-gray-5">
						<span v-if="item.title">{{ __(item.title) }} · </span>
						<span v-if="item.from_date">{{
							formatDateRange(item.from_date, item.to_date)
						}}</span>
						<span v-else-if="item.creation"> {{ formatDate(item.creation) }}</span>
					</div>
				</div>
				<div class="flex items-center gap-1.5">
					<Button
						theme="green"
						variant="subtle"
						:loading="busy === item.name"
						@click="decide(item, true)"
					>
						<template #prefix><Check class="h-4 w-4" /></template>
						{{ __("Approve") }}
					</Button>
					<Button
						theme="red"
						variant="subtle"
						:loading="busy === item.name"
						@click="decide(item, false)"
					>
						<template #prefix><X class="h-4 w-4" /></template>
						{{ __("Reject") }}
					</Button>
					<Button as="a" :href="item.route" target="_blank" variant="ghost">
						<ExternalLink class="h-4 w-4 text-ink-gray-4" />
					</Button>
				</div>
			</li>
		</ul>
	</BPage>
</template>
