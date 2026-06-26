import { ref } from "vue";
import { createResource } from "frappe-ui";

// Shared open-state for the My Profile settings dialog. The dialog is mounted
// once in App.vue; the sidebar's "My Profile" link flips this flag.
export const showProfileSettings = ref(false);
export function openProfileSettings() {
	showProfileSettings.value = true;
}

// Field schema + current values for the session user's own User + Employee.
export const profileSettings = createResource({
	url: "hrms.api.dokosrh.get_profile_settings",
});

// Persists edits; the endpoint clamps the payload to permitted fields.
export const saveProfileSettings = createResource({
	url: "hrms.api.dokosrh.save_profile_settings",
});
