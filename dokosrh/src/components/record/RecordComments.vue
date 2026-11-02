<script setup>
// Comments at the bottom of a record page. Generic to every allow-listed
// doctype — there is no reason to restrict it to one, and the backend already
// permission-gates per record (read access to view, read access to post).
//
// Listing is a lean dokosrh-local endpoint (get_docinfo bundles attachments,
// versions, assignments, … we don't need). Posting reuses Frappe core's own
// permission-checked frappe.desk.form.utils.add_comment rather than a new
// dokosrh endpoint, so a comment posted here is identical to one posted from
// desk's own timeline.
import { computed, ref, watch } from "vue";
import { createResource, toast } from "frappe-ui";
import DOMPurify from "dompurify";
import { BAvatar } from "dokos-ui";
import { session } from "@/data/session";
import { formatDate } from "@/utils/format";
import { errorMessage } from "@/utils/errors";

const props = defineProps({
	doctype: { type: String, required: true },
	name: { type: String, required: true },
});

const draft = ref("");

const comments = createResource({ url: "hrms.api.records.get_record_comments" });

function reload() {
	if (!props.doctype || !props.name) return;
	comments.fetch({ doctype: props.doctype, name: props.name });
}

watch(() => [props.doctype, props.name], reload, { immediate: true });

const rows = computed(() => comments.data || []);

function safeHtml(content) {
	return DOMPurify.sanitize(String(content ?? ""));
}

const postComment = createResource({ url: "frappe.desk.form.utils.add_comment" });

async function post() {
	const content = draft.value.trim();
	if (!content) return;
	try {
		await postComment.submit({
			reference_doctype: props.doctype,
			reference_name: props.name,
			content,
			comment_email: session.user?.name,
			comment_by: session.user?.full_name,
		});
		draft.value = "";
		reload();
	} catch {
		toast.error(errorMessage(postComment.error) || __("Could not post comment"));
	}
}
</script>

<template>
	<section class="rounded-lg border border-outline-gray-2 bg-surface-white">
		<div class="border-b border-outline-gray-1 px-4 py-3">
			<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
				{{ __("Comments") }}
			</h3>
		</div>

		<div class="space-y-4 px-4 py-4">
			<div class="flex gap-3">
				<textarea
					v-model="draft"
					rows="2"
					class="w-full resize-y rounded-md border border-outline-gray-2 bg-surface-white p-2 text-sm text-ink-gray-8 focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					:placeholder="__('Write a comment…')"
					@keydown.meta.enter="post"
					@keydown.ctrl.enter="post"
				/>
			</div>
			<div class="flex justify-end">
				<Button
					variant="solid"
					:loading="postComment.loading"
					:disabled="!draft.trim()"
					@click="post"
				>
					{{ __("Comment") }}
				</Button>
			</div>

			<div
				v-if="comments.loading && !rows.length"
				class="text-center text-sm text-ink-gray-5"
			>
				{{ __("Loading…") }}
			</div>
			<p v-else-if="!rows.length" class="text-sm text-ink-gray-5">
				{{ __("No comments yet.") }}
			</p>

			<div v-else class="space-y-4">
				<div v-for="comment in rows" :key="comment.name" class="flex gap-3">
					<BAvatar :label="comment.comment_by || comment.owner" size="sm" />
					<div class="min-w-0 flex-1">
						<div class="flex items-baseline gap-2">
							<span class="text-sm font-medium text-ink-gray-8">{{
								comment.comment_by || comment.owner
							}}</span>
							<span class="text-xs text-ink-gray-5">{{
								formatDate(comment.creation)
							}}</span>
						</div>
						<!-- eslint-disable-next-line vue/no-v-html -- sanitised via safeHtml(). -->
						<div
							class="prose prose-sm mt-0.5 max-w-none text-ink-gray-8"
							v-html="safeHtml(comment.content)"
						/>
					</div>
				</div>
			</div>
		</div>
	</section>
</template>
