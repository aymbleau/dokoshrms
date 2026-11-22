<script setup>
import { computed, watch } from "vue";
import { createResource } from "frappe-ui";
import { BAvatar } from "dokos-ui";
import { formatDate } from "@/utils/format";

const props = defineProps({
	doctype: { type: String, required: true },
	name: { type: String, required: true },
});

// ── Comments (reuses the same whitelisted endpoint as RecordComments) ────────
const comments = createResource({ url: "hrms.api.dokosrh.get_record_comments" });

function fetchComments() {
	if (!props.doctype || !props.name) return;
	comments.fetch({ doctype: props.doctype, name: props.name });
}

watch(() => [props.doctype, props.name], fetchComments, { immediate: true });

// ── Versions (document field-level changes, native Frappe doctype) ──────────
const versions = createResource({ url: "hrms.api.dokosrh.get_record_versions" });

function fetchVersions() {
	if (!props.doctype || !props.name) return;
	versions.fetch({ doctype: props.doctype, name: props.name });
}

watch(() => [props.doctype, props.name], fetchVersions, { immediate: true });

// ── Merge into a unified timeline ───────────────────────────────────────────
const timeline = computed(() => {
	const items = [];

	for (const c of comments.data || []) {
		items.push({
			key: `c-${c.name}`,
			type: "comment",
			owner: c.comment_by || c.owner,
			content: c.content,
			creation: c.creation,
		});
	}

	for (const v of versions.data || []) {
		if (v.action === "created") {
			items.push({
				key: `v-${v.name}`,
				type: "version",
				owner: v.owner,
				content: __("Created this record"),
				creation: v.creation,
			});
			continue;
		}
		if (!v.fields) continue;
		items.push({
			key: `v-${v.name}`,
			type: "version",
			owner: v.owner,
			content: __("Modified {0}", [v.fields]),
			creation: v.creation,
		});
	}

	items.sort((a, b) => new Date(b.creation) - new Date(a.creation));
	return items;
});
</script>

<template>
	<aside class="rounded-lg border border-outline-gray-2 bg-surface-white p-4">
		<h3 class="mb-3 text-xs font-semibold uppercase tracking-wide text-ink-gray-5">
			{{ __("Activity") }}
		</h3>

		<div
			v-if="comments.loading && !timeline.length"
			class="text-center text-xs text-ink-gray-5"
		>
			{{ __("Loading…") }}
		</div>
		<p v-else-if="!timeline.length" class="text-xs text-ink-gray-4">
			{{ __("No activity yet") }}
		</p>

		<ul v-else class="space-y-3">
			<li v-for="item in timeline" :key="item.key" class="flex gap-2.5">
				<BAvatar :label="item.owner" size="xs" class="mt-0.5 shrink-0" />
				<div class="min-w-0 flex-1">
					<p class="text-xs text-ink-gray-7">
						<span class="font-medium">{{ item.owner }}</span>
						<span v-if="item.type === 'comment'" class="ml-1 inline-block">
							{{ __("commented") }}
						</span>
						<span v-else class="ml-1 inline-block">
							{{ item.content }}
						</span>
					</p>
					<p class="mt-0.5 text-xs text-ink-gray-4">
						{{ formatDate(item.creation) }}
					</p>
				</div>
			</li>
		</ul>
	</aside>
</template>
