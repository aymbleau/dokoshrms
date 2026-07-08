import { createApp } from "vue";

import App from "./App.vue";
import router from "./router";
import translationPlugin from "./translation";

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

setConfig("resourceFetcher", frappeRequest);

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

app.mount("#app");
