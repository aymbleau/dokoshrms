<script setup>
// "HR Requests" — the employee's own tickets plus the knowledge base, so a question
// can be answered without raising a ticket at all.
//
// Backed by the helpdesk app through hrms.integrations.helpdesk. When that app is
// not installed the page says so plainly rather than rendering an empty shell.
import { computed, ref } from "vue";
import { createResource, toast, Dialog } from "frappe-ui";
import SectionCard from "@/components/SectionCard.vue";
import AppEmptyState from "@/components/AppEmptyState.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import { formatDate } from "@/utils/format";
import { errorMessage } from "@/utils/errors";
import AppBackButton from "@/components/AppBackButton.vue";
import AppBreadcrumbs from "@/components/AppBreadcrumbs.vue";

const myRequests = createResource({
	url: "hrms.integrations.helpdesk.get_my_requests",
	auto: true,
});

const kbQuery = ref("");
const knowledgeBase = createResource({
	url: "hrms.integrations.helpdesk.search_knowledge_base",
	makeParams: () => ({ query: kbQuery.value }),
	auto: true,
});

const createRequest = createResource({ url: "hrms.integrations.helpdesk.create_request" });

const available = computed(() => myRequests.data?.available !== false);
const tickets = computed(() => myRequests.data?.tickets || []);
const ticketTypes = computed(() => myRequests.data?.ticket_types || []);
const articles = computed(() => knowledgeBase.data || []);

const showNew = ref(false);
const form = ref({ subject: "", description: "", ticket_type: null });

function openNew() {
	form.value = { subject: "", description: "", ticket_type: null };
	showNew.value = true;
}

async function submitRequest() {
	try {
		await createRequest.submit({ ...form.value });
		showNew.value = false;
		myRequests.reload();
		toast.success(__("Request sent"));
	} catch (err) {
		toast.error(errorMessage(err) || __("Could not send the request"));
	}
}
</script>

<template>
	<BPage>
		<BHeader :title="__('HR Requests')">
			<template #title>
				<div class="flex items-center gap-2">
				<AppBackButton :to="{ name: 'Home' }" />
				<AppBreadcrumbs :items="[{ label: __('My Space'), route: { name: 'Home' } }, { label: __('HR Requests') }]" />
				</div>
			</template>
			<template #actions>
				<Button v-if="available" variant="solid" @click="openNew">
					{{ __("New request") }}
				</Button>
			</template>
		</BHeader>

		<AppEmptyState
			v-if="!myRequests.loading && !available"
			icon="lucide-inbox"
			:title="__('HR request management is not enabled')"
			:description="__('Ask your administrator to install the Helpdesk application.')"
		/>

		<div v-else class="space-y-4">
			<SectionCard :title="__('Knowledge base')">
				<template #actions>
					<FormControl
						v-model="kbQuery"
						type="text"
						:placeholder="__('Search articles…')"
						:aria-label="__('Search the knowledge base')"
						@input="knowledgeBase.reload()"
					/>
				</template>
				<AppEmptyState
					v-if="!articles.length"
					icon="lucide-book-open"
					:title="__('No articles')"
					:description="__('Nothing published matches your search yet.')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li v-for="article in articles" :key="article.name" class="py-2">
						<a
							:href="`/helpdesk/kb-public/articles/${article.name}`"
							target="_blank"
							rel="noopener"
							class="rounded text-sm text-ink-gray-8 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						>
							{{ article.title }}
						</a>
						<p v-if="article.category" class="text-xs text-ink-gray-5">
							{{ article.category }}
						</p>
					</li>
				</ul>
			</SectionCard>

			<SectionCard :title="__('My requests')">
				<AppEmptyState
					v-if="!tickets.length"
					icon="lucide-inbox"
					:title="__('No requests yet')"
					:description="__('Raise a request and the HR team will pick it up.')"
				/>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li
						v-for="ticket in tickets"
						:key="ticket.name"
						class="flex flex-wrap items-center justify-between gap-2 py-2"
					>
						<div class="min-w-0">
							<p class="truncate text-sm text-ink-gray-8">{{ ticket.subject }}</p>
							<p class="text-xs text-ink-gray-5">
								{{ ticket.ticket_type || __("Uncategorised") }} ·
								{{ formatDate(ticket.creation) }}
							</p>
						</div>
						<StatusBadge :status="ticket.status" />
					</li>
				</ul>
			</SectionCard>
		</div>

		<Dialog v-model="showNew" :title="__('New HR request')">
			<template #default>
				<div class="space-y-3">
					<FormControl
						v-model="form.subject"
						type="text"
						:label="__('Subject')"
						required
					/>
					<FormControl
						v-model="form.ticket_type"
						type="select"
						:label="__('Category')"
						:options="ticketTypes"
					/>
					<FormControl
						v-model="form.description"
						type="textarea"
						:label="__('Details')"
						:rows="5"
					/>
				</div>
			</template>
			<template #actions>
				<Button variant="subtle" @click="showNew = false">{{ __("Cancel") }}</Button>
				<Button
					variant="solid"
					:loading="createRequest.loading"
					:disabled="!form.subject"
					@click="submitRequest"
				>
					{{ __("Send") }}
				</Button>
			</template>
		</Dialog>
	</BPage>
</template>
