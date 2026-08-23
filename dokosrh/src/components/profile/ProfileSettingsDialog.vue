<script setup>
// My Profile settings dialog, styled after Builder's BuilderSettings: a gray
// left rail of section buttons and a roomy content pane with a large heading.
// First section is a curated set of User fields, then one per Employee Tab Break.
// Reads/saves the session user's own records via hrms.api.dokosrh.
import { reactive, ref, computed, watch } from "vue";
import { Dialog, ErrorMessage, toast } from "frappe-ui";
import { DialogTitle, DialogDescription } from "reka-ui";
import { profileSettings, saveProfileSettings } from "@/data/profileSettings";
import { userResource, employeeResource } from "@/data/session";
import ProfileFieldControl from "@/components/profile/ProfileFieldControl.vue";

const open = defineModel({ type: Boolean, default: false });

// Per-doctype value maps keyed by fieldname; the active section key.
const userForm = reactive({});
const employeeForm = reactive({});
const activeTab = ref("user");

const data = computed(() => profileSettings.data || {});

// Section list: the User section first, then every Employee tab from the server.
const tabs = computed(() => {
	const d = data.value;
	const list = [];
	if (d.user)
		list.push({ key: "user", label: d.user.label || __("User"), fields: d.user.fields || [] });
	(d.employee_tabs || []).forEach((tab, i) => {
		list.push({ key: `emp-${i}`, label: tab.label, fields: tab.fields || [] });
	});
	return list;
});

const activeTabLabel = computed(
	() => tabs.value.find((t) => t.key === activeTab.value)?.label || "",
);
const activeFields = computed(
	() => tabs.value.find((t) => t.key === activeTab.value)?.fields || [],
);
const formFor = (key) => (key === "user" ? userForm : employeeForm);

const error = computed(
	() => saveProfileSettings.error?.messages?.[0] || saveProfileSettings.error?.message,
);

// (Re)load the schema and seed the forms each time the dialog opens.
watch(open, async (isOpen) => {
	if (!isOpen) return;
	await profileSettings.fetch();
	const d = data.value;
	for (const k of Object.keys(userForm)) delete userForm[k];
	for (const k of Object.keys(employeeForm)) delete employeeForm[k];
	(d.user?.fields || []).forEach((f) => (userForm[f.fieldname] = f.value));
	(d.employee_tabs || []).forEach((tab) =>
		(tab.fields || []).forEach((f) => (employeeForm[f.fieldname] = f.value)),
	);
	activeTab.value = "user";
});

async function save() {
	try {
		await saveProfileSettings.submit({
			user_values: userForm,
			employee_values: employeeForm,
		});
		toast.success(__("Profile updated"));
		// Refresh topbar/avatar and dependent screens.
		userResource.reload();
		employeeResource.reload();
		open.value = false;
	} catch (e) {
		// surfaced inline via saveProfileSettings.error
	}
}
</script>

<template>
	<Dialog v-model="open" size="5xl" bare>
		<template #default="{ close }">
			<DialogTitle class="sr-only">{{ __("My Profile") }}</DialogTitle>
			<DialogDescription class="sr-only">
				{{ __("Edit your user and employee details.") }}
			</DialogDescription>

			<div class="flex h-[88vh] max-h-[800px] overflow-hidden">
				<!-- Left rail -->
				<nav
					class="flex w-48 shrink-0 flex-col gap-5 bg-surface-gray-1 p-4 px-2"
					:aria-label="__('Profile sections')"
				>
					<span class="text-xl-semibold px-2 text-ink-gray-9">{{
						__("My Profile")
					}}</span>
					<div class="flex flex-col gap-1.5">
						<Button
							v-for="tab in tabs"
							:key="tab.key"
							:variant="activeTab === tab.key ? 'subtle' : 'ghost'"
							:class="{ '!bg-surface-gray-3': activeTab === tab.key }"
							class="!justify-start"
							@click="activeTab = tab.key"
						>
							{{ tab.label }}
						</Button>
					</div>
				</nav>

				<!-- Content pane -->
				<div class="relative flex flex-1 flex-col overflow-hidden bg-surface-base">
					<Button
						icon="lucide-x"
						variant="subtle"
						class="absolute right-5 top-5"
						@click="close"
					/>

					<h2 class="text-3xl-semibold px-16 pt-14 pb-5 leading-none text-ink-gray-9">
						{{ activeTabLabel }}
					</h2>

					<div class="flex-1 overflow-y-auto px-16">
						<div class="grid max-w-3xl grid-cols-1 gap-4 pb-6 sm:grid-cols-2">
							<ProfileFieldControl
								v-for="field in activeFields"
								:key="field.fieldname"
								:field="field"
								v-model="
									formFor(activeTab === 'user' ? 'user' : 'employee')[
										field.fieldname
									]
								"
							/>
						</div>
						<ErrorMessage :message="error" />
					</div>

					<div class="flex justify-end gap-2 border-t border-outline-gray-1 px-16 py-4">
						<Button @click="close">{{ __("Cancel") }}</Button>
						<Button
							variant="solid"
							:loading="saveProfileSettings.loading"
							@click="save"
						>
							{{ __("Save") }}
						</Button>
					</div>
				</div>
			</div>
		</template>
	</Dialog>
</template>
