import { createApp } from "vue";

import App from "./App.vue";
import router from "./router";
import translationPlugin, { isReady } from "./translation";

import {
	Badge,
	Button,
	Dialog,
	ErrorMessage,
	FormControl,
	Input,
	TextInput,
	frappeRequest,
	pageMetaPlugin,
	resourcesPlugin,
	setConfig,
} from "frappe-ui";
import { registerDokosUi } from "./dokos-ui";
import { initTheme } from "./data/theme";
import { redirectToLogin } from "./data/session";
import { isAuthError } from "./utils/errors";

import "./index.css";

// Keep a few frappe-ui primitives globally available alongside the dokos-ui B* set.
const globalComponents = {
	Button,
	TextInput,
	Input,
	FormControl,
	ErrorMessage,
	Dialog,
	Badge,
};

const app = createApp(App);

// A session that dies mid-flight (expired cookie, rejected Authorization header)
// otherwise surfaces as nothing at all: the router guards only run before routing,
// and each resource keeps its own error. Catch it once here, for every resource
// created after this point. The two in data/session.js auto-fetch at import time,
// before this runs, so they carry their own onError.
//
// Rethrow: pages and dialogs still read `resource.error` to toast or to render an
// <ErrorMessage>, so this must add behaviour, never swallow it.
setConfig("resourceFetcher", (options) =>
	frappeRequest(options).catch((error) => {
		if (isAuthError(error)) redirectToLogin();
		throw error;
	}),
);

app.use(router);
app.use(resourcesPlugin);
app.use(pageMetaPlugin);
app.use(translationPlugin);

// Register the curated dokos-ui B* components globally.
registerDokosUi(app);

for (const key in globalComponents) {
	app.component(key, globalComponents[key]);
}

// Apply the stored/system theme before mount to avoid a flash of the wrong theme.
initTheme();

// Mount the app once translations are loaded, with fallback on error.
isReady().then(() => {
	app.mount("#app");
}).catch((error) => {
	console.warn("Translation loading failed, mounting app anyway:", error);
	app.mount("#app");
});
