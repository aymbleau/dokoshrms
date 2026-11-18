<script setup>
// The employee's document vault, split by who owes what: documents the employee
// supplies vs documents the employer issues, plus the mandatory ones still
// missing. Confidential documents the viewer may not see were already filtered
// out server-side by Employee Vault Document's own row-level permission rules.
import { computed } from "vue";
import { BBadge } from "dokos-ui";
import { AlertTriangle, ExternalLink } from "lucide-vue-next";
import AppEmptyState from "@/components/AppEmptyState.vue";
import { formatDate } from "@/utils/format";
import { detailRoute, hasDetailPage } from "@/utils/recordRoute";
import dayjs from "@/utils/dayjs";

const props = defineProps({
	payload: { type: Object, default: () => ({}) },
});

const documents = computed(() => props.payload.documents || []);
const missing = computed(() => props.payload.missing || []);

const bySide = (side) => documents.value.filter((d) => d.side === side);

const EXPIRY_WARNING_DAYS = 60;
function expiryState(doc) {
	if (!doc.valid_until) return null;
	const days = dayjs(doc.valid_until).diff(dayjs(), "day");
	if (days < 0) return { theme: "red", label: __("Expired") };
	if (days <= EXPIRY_WARNING_DAYS) return { theme: "orange", label: __("Expires soon") };
	return null;
}

const documentRoute = (doc) =>
	hasDetailPage("Employee Vault Document") ? detailRoute("Employee Vault Document", doc.name) : null;
</script>

<template>
	<div class="space-y-4">
		<!-- Missing mandatory documents lead: they are the actionable part. -->
		<section
			v-if="missing.length"
			class="rounded-lg border border-outline-amber-2 bg-surface-amber-1 p-4"
			role="region"
			:aria-label="__('Missing documents')"
		>
			<h3 class="flex items-center gap-2 text-sm font-semibold text-ink-amber-3">
				<AlertTriangle class="h-4 w-4" aria-hidden="true" />
				{{ __("Still to provide") }}
			</h3>
			<ul class="mt-2 flex flex-wrap gap-2">
				<li v-for="item in missing" :key="item.name || item">
					<BBadge theme="orange" variant="subtle">
						{{ item.document_type || item.name || item }}
					</BBadge>
				</li>
			</ul>
		</section>

		<AppEmptyState
			v-if="!documents.length"
			icon="lucide-folder"
			:title="__('No documents')"
			:description="__('Nothing has been filed for this employee yet.')"
		/>

		<div v-else class="grid grid-cols-1 gap-4 lg:grid-cols-2">
			<section
				v-for="side in ['Employee', 'Employer']"
				:key="side"
				class="rounded-lg border border-outline-gray-2 bg-surface-white"
			>
				<div class="border-b border-outline-gray-1 px-4 py-3">
					<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
						{{
							side === "Employee"
								? __("Provided by the employee")
								: __("Issued by the employer")
						}}
					</h3>
				</div>
				<AppEmptyState
					v-if="!bySide(side).length"
					icon="lucide-folder"
					:title="__('Nothing here')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="doc in bySide(side)"
						:key="doc.name"
						class="flex items-center justify-between gap-3 px-4 py-2.5"
					>
						<div class="min-w-0">
							<component
								:is="documentRoute(doc) ? 'router-link' : 'span'"
								:to="documentRoute(doc)"
								class="block truncate text-sm font-medium text-ink-gray-9"
								:class="
									documentRoute(doc)
										? 'underline decoration-ink-gray-5 underline-offset-2 hover:decoration-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3'
										: ''
								"
							>
								{{ doc.document_type }}
							</component>
							<p class="text-xs text-ink-gray-5">
								<span v-if="doc.valid_until">
									{{ __("Valid until {0}", [formatDate(doc.valid_until)]) }}
								</span>
								<span v-else>{{ __("No expiry") }}</span>
							</p>
						</div>
						<div class="flex shrink-0 items-center gap-2">
							<BBadge v-if="doc.is_confidential" theme="violet" variant="subtle">
								{{ __("Confidential") }}
							</BBadge>
							<BBadge
								v-if="expiryState(doc)"
								:theme="expiryState(doc).theme"
								variant="subtle"
							>
								{{ expiryState(doc).label }}
							</BBadge>
							<a
								v-if="doc.file"
								:href="doc.file"
								target="_blank"
								rel="noopener"
								class="rounded p-1 text-ink-gray-5 hover:text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:aria-label="__('Open {0}', [doc.document_type])"
							>
								<ExternalLink class="h-4 w-4" aria-hidden="true" />
							</a>
						</div>
					</li>
				</ul>
			</section>
		</div>
	</div>
</template>
