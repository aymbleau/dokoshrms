<script setup>
// Bespoke detail page for one Job Applicant, on its own route — same precedent
// as OnboardingDetail: a generic Record page can't carry a real timeline, so
// this deviates via getRowRoute on the recruitmentArea "applicants" tab.
//
// Fields used are exactly what recruitmentArea's tab configs already query
// (Job Applicant: applicant_name, email_id, job_title, status · Interview:
// job_applicant, interview_type, designation, scheduled_on, status), so
// nothing here assumes fields the app doesn't already rely on elsewhere.
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { createResource } from "frappe-ui";
import { Mail, Briefcase, CalendarClock } from "lucide-vue-next";
import StatusBadge from "@/components/StatusBadge.vue";

const route = useRoute();
const router = useRouter();

const applicant = createResource({
	url: "frappe.client.get",
	params: { doctype: "Job Applicant", name: route.params.name },
	auto: true,
});

const interviews = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Interview",
		fields: ["name", "interview_type", "designation", "scheduled_on", "status"],
		filters: { job_applicant: route.params.name },
		order_by: "scheduled_on asc",
	},
	auto: true,
});

const offer = createResource({
	url: "frappe.client.get_list",
	params: {
		doctype: "Job Offer",
		fields: ["name", "status", "offer_date"],
		filters: { job_applicant: route.params.name },
		order_by: "offer_date desc",
		limit_page_length: 1,
	},
	auto: true,
});

const latestOffer = computed(() => offer.data?.[0] || null);

// "Next up" is the earliest interview that hasn't happened yet — the one thing
// a recruiter opening this page actually wants to see first.
const now = new Date();
const nextInterview = computed(
	() =>
		(interviews.data || []).find(
			(i) => i.scheduled_on && new Date(i.scheduled_on) >= now && i.status !== "Cleared",
		) || null,
);

function initials(name) {
	if (!name) return "?";
	return name
		.split(" ")
		.map((p) => p[0])
		.slice(0, 2)
		.join("")
		.toUpperCase();
}

function formatWhen(dt) {
	if (!dt) return "";
	return new Date(dt).toLocaleString(undefined, {
		day: "numeric",
		month: "short",
		hour: "2-digit",
		minute: "2-digit",
	});
}

function backToRecruitment() {
	router.push({ name: "Recruitment", params: { tab: "applicants" } });
}
</script>

<template>
	<BPage>
		<BHeader :title="__('Applicant')">
			<template #actions>
				<Button variant="subtle" @click="backToRecruitment">
					{{ __("Back to Applicants") }}
				</Button>
			</template>
		</BHeader>

		<div v-if="applicant.loading && !applicant.data" class="py-12 text-center text-ink-gray-5">
			{{ __("Loading…") }}
		</div>

		<div v-else-if="applicant.data" data-area="recruitment" class="space-y-4 p-4">
			<!-- Header: avatar, identity, status, next-interview callout -->
			<div class="rounded-xl border border-outline-gray-2 bg-white p-5">
				<div class="flex flex-wrap items-start justify-between gap-4">
					<div class="flex items-center gap-4">
						<div
							class="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[var(--area-tint,theme(colors.surface.gray.2))] text-lg font-semibold text-[var(--area-ink,theme(colors.ink.gray.8))]"
						>
							{{ initials(applicant.data.applicant_name) }}
						</div>
						<div>
							<h1 class="text-xl font-semibold text-ink-gray-9">
								{{ applicant.data.applicant_name }}
							</h1>
							<p class="mt-0.5 flex items-center gap-1 text-sm text-ink-gray-5">
								<Mail class="h-3.5 w-3.5" aria-hidden="true" />
								{{ applicant.data.email_id }}
							</p>
							<p class="mt-0.5 flex items-center gap-1 text-sm text-ink-gray-5">
								<Briefcase class="h-3.5 w-3.5" aria-hidden="true" />
								{{ applicant.data.job_title }}
							</p>
						</div>
					</div>
					<StatusBadge :status="applicant.data.status" />
				</div>

				<!-- Signature element: the next-interview callout, animated in, not a
				     static fact buried in the timeline below. -->
				<div
					v-if="nextInterview"
					class="mt-4 flex items-center gap-3 rounded-lg border border-[var(--area-line,theme(colors.outline.gray.2))] bg-[var(--area-tint,theme(colors.surface.gray.1))] p-3 motion-safe:animate-[fadein_0.4s_ease-out]"
				>
					<CalendarClock class="h-5 w-5 shrink-0 text-[var(--area-ink,theme(colors.ink.gray.8))]" aria-hidden="true" />
					<div class="text-sm">
						<span class="font-medium text-ink-gray-9">{{ __("Next up") }}:</span>
						{{ nextInterview.interview_type }} — {{ formatWhen(nextInterview.scheduled_on) }}
					</div>
				</div>

				<div v-if="latestOffer" class="mt-3 flex items-center gap-2 text-sm text-ink-gray-6">
					{{ __("Offer") }}
					<StatusBadge :status="latestOffer.status" />
					<span class="text-ink-gray-5">{{ formatWhen(latestOffer.offer_date) }}</span>
				</div>
			</div>

			<!-- Vertical timeline of interviews -->
			<div class="rounded-xl border border-outline-gray-2 bg-white p-5">
				<h2 class="mb-4 text-sm font-semibold uppercase tracking-wide text-ink-gray-6">
					{{ __("Interview timeline") }}
				</h2>

				<div v-if="interviews.loading" class="py-6 text-center text-sm text-ink-gray-5">
					{{ __("Loading…") }}
				</div>

				<ol v-else-if="interviews.data?.length" class="relative space-y-6 pl-6">
					<li
						v-for="(interview, i) in interviews.data"
						:key="interview.name"
						class="relative"
					>
						<!-- Connecting line -->
						<span
							v-if="i < interviews.data.length - 1"
							class="absolute left-[-17px] top-5 h-full w-px bg-outline-gray-2"
							aria-hidden="true"
						/>
						<!-- Dot -->
						<span
							class="absolute left-[-21px] top-1 h-3 w-3 rounded-full border-2 border-white ring-2"
							:class="
								interview.name === nextInterview?.name
									? 'bg-[var(--area-ink,theme(colors.ink.gray.9))] ring-[var(--area-ink,theme(colors.ink.gray.9))]/30 motion-safe:animate-pulse'
									: 'bg-outline-gray-3 ring-transparent'
							"
							aria-hidden="true"
						/>

						<div class="flex flex-wrap items-center justify-between gap-2">
							<div>
								<p class="font-medium text-ink-gray-9">{{ interview.interview_type }}</p>
								<p class="text-xs text-ink-gray-5">{{ interview.designation }}</p>
							</div>
							<div class="flex items-center gap-2">
								<span class="text-xs text-ink-gray-5">{{ formatWhen(interview.scheduled_on) }}</span>
								<StatusBadge :status="interview.status" />
							</div>
						</div>
					</li>
				</ol>

				<p v-else class="py-6 text-center text-sm text-ink-gray-5">
					{{ __("No interviews scheduled yet.") }}
				</p>
			</div>
		</div>
	</BPage>
</template>

<style scoped>
@keyframes fadein {
	from {
		opacity: 0;
		transform: translateY(-4px);
	}
	to {
		opacity: 1;
		transform: translateY(0);
	}
}
</style>