// Ambient declarations for the Dokos RH SPA.

// The translation helper is installed globally by translation.js on app start.
declare global {
	interface Window {
		__: (message: string, replace?: unknown, context?: string | null) => string;
		csrf_token?: string;
		site_name?: string;
		translatedMessages?: Record<string, string>;
		frappe?: Record<string, unknown>;
	}
}

declare module "*.vue" {
	import type { DefineComponent } from "vue";
	const component: DefineComponent<object, object, unknown>;
	export default component;
}

export {};
