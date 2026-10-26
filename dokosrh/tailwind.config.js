import frappeUIPreset from "frappe-ui/tailwind";

// dokos-ui components rely on frappe-ui's design tokens (via its Tailwind preset)
// plus a few spacing extras. We use frappe-ui's preset directly and add dokos-ui's
// content globs + extras so its components are styled.
export default {
	presets: [frappeUIPreset.default || frappeUIPreset],
	content: [
		"./index.html",
		"./src/**/*.{vue,js,ts,jsx,tsx}",
		"./node_modules/frappe-ui/src/components/**/*.{vue,js,ts,jsx,tsx}",
		"./node_modules/dokos-ui/src/**/*.{vue,js,ts,jsx,tsx}",
	],
	safelist: ["visible", "invisible", "opacity-0", "opacity-100", "pointer-events-none", "pointer-events-auto", "bg-[var(--surface-white)]"],
	theme: {
		extend: {
			height: { 18: "68px" },
			margin: { 3.5: "14px" },
			padding: { 2.5: "10px", 3.5: "14px" },
			screens: {
				standalone: { raw: "(display-mode: standalone)" },
			},
			colors: {
				surfaceWhite: "var(--surface-white)",
			},
		},
	},
	plugins: [],
};
