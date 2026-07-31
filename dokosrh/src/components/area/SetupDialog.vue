<script setup>
// Per-area "Setup" dialog, styled after the My Profile dialog: a gray left rail of
// sections and a roomy content pane. Each section is either a config master
// (Type/Category/Template — inline CRUD via ConfigMasterList) or a Single settings
// doctype (HR Settings — a field form saved through save_single_settings). This is
// where ALL configuration lives, keeping the area tabs to transactions + masters.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, ErrorMessage, createResource, toast } from "frappe-ui";
import { DialogTitle, DialogDescription } from "reka-ui";
import ConfigMasterList from "@/components/area/ConfigMasterList.vue";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	// { title, sections: [{ key, label, kind:'config-master'|'single', doctype, fields? }] }
	setup: { type: Object, required: true },
});

const sections = computed(() => props.setup.sections || []);
const activeKey = ref(sections.value[0]?.key || "");
const activeSection = computed(() => sections.value.find((s) => s.key === activeKey.value));

// ---- Single settings panel state (lazy, per active 'single' section) ----------
const singleSchema = createResource({ url: "hrms.api.dokosrh.get_single_settings" });
const saveSingle = createResource({ url: "hrms.api.dokosrh.save_single_settings" });
const singleForm = reactive({});
const singleFields = computed(() => singleSchema.data?.fields || []);
const error = ref("");

async function loadSingle(doctype) {
	error.value = "";
	await singleSchema.fetch({ doctype });
	for (const k of Object.keys(singleForm)) delete singleForm[k];
	for (const f of singleFields.value) singleForm[f.fieldname] = f.value;
}

async function saveSingleSettings() {
	error.value = "";
	const writable = {};
	for (const f of singleFields.value)
		if (!f.read_only) writable[f.fieldname] = singleForm[f.fieldname];
	try {
		await saveSingle.submit({ doctype: activeSection.value.doctype, values: writable });
		toast.success(__("Settings saved"));
	} catch (e) {
		error.value =
			saveSingle.error?.messages?.[0] || saveSingle.error?.message || __("Could not save");
	}
}

// Load the Single schema whenever a 'single' section becomes active (or on open).
watch(
	[open, activeKey],
	() => {
		if (!open.value) return;
		const s = activeSection.value;
		if (s?.kind === "single") loadSingle(s.doctype);
	},
	{ immediate: true },
);

// Reset to the first section each time the dialog opens.
watch(open, (isOpen) => {
	if (isOpen) activeKey.value = sections.value[0]?.key || "";
});
</script>

<template>
	<Dialog v-model="open" size="5xl" bare>
		<template #default="{ close }">
			<DialogTitle class="sr-only">{{ setup.title || __("Setup") }}</DialogTitle>
			<DialogDescription class="sr-only">
				{{ __("Configure this area.") }}
			</DialogDescription>

			<div class="flex h-[88vh] max-h-[800px] overflow-hidden">
				<!-- Left rail -->
				<nav
					class="flex w-56 shrink-0 flex-col gap-5 bg-surface-gray-1 p-4 px-2"
					:aria-label="__('Setup sections')"
				>
					<span class="text-xl-semibold px-2 text-ink-gray-9">{{
						setup.title || __("Setup")
					}}</span>
					<div class="flex flex-col gap-1.5">
						<Button
							v-for="s in sections"
							:key="s.key"
							:variant="activeKey === s.key ? 'subtle' : 'ghost'"
							:class="{ '!bg-surface-gray-3': activeKey === s.key }"
							class="!justify-start"
							@click="activeKey = s.key"
						>
							{{ s.label }}
						</Button>
					</div>
				</nav>

				<!-- Content pane -->
				<div class="relative flex flex-1 flex-col overflow-hidden bg-surface-base">
					<Button
						icon="lucide-x"
						variant="subtle"
						:aria-label="__('Close')"
						class="absolute right-5 top-5"
						@click="close"
					/>
					<h2 class="text-3xl-semibold px-12 pt-14 pb-5 leading-none text-ink-gray-9">
						{{ activeSection?.label }}
					</h2>

					<div class="flex-1 overflow-y-auto px-12 pb-6">
						<!-- Config master: inline CRUD -->
						<ConfigMasterList
							v-if="activeSection?.kind === 'config-master'"
							:key="activeSection.key"
							:doctype="activeSection.doctype"
							:fields="activeSection.fields || ['name']"
						/>

						<!-- Single settings: field form -->
						<template v-else-if="activeSection?.kind === 'single'">
							<div
								v-if="singleSchema.loading"
								class="py-8 text-center text-ink-gray-5"
							>
								{{ __("Loading…") }}
							</div>
							<div v-else class="grid max-w-3xl grid-cols-1 gap-4 sm:grid-cols-2">
								<ProfileFieldControl
									v-for="field in singleFields"
									:key="field.fieldname"
									:field="field"
									v-model="singleForm[field.fieldname]"
								/>
							</div>
							<ErrorMessage class="mt-3" :message="error" />
						</template>
					</div>

					<!-- Save bar (Single settings only; config masters save inline) -->
					<div
						v-if="activeSection?.kind === 'single'"
						class="flex justify-end gap-2 border-t border-outline-gray-1 px-12 py-4"
					>
						<Button @click="close">{{ __("Close") }}</Button>
						<Button
							variant="solid"
							:loading="saveSingle.loading"
							@click="saveSingleSettings"
						>
							{{ __("Save") }}
						</Button>
					</div>
				</div>
			</div>
		</template>
	</Dialog>
</template>
