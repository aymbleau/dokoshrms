<script setup>
// The "send for signature" panel on a record page. Calls
// hrms.integrations.esignature directly (like Requests.vue calls
// hrms.integrations.helpdesk) rather than through get_record/dokosrh.py — the
// bridge already owns its own availability/eligibility/permission checks, so
// there's nothing dokosrh.py needs to add on top.
//
// eligible=false (app not installed, or this document's type isn't flagged
// signable) renders nothing — most Employee Documents will never show this.
import { computed, onMounted, ref, watch } from "vue";
import { createResource } from "frappe-ui";
import StatusBadge from "@/components/StatusBadge.vue";

const props = defineProps({
	doctype: { type: String, required: true },
	name: { type: String, required: true },
	employee: { type: String, default: "" },
	employeeName: { type: String, default: "" },
});

const status = createResource({
	url: "hrms.integrations.esignature.get_signature_status",
});

const defaultSigner = createResource({
	url: "hrms.integrations.esignature.resolve_default_signer",
});

const sendForSignature = createResource({
	url: "hrms.integrations.esignature.send_for_signature",
});

function refresh() {
	status.fetch({ doctype: props.doctype, name: props.name });
}

onMounted(refresh);
watch([() => props.doctype, () => props.name], refresh);

const eligible = computed(() => status.data?.eligible || false);
const envelope = computed(() => status.data?.envelope || null);

const expanded = ref(false);
const signerEmail = ref("");
const signerName = ref("");

async function openSendForSignature() {
	expanded.value = true;

	if (props.employee) {
		const signer = await defaultSigner.fetch({ employee: props.employee });
		signerEmail.value = signer?.email || "";
		signerName.value = signer?.full_name || props.employeeName || "";
	}
}

async function confirmSendForSignature() {
	try {
		await sendForSignature.submit({
			doctype: props.doctype,
			name: props.name,
			signers: [{ email: signerEmail.value, full_name: signerName.value }],
		});

		expanded.value = false;
		refresh();
	} catch {
		// Left expanded, with sendForSignature.error rendered below.
	}
}

const downloadUrl = computed(
	() =>
		`/api/method/hrms.integrations.esignature.download_signed_document?doctype=${encodeURIComponent(
			props.doctype,
		)}&name=${encodeURIComponent(props.name)}`,
);
</script>

<template>
	<section v-if="eligible" class="rounded-lg border border-outline-gray-2 bg-surface-white">
		<div
			class="flex items-center justify-between gap-3 border-b border-outline-gray-1 px-4 py-3"
		>
			<h3 class="text-sm font-semibold uppercase tracking-wide text-ink-gray-7">
				{{ __("Electronic signature") }}
			</h3>
			<StatusBadge v-if="envelope" :status="envelope.status" />
		</div>

		<div class="px-4 py-3">
			<!-- No envelope yet: offer to send. -->
			<div v-if="!envelope">
				<Button v-if="!expanded" variant="subtle" @click="openSendForSignature">
					{{ __("Send for signature") }}
				</Button>

				<div v-else class="space-y-3">
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						<div class="space-y-1.5">
							<label class="block text-p-sm-medium text-ink-gray-7">
								{{ __("Signer email") }}
							</label>
							<input
								v-model="signerEmail"
								type="email"
								class="form-input block w-full"
							/>
						</div>
						<div class="space-y-1.5">
							<label class="block text-p-sm-medium text-ink-gray-7">
								{{ __("Signer name") }}
							</label>
							<input
								v-model="signerName"
								type="text"
								class="form-input block w-full"
							/>
						</div>
					</div>

					<ErrorMessage
						:message="
							sendForSignature.error?.messages?.[0] ||
							sendForSignature.error?.message
						"
					/>

					<div class="flex gap-2">
						<Button
							variant="solid"
							:disabled="!signerEmail"
							:loading="sendForSignature.loading"
							@click="confirmSendForSignature"
						>
							{{ __("Send") }}
						</Button>
						<Button variant="subtle" @click="expanded = false">
							{{ __("Cancel") }}
						</Button>
					</div>
				</div>
			</div>

			<!-- Draft/Pending/Sent: in flight, offer a manual refresh. -->
			<div
				v-else-if="!['Signed', 'Completed'].includes(envelope.status)"
				class="flex items-center justify-between gap-3"
			>
				<p class="text-sm text-ink-gray-6">
					{{ __("Waiting on the signer.") }}
				</p>
				<Button variant="subtle" :loading="status.loading" @click="refresh">
					{{ __("Refresh") }}
				</Button>
			</div>

			<!-- Signed/Completed: a real download link, not an XHR call. -->
			<div v-else>
				<a
					:href="downloadUrl"
					target="_blank"
					rel="noopener"
					class="text-sm font-medium text-ink-blue-6 underline decoration-outline-blue-3 underline-offset-2 hover:decoration-outline-blue-4"
				>
					{{ __("Download the signed document") }}
				</a>
			</div>
		</div>
	</section>
</template>
