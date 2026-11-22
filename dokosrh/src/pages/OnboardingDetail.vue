<script setup>
// Bespoke detail page for one Employee Onboarding, on its own route (see
// router.js + getRowRoute in data/areas/recruitment.js) — mirrors how
// EmployeeDetail already deviates from the generic Record page for People.
//
// Data model: Employee Onboarding.activities[] each link to a Task; the
// checklist's real status lives on the Task, not on the activity row.
import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import { createResource, call } from "frappe-ui";
import DOMPurify from "dompurify";
import { CheckCircle2, Circle } from "lucide-vue-next";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";
import OnboardingProgressRing from "@/components/lifecycle/OnboardingProgressRing.vue";

const route = useRoute();

const onboarding = createResource({
	url: "frappe.client.get",
	auto: false,
});

// The router can reuse this page component when navigating from one onboarding
// to another, so fetch from the current route parameter instead of capturing it
// only once during setup.
watch(
	() => route.params.name,
	(name) => {
		if (!name) return;
		onboarding.fetch({ doctype: "Employee Onboarding", name });
	},
	{ immediate: true },
);

const activities = computed(() => onboarding.data?.activities || []);
const taskNames = computed(() => activities.value.map((a) => a.task).filter(Boolean));

const taskList = createResource({
	url: "frappe.client.get_list",
	auto: false,
});

watch(
	taskNames,
	(names) => {
		if (!names.length) return;
		taskList.fetch({
			doctype: "Task",
			fields: ["name", "subject", "status", "description"],
			filters: { name: ["in", names] },
			order_by: "creation asc",
		});
	},
	{ immediate: true },
);

// Merge each activity with its task so the checklist can show the activity's
// own label (activity_name) alongside the task's live status — the two carry
// different information and neither alone is enough to read the row.
const checklist = computed(() => {
	const byName = new Map((taskList.data || []).map((t) => [t.name, t]));
	return activities.value
		.filter((a) => a.task)
		.map((a) => ({ ...a, taskDoc: byName.get(a.task) }))
		.filter((a) => a.taskDoc);
});

const completedCount = computed(
	() => checklist.value.filter((a) => a.taskDoc.status === "Completed").length,
);

async function completeTask(row) {
	if (row.taskDoc.status === "Completed") return;
	// Optimistic update so the ring and row feel instant.
	const previous = row.taskDoc.status;
	row.taskDoc.status = "Completed";
	try {
		await call("frappe.client.set_value", {
			doctype: "Task",
			name: row.task,
			fieldname: { status: "Completed" },
		});
	} catch (e) {
		row.taskDoc.status = previous;
	}
}

function statusClass(status) {
	switch (status) {
		case "Completed":
			return "text-ink-green-7";
		case "Cancelled":
			return "text-ink-red-7";
		case "In Progress":
			return "text-ink-blue-7";
		default:
			return "text-ink-gray-5";
	}
}

// Task.description is a Text Editor fieldtype (stored HTML). Server-side
// sanitisation on write isn't guaranteed for every write path (db_set,
// ignore_xss_filter, imports), so it's sanitised here before rendering —
// same rationale as RecordFieldView.vue's safeHtml.
function safeDescription(html) {
	return DOMPurify.sanitize(String(html ?? ""));
}
</script>

<template>
	<BPage>
		<BHeader :title="onboarding.data?.employee_name || __('Onboarding')">
			<template #title>
				<div class="flex items-center gap-2">
					<AppBackButton :to="{ name: 'Recruitment', params: { tab: 'onboarding' } }" />
					<AppBreadcrumbs :items="[{ label: __('HR'), route: { name: 'HR' } }, { label: __('Recruitment'), route: { name: 'Recruitment', params: { tab: 'onboarding' } } }, { label: onboarding.data?.employee_name || __('Onboarding') }]" />
				</div>
			</template>
		</BHeader>

		<div
			v-if="onboarding.loading && !onboarding.data"
			class="py-12 text-center text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>
		<div
			v-else-if="onboarding.error"
			class="py-12 text-center text-ink-red-7"
			role="alert"
		>
			{{ __("Unable to load this onboarding.") }}
		</div>

		<div v-else-if="onboarding.data" data-area="recruitment" class="space-y-4 p-4">
			<div
				class="flex items-center justify-between rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-5"
			>
				<div>
					<p class="text-xl font-semibold text-ink-gray-9">
						{{ onboarding.data.employee_name }}
					</p>
					<p class="text-sm text-ink-gray-5">
						{{ onboarding.data.designation }} · {{ onboarding.data.department }}
					</p>
					<Badge class="mt-2">{{ onboarding.data.boarding_status }}</Badge>
				</div>
				<OnboardingProgressRing
					:completed="completedCount"
					:total="checklist.length"
					:size="96"
				/>
			</div>

			<div class="rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-5">
				<h2 class="mb-3 font-semibold text-ink-gray-9">{{ __("Activities") }}</h2>

				<div v-if="taskList.loading" class="py-6 text-center text-sm text-ink-gray-5">
					{{ __("Loading…") }}
				</div>
				<div
					v-else-if="taskList.error"
					class="py-6 text-center text-sm text-ink-red-7"
					role="alert"
				>
					{{ __("Unable to load onboarding activities.") }}
				</div>

				<ul v-else class="space-y-3">
					<li
						v-for="row in checklist"
						:key="row.task"
						class="rounded-lg border border-outline-gray-1 p-4"
					>
						<div class="flex items-start justify-between gap-3">
							<div class="flex items-start gap-2">
								<CheckCircle2
									v-if="row.taskDoc.status === 'Completed'"
									class="mt-0.5 h-4 w-4 shrink-0 text-ink-green-7"
									aria-hidden="true"
								/>
								<Circle
									v-else
									class="mt-0.5 h-4 w-4 shrink-0 text-ink-gray-4"
									aria-hidden="true"
								/>
								<div>
									<p class="font-medium text-ink-gray-9">
										{{ row.activity_name }}
									</p>
									<p class="text-xs text-ink-gray-5">
										{{ row.taskDoc.subject }}
									</p>
								</div>
							</div>
							<span
								class="shrink-0 text-sm"
								:class="statusClass(row.taskDoc.status)"
							>
								{{ row.taskDoc.status }}
							</span>
						</div>

						<!-- eslint-disable-next-line vue/no-v-html -- sanitised via DOMPurify, see safeDescription. -->
						<div
							v-if="row.taskDoc.description"
							class="prose prose-sm mt-3 max-w-none text-sm text-ink-gray-6"
							v-html="safeDescription(row.taskDoc.description)"
						/>

						<div class="mt-3 flex justify-end">
							<Button
								v-if="row.taskDoc.status !== 'Completed'"
								variant="solid"
								@click="completeTask(row)"
							>
								{{ __("Complete") }}
							</Button>
						</div>
					</li>
				</ul>

				<p
					v-if="!checklist.length && !taskList.loading"
					class="py-6 text-center text-sm text-ink-gray-5"
				>
					{{ __("No onboarding activities yet.") }}
				</p>
			</div>
		</div>
	</BPage>
</template>
