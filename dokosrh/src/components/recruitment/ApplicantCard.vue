<script setup>
import { userLocale } from "@/utils/format";
import { BBadge } from "dokos-ui";
import { statusTheme } from "@/data/statusColors";
import {
	Mail,
	Briefcase,
	CalendarDays,
	Clock,
} from "lucide-vue-next";

const props = defineProps({
	applicant: {
		type: Object,
		required: true,
	},
	status: {
		type: String,
		required: true,
	},
});

function initials(name) {
	return (
		name
			?.split(" ")
			.filter(Boolean)
			.map((n) => n[0])
			.join("")
			.substring(0, 2)
			.toUpperCase() || "?"
	);
}

function formatDate(date) {
	if (!date) return "";

	return new Date(date).toLocaleDateString(userLocale(), {
		day: "numeric",
		month: "short",
	});
}

function formatInterviewDate(date) {
	if (!date) return "";

	return new Date(`${date}T00:00:00`).toLocaleDateString(userLocale(), {
		day: "numeric",
		month: "short",
	});
}

function formatTime(time) {
	if (!time) return "";

	return String(time).slice(0, 5);
}

function interviewStatusLabel(status) {
	const labels = {
		Pending: __("Pending"),
		"Under Review": __("Under Review"),
		Cleared: __("Cleared"),
		Rejected: __("Rejected"),
		Cancelled: __("Cancelled"),
	};

	return labels[status] || status;
}
</script>

<template>
	<div
		class="cursor-grab rounded-xl border border-outline-gray-2 bg-[var(--surface-white)] p-4 transition-all hover:-translate-y-0.5 hover:shadow-md active:cursor-grabbing active:translate-y-0">
		<!-- ============================================================= -->
		<!-- Identity                                                       -->
		<!-- ============================================================= -->

		<div class="flex items-start gap-3">
			<div
				class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-sm font-semibold text-ink-gray-7">
				{{ initials(applicant.applicant_name) }}
			</div>

			<div class="min-w-0 flex-1">
				<p class="truncate text-sm font-semibold text-ink-gray-9" :title="applicant.applicant_name">
					{{ applicant.applicant_name }}
				</p>

				<div v-if="applicant.email_id" class="mt-0.5 flex min-w-0 items-center gap-1.5 text-xs text-ink-gray-5">
					<Mail class="h-3 w-3 shrink-0" />

					<span class="truncate" :title="applicant.email_id">
						{{ applicant.email_id }}
					</span>
				</div>
			</div>
		</div>

		<!-- ============================================================= -->
		<!-- Position                                                       -->
		<!-- ============================================================= -->

		<div class="mt-4 space-y-1">
			<div v-if="
				applicant.job_opening?.designation ||
				applicant.job_title
			" class="flex min-w-0 items-center gap-2 text-sm text-ink-gray-8">
				<Briefcase class="h-4 w-4 shrink-0 text-ink-gray-5" />

				<span class="truncate" :title="applicant.job_opening?.designation ||
					applicant.job_title
					">
					{{
						applicant.job_opening?.designation ||
						applicant.job_title
					}}
				</span>
			</div>

			<p v-if="applicant.job_opening?.job_title" class="truncate pl-6 text-xs text-ink-gray-5"
				:title="applicant.job_opening.job_title">
				{{ applicant.job_opening.job_title }}
			</p>
		</div>

		<!-- ============================================================= -->
		<!-- Department / Offer                                             -->
		<!-- ============================================================= -->

		<div v-if="
			applicant.job_opening?.department ||
			applicant.offer
		" class="mt-3 space-y-1.5 text-xs">
			<div v-if="applicant.job_opening?.department" class="text-ink-gray-5">
				{{ applicant.job_opening.department }}
			</div>

			<div v-if="applicant.offer" class="flex items-center gap-1.5 font-medium text-ink-amber-7">
				<span aria-hidden="true">💼</span>

				<span>
					{{ applicant.offer.status }}
				</span>
			</div>
		</div>

		<!-- ============================================================= -->
		<!-- Next interview                                                  -->
		<!-- ============================================================= -->

		<div v-if="applicant.next_interview" class="mt-4 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3">
			<div class="flex items-start gap-2.5">
				<div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-[var(--surface-white)]">
					<CalendarDays class="h-3.5 w-3.5 text-ink-gray-6" />
				</div>

				<div class="min-w-0 flex-1">
					<div class="flex items-start justify-between gap-2">
						<p class="truncate text-xs font-semibold text-ink-gray-8" :title="applicant.next_interview.interview_type
							">
							{{
								applicant.next_interview.interview_type
							}}
						</p>

						<BBadge
							class="shrink-0"
							size="xs"
							:theme="statusTheme(applicant.next_interview.status)"
							variant="subtle"
						>
							{{ interviewStatusLabel(applicant.next_interview.status) }}
						</BBadge>
					</div>

					<div class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-gray-5">
						<span v-if="
							applicant.next_interview.scheduled_on
						" class="flex items-center gap-1">
							<CalendarDays class="h-3 w-3" />

							{{
								formatInterviewDate(
									applicant.next_interview
										.scheduled_on,
								)
							}}
						</span>

						<span v-if="
							applicant.next_interview.from_time
						" class="flex items-center gap-1">
							<Clock class="h-3 w-3" />

							{{
								formatTime(
									applicant.next_interview
										.from_time,
								)
							}}

							<span v-if="
								applicant.next_interview
									.to_time
							">
								→
								{{
									formatTime(
										applicant.next_interview
											.to_time,
									)
								}}
							</span>
						</span>
					</div>
				</div>
			</div>
		</div>

		<!-- ============================================================= -->
		<!-- Footer                                                          -->
		<!-- ============================================================= -->

		<div class="mt-4 flex items-center justify-between gap-2 border-t border-outline-gray-2 pt-3">
			<span class="truncate rounded-full bg-surface-gray-2 px-2 py-1 text-xs font-medium text-ink-gray-6"
				:title="status">
				{{ status }}
			</span>

			<span class="flex shrink-0 items-center gap-1 text-xs text-ink-gray-5">
				<CalendarDays class="h-3 w-3" />

				{{ formatDate(applicant.creation) }}
			</span>
		</div>
	</div>
</template>