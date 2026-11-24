<script setup>
// Per-area "Setup" dialog, styled after the My Profile dialog: a gray left rail of
// sections and a roomy content pane. Each section is either a config master
// (Type/Category/Template — inline CRUD via ConfigMasterList) or a Single settings
// doctype (HR Settings — a field form saved through save_single_settings). This is
// where ALL configuration lives, keeping the area tabs to transactions + masters.
import { ref, computed, watch } from "vue";
import { Dialog } from "frappe-ui";
import { DialogTitle, DialogDescription } from "reka-ui";
import ConfigMasterList from "@/components/area/ConfigMasterList.vue";
import SingleSettingsForm from "@/components/config/SingleSettingsForm.vue";

const open = defineModel({ type: Boolean, default: false });
const props = defineProps({
	// { title, sections: [{ key, label, kind:'config-master'|'single', doctype, fields? }] }
	setup: { type: Object, required: true },
});

const sections = computed(() => props.setup.sections || []);
const activeKey = ref(sections.value[0]?.key || "");
const activeSection = computed(() => sections.value.find((s) => s.key === activeKey.value));
const singleSettingsForm = ref(null);

function saveSingleSettings() {
	return singleSettingsForm.value?.save();
}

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

			<div class="flex h-[88vh] max-h-[800px] min-w-0 flex-col overflow-hidden md:flex-row">
				<!-- Left rail -->
				<nav
					class="flex max-h-36 w-full shrink-0 flex-col gap-2 overflow-x-auto bg-surface-gray-1 p-3 md:max-h-none md:w-56 md:gap-5 md:overflow-x-hidden md:overflow-y-auto md:p-4 md:px-2"
					:aria-label="__('Setup sections')"
				>
					<span class="text-xl-semibold px-2 text-ink-gray-9">{{
						setup.title || __("Setup")
					}}</span>
					<div class="flex min-w-max flex-row gap-1.5 md:min-w-0 md:flex-col">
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
						class="absolute right-3 top-3 z-10 md:right-5 md:top-5"
						@click="close"
					/>
					<h2 class="text-xl-semibold px-4 pt-12 pb-4 leading-tight text-ink-gray-9 md:px-12 md:pt-14 md:pb-5 md:text-3xl-semibold">
						{{ activeSection?.label }}
					</h2>

					<div class="min-w-0 flex-1 overflow-y-auto px-4 pb-6 md:px-12">
						<!-- Config master: inline CRUD -->
						<ConfigMasterList
							v-if="activeSection?.kind === 'config-master'"
							:key="activeSection.key"
							:doctype="activeSection.doctype"
							:fields="activeSection.fields || ['name']"
						/>

						<!-- Single settings: field form -->
						<SingleSettingsForm
							v-else-if="open && activeSection?.kind === 'single'"
							:key="activeSection.key"
							ref="singleSettingsForm"
							:doctype="activeSection.doctype"
							:show-save-button="false"
						/>
					</div>

					<!-- Save bar (Single settings only; config masters save inline) -->
					<div
						v-if="activeSection?.kind === 'single'"
						class="flex justify-end gap-2 border-t border-outline-gray-1 px-4 py-3 md:px-12 md:py-4"
					>
						<Button @click="close">{{ __("Close") }}</Button>
						<Button
							variant="solid"
							:loading="singleSettingsForm?.saving"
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
