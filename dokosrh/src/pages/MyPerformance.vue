<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import { Button, createResource } from "frappe-ui";
import { ArrowRight, ClipboardCheck, MessageSquare, RefreshCw } from "lucide-vue-next";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import AppErrorState from "@/components/AppErrorState.vue";
import SectionCard from "@/components/SectionCard.vue";
import { detailRoute } from "@/utils/recordRoute";
import { formatDate } from "@/utils/format";

const router = useRouter();
const tasks = createResource({ url: "hrms.api.dokosrh.get_my_performance_tasks", auto: true });
const data = computed(() => tasks.data || {});
const selfAppraisals = computed(() => data.value.self_appraisals || []);
const reviewerFeedback = computed(() => data.value.reviewer_feedback || []);

function openRecord(doctype, name) {
	if (name) router.push(detailRoute(doctype, name));
}
</script>

<template>
	<BPage>
		<BHeader :title="__('My evaluations')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'Home' }" />
					<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('My evaluations') }]" />
				</div>
			</template>
			<Button variant="subtle" :disabled="tasks.loading" @click="tasks.reload()">
				<template #prefix><RefreshCw class="h-4 w-4" :class="tasks.loading && 'animate-spin'" /></template>
				{{ __("Refresh") }}
			</Button>
		</BHeader>

		<AppErrorState v-if="tasks.error" :error="tasks.error" :retry="() => tasks.reload()" />
		<div v-else-if="tasks.loading && !tasks.data" class="py-8 text-center text-sm text-ink-gray-5">
			{{ __("Loading evaluation tasks…") }}
		</div>
		<div v-else class="space-y-5">
			<SectionCard :title="__('Self-appraisals')">
				<div v-if="selfAppraisals.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="task in selfAppraisals"
						:key="task.name"
						type="button"
						class="flex w-full items-center justify-between gap-3 py-3 text-left hover:bg-surface-gray-1"
						@click="openRecord('Appraisal', task.name)"
					>
						<span class="flex min-w-0 items-center gap-3">
							<ClipboardCheck class="h-5 w-5 shrink-0 text-ink-gray-5" />
							<span class="min-w-0">
								<span class="block truncate text-sm font-medium text-ink-gray-9">{{ task.appraisal_cycle }}</span>
								<span class="block text-xs text-ink-gray-5">{{ task.appraisal_type }}<span v-if="task.end_date"> · {{ task.end_date }}</span></span>
							</span>
						</span>
						<ArrowRight class="h-4 w-4 shrink-0 text-ink-gray-5" />
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-clipboard-check" :title="__('No self-appraisal to complete')" :description="__('Open self-appraisals assigned to you will appear here.')" />
			</SectionCard>

			<SectionCard :title="__('Feedback to review')">
				<div v-if="reviewerFeedback.length" class="divide-y divide-outline-gray-1">
					<button
						v-for="task in reviewerFeedback"
						:key="task.name"
						type="button"
						class="flex w-full items-center justify-between gap-3 py-3 text-left hover:bg-surface-gray-1"
						@click="openRecord('Employee Performance Feedback', task.name)"
					>
						<span class="flex min-w-0 items-center gap-3">
							<MessageSquare class="h-5 w-5 shrink-0 text-ink-gray-5" />
							<span class="min-w-0">
								<span class="block truncate text-sm font-medium text-ink-gray-9">{{ task.employee_name }}</span>
								<span class="block truncate text-xs text-ink-gray-5">
									{{ task.appraisal_cycle || task.feedback_campaign || task.name }}
									<span v-if="task.due_date"> · {{ __("Due {0}", [formatDate(task.due_date)]) }}</span>
								</span>
							</span>
						</span>
						<ArrowRight class="h-4 w-4 shrink-0 text-ink-gray-5" />
					</button>
				</div>
				<AppEmptyState v-else icon="lucide-message-square" :title="__('No feedback to review')" :description="__('Feedback tasks assigned to you will appear here.')" />
			</SectionCard>
		</div>
	</BPage>
</template>
