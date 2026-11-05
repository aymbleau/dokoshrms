import { shallowRef } from "vue";
import { createResource } from "frappe-ui";

const messages = shallowRef(window.translatedMessages || {});

export default function translationPlugin(app) {
	messages.value = window.translatedMessages || {};
	app.config.globalProperties.__ = translate;
	window.__ = translate;
	if (!window.translatedMessages) fetchTranslations();
}

function format(message, replace) {
	return message.replace(/{(\d+)}/g, (match, number) =>
		typeof replace[number] !== "undefined" ? replace[number] : match,
	);
}

export function translate(message, replace = [], context = null) {
	const translatedMessages = messages.value;
	let translatedMessage = "";

	if (context) {
		const key = `${message}:${context}`;
		if (translatedMessages[key]) {
			translatedMessage = translatedMessages[key];
		}
	}

	if (!translatedMessage) {
		translatedMessage = translatedMessages[message] || message;
	}

	const hasPlaceholders = /{\d+}/.test(message);
	if (!hasPlaceholders) {
		return translatedMessage;
	}

	return format(translatedMessage, replace);
}

function fetchTranslations() {
	createResource({
		url: "hrms.api.dokosrh.get_translations",
		auto: true,
		transform: (data) => {
			window.translatedMessages = data;
			messages.value = data;
		},
		// Remove cache: the key doesn't depend on language,
		// it only pre-filled during waiting, not avoiding the request.
	});
}

export async function isReady() {
	// Wait for translations to be fetched
	// If already fetched, return immediately
	if (window.translatedMessages) {
		return Promise.resolve();
	}
	// Otherwise wait for the resource to resolve
	return new Promise((resolve) => {
		const check = setInterval(() => {
			if (window.translatedMessages) {
				clearInterval(check);
				resolve();
			}
		}, 100);
		// Timeout after 10 seconds
		setTimeout(() => {
			clearInterval(check);
			resolve(); // mount anyway, i18n will fall back to keys
		}, 10000);
	});
}
