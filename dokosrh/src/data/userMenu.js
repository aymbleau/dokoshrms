import { computed } from "vue";
import { openProfileSettings } from "@/data/profileSettings";
import { toggleTheme } from "@/data/theme";
import { logout } from "@/data/session";

// Opens the Dokos documentation in a new tab.
function openHelp() {
	window.open("https://doc.dokos.io", "_blank", "noopener");
}

// The user menu shared by the sidebar brand dropdown (desktop) and the mobile
// topbar avatar, so the entries are defined once. Shape matches frappe-ui's
// Dropdown `options` ({ label, icon, onClick }); icons are lucide names.
export function useUserMenu() {
	const options = computed(() => [
		{ label: window.__("Settings"), icon: "lucide-settings", onClick: openProfileSettings },
		{ label: window.__("Toggle theme"), icon: "lucide-moon", onClick: toggleTheme },
		{ label: window.__("Help"), icon: "lucide-info", onClick: openHelp },
		{ label: window.__("Log out"), icon: "lucide-log-out", onClick: logout },
	]);

	return { options };
}
