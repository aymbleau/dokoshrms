import { ref } from "vue";

// Shared light/dark theme state. Mirrors frappe-ui's `useTheme` semantics (the
// `theme` localStorage key + a `data-theme` attribute on <html>) so it stays
// consistent with frappe-ui's tokens and dokos-ui's `[data-theme="dark"]`
// overrides. Kept as a module singleton (not a composable) so it can be
// initialised from main.js and shared across components without lifecycle or
// double-init issues.
export const currentTheme = ref("light");

function systemTheme() {
	return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function apply(theme) {
	currentTheme.value = theme;
	document.documentElement.setAttribute("data-theme", theme);
}

// Apply the stored theme (or the system preference on first visit). Call once
// before mounting the app to avoid a flash of the wrong theme.
export function initTheme() {
	const stored = localStorage.getItem("theme");
	apply(stored === "dark" || stored === "light" ? stored : systemTheme());
}

// Flip between light and dark, persisting the choice.
export function toggleTheme() {
	const next = currentTheme.value === "dark" ? "light" : "dark";
	localStorage.setItem("theme", next);
	apply(next);
}
