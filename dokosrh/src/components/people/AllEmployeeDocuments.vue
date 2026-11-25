<script setup>
import { computed } from "vue";
import { FileText, ExternalLink } from "lucide-vue-next";
import AppErrorState from "@/components/AppErrorState.vue";

const props = defineProps({
	resource: { type: Object, required: true },
});
const emit = defineEmits(["refresh"]);
const _ = (text, values) => (values ? __(text, values) : __(text));

const documents = computed(() =>
	[...(props.resource.data?.documents || [])].sort((a, b) =>
		String(b.modified || "").localeCompare(String(a.modified || "")),
	),
);
</script>

<template>
	<div class="space-y-4">
		<section class="rounded-xl border border-outline-gray-2 bg-[var(--surface-white)]" aria-labelledby="all-employee-documents-title">
			<header class="flex flex-col gap-3 border-b border-outline-gray-1 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
				<div class="flex items-center gap-3">
					<div class="flex h-9 w-9 items-center justify-center rounded-lg bg-surface-gray-2"><FileText class="h-5 w-5 text-ink-gray-7" /></div>
					<div>
						<h3 id="all-employee-documents-title" class="text-base font-semibold text-ink-gray-9">{{ _("All documents") }}</h3>
						<p class="text-sm text-ink-gray-5">{{ _("{0} documents", [documents.length]) }}</p>
					</div>
				</div>
				<Button variant="subtle" :loading="resource.loading" @click="emit('refresh')">{{ _("Refresh") }}</Button>
			</header>

			<div v-if="resource.loading && !resource.data" class="p-10 text-center text-sm text-ink-gray-5">{{ _("Loading documents…") }}</div>
			<AppErrorState v-else-if="resource.error" :error="resource.error" :retry="() => emit('refresh')" />
			<div v-else-if="!documents.length" class="p-10 text-center">
				<FileText class="mx-auto h-8 w-8 text-ink-gray-5" />
				<p class="mt-3 text-sm font-medium text-ink-gray-8">{{ _("No documents found") }}</p>
				<p class="mt-1 text-xs text-ink-gray-5">{{ _("No employee documents are currently available.") }}</p>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1">
				<li v-for="document in documents" :key="document.name" class="flex items-center justify-between gap-4 px-5 py-3 transition-colors hover:bg-surface-gray-1">
					<div class="flex min-w-0 items-center gap-3">
						<Avatar :label="document.employee_name || document.employee || _('Employee')" size="sm" />
						<div class="min-w-0">
							<p class="truncate text-sm font-medium text-ink-gray-9">{{ document.document_type }}</p>
							<p class="truncate text-xs text-ink-gray-5">{{ document.employee_name || document.employee }}</p>
						</div>
					</div>
					<div class="flex shrink-0 items-center gap-2">
						<BBadge :theme="document.side === 'Employee' ? 'orange' : 'blue'">{{ document.side === "Employee" ? _("Employee") : _("Employer") }}</BBadge>
						<BBadge v-if="document.is_confidential" theme="violet">{{ _("Confidential") }}</BBadge>
						<span v-if="document.valid_until" class="hidden text-xs text-ink-gray-5 sm:inline">{{ _("Valid until") }} {{ document.valid_until }}</span>
						<a v-if="document.file" :href="document.file" target="_blank" rel="noopener" class="flex items-center gap-1 rounded-md px-2 py-1.5 text-xs font-medium text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3">
							{{ _("Open") }} <ExternalLink class="h-3.5 w-3.5" aria-hidden="true" />
						</a>
					</div>
				</li>
			</ul>
		</section>
	</div>
</template>
