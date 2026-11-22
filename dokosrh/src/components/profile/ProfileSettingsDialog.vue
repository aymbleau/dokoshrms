<script setup>
// My Profile settings dialog — edits only the fields the employee may change.
// User tab: curated editable fields. Employee tabs: only self-editable fields per backend allow-list.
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

// Snapshots for dirty tracking
const userFormSnapshot = ref({});
const employeeFormSnapshot = ref({});

const data = computed(() => profileSettings.data || {});

// Editable User fieldnames (from backend _USER_TAB_FIELDS minus _USER_READONLY)
const EDITABLE_USER_FIELDS = new Set([
	"first_name",
	"last_name",
	"username",
	"language",
	"time_zone",
	"phone",
	"mobile_no",
	"gender",
	"birth_date",
	"location",
	"bio",
]);

// Editable Employee fieldnames (from backend _EMPLOYEE_SELF_EDITABLE_FIELDS)
const EDITABLE_EMPLOYEE_FIELDS = new Set([
	"current_address",
	"permanent_address",
	"current_accommodation_type",
	"permanent_accommodation_type",
	"cell_number",
	"company_email",
	"personal_email",
	"prefered_contact_email",
	"emergency_phone_number",
	"person_to_be_contacted",
	"relation",
]);

// Section list: User first, then filtered Employee tabs.
const tabs = computed(() => {
	const d = data.value;
	const list = [];

	if (d.user) {
		const userFields = (d.user.fields || []).filter((f) => EDITABLE_USER_FIELDS.has(f.fieldname));
		if (userFields.length) {
			list.push({ key: "user", label: d.user.label || __("User"), fields: userFields });
		}
	}

	(d.employee_tabs || []).forEach((tab, i) => {
		const filtered = (tab.fields || []).filter((f) => EDITABLE_EMPLOYEE_FIELDS.has(f.fieldname));
		if (filtered.length) {
			list.push({ key: `emp-${i}`, label: tab.label, fields: filtered });
		}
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

// Dirty tracking: compare current forms with snapshots
function formsEqual(form, snapshot) {
	const keys = new Set([...Object.keys(form), ...Object.keys(snapshot)]);
	for (const k of keys) {
		const a = form[k] ?? "";
		const b = snapshot[k] ?? "";
		if (String(a) !== String(b)) return false;
	}
	return true;
}

const isDirty = computed(() => {
	return !formsEqual(userForm, userFormSnapshot.value) || !formsEqual(employeeForm, employeeFormSnapshot.value);
});

function takeSnapshot() {
	userFormSnapshot.value = { ...userForm };
	employeeFormSnapshot.value = { ...employeeForm };
}

// (Re)load the schema and seed the forms each time the dialog opens.
watch(open, async (isOpen) => {
	if (!isOpen) return;
	await profileSettings.fetch();
	const d = data.value;
	for (const k of Object.keys(userForm)) delete userForm[k];
	for (const k of Object.keys(employeeForm)) delete employeeForm[k];
	(d.user?.fields || []).forEach((f) => {
		if (EDITABLE_USER_FIELDS.has(f.fieldname)) userForm[f.fieldname] = f.value;
	});
	(d.employee_tabs || []).forEach((tab) =>
		(tab.fields || []).forEach((f) => {
			if (EDITABLE_EMPLOYEE_FIELDS.has(f.fieldname)) employeeForm[f.fieldname] = f.value;
		}),
	);
	takeSnapshot();
	activeTab.value = "user";
});

async function save() {
	if (!isDirty.value || saveProfileSettings.loading) return;
	try {
		await saveProfileSettings.submit({
			user_values: userForm,
			employee_values: employeeForm,
		});
		toast.success(__("Profile updated"));
		userResource.reload();
		employeeResource.reload();
		open.value = false;
	} catch (e) {
		// surfaced inline via saveProfileSettings.error
	}
}

function handleClose() {
	if (!isDirty.value) {
		open.value = false;
		return;
	}
	if (window.confirm(__("You have unsaved changes. Leave without saving?"))) {
		open.value = false;
	}
}

async function saveAndClose() {
	await save();
	// save() closes the dialog on success
}
</script>

<template>
	<Dialog v-model="open" size="5xl" bare>
		<template #default="{ close }">
			<DialogTitle class="sr-only">{{ __("My Profile") }}</DialogTitle>
			<DialogDescription class="sr-only">
				{{ __("Edit your user and employee details.") }}
			</DialogDescription>

			<div class="flex h-[88vh] max-h-[800px] min-w-0 flex-col overflow-hidden md:flex-row">
				<!-- Left rail -->
				<nav
					class="flex max-h-36 w-full shrink-0 flex-col gap-2 overflow-x-auto bg-surface-gray-1 p-3 md:max-h-none md:w-48 md:gap-5 md:overflow-x-hidden md:overflow-y-auto md:p-4 md:px-2"
					:aria-label="__('Profile sections')"
				>
					<span class="text-xl-semibold px-2 text-ink-gray-9">{{ __("My Profile") }}</span>
					<div class="flex min-w-max flex-row gap-1.5 md:min-w-0 md:flex-col">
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
						class="absolute right-3 top-3 z-10 md:right-5 md:top-5"
						@click="handleClose"
					/>

					<h2 class="text-xl-semibold px-4 pt-12 pb-4 leading-tight text-ink-gray-9 md:px-16 md:pt-14 md:pb-5 md:text-3xl-semibold">
						{{ activeTabLabel }}
					</h2>

					<div class="min-w-0 flex-1 overflow-y-auto px-4 md:px-16">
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

					<div class="flex justify-end gap-2 border-t border-outline-gray-1 px-4 py-3 md:px-16 md:py-4">
						<Button variant="ghost" @click="handleClose">{{ __("Cancel") }}</Button>
						<Button
							variant="solid"
							:loading="saveProfileSettings.loading"
							:disabled="!isDirty"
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
