import { ref } from "vue";
import { createResource } from "frappe-ui";

// Shared open-state for the profile settings dialog. The dialog is mounted
// once in App.vue; the user menu's "Settings" entry flips this flag.
export const showProfileSettings = ref(false);
export function openProfileSettings() {
	showProfileSettings.value = true;
}

// Field schema + current values for the session user's own User + Employee.
export const profileSettings = createResource({
	url: "hrms.api.profile.get_profile_settings",
});

// Persists edits; the endpoint clamps the payload to permitted fields.
export const saveProfileSettings = createResource({
	url: "hrms.api.profile.save_profile_settings",
});
