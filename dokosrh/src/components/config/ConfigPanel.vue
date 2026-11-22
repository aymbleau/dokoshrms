<script setup>
// Configuration panel for one HR Configuration Center category: a title, a short
// description, and one card per setup section. Config sections reuse the existing
// inline CRUD (ConfigMasterList) and the inline Single-settings form.
import ConfigMasterList from "@/components/area/ConfigMasterList.vue";
import SingleSettingsForm from "@/components/config/SingleSettingsForm.vue";

defineProps({
	title: { type: String, default: "" },
	description: { type: String, default: "" },
	// [{ key, label, description?, kind: 'config-master'|'single', doctype, fields? }]
	sections: { type: Array, default: () => [] },
});
</script>

<template>
	<div class="space-y-6">
		<header class="space-y-1">
			<h2 class="text-2xl font-semibold text-ink-gray-9">{{ title }}</h2>
			<p v-if="description" class="max-w-2xl text-sm text-ink-gray-6">{{ description }}</p>
		</header>

		<section
			v-for="section in sections"
			:key="section.key"
			class="rounded-lg border border-outline-gray-2 bg-[var(--surface-white)] p-4"
		>
			<h3 class="text-sm font-semibold text-ink-gray-8">{{ section.label }}</h3>

			<div class="mt-2">
				<p v-if="section.description" class="mb-3 text-xs text-ink-gray-5">
					{{ section.description }}
				</p>

				<ConfigMasterList
					v-if="section.kind === 'config-master'"
					:doctype="section.doctype"
					:fields="section.fields || ['name']"
					:show-expense-taxes="section.showExpenseTaxes || false"
					:child-table-labels="section.childTableLabels || null"
					:child-field-labels="section.childFieldLabels || null"
					:child-field-filters="section.childFieldFilters || null"
					:child-field-search-methods="section.childFieldSearchMethods || null"
				/>

				<SingleSettingsForm
					v-else-if="section.kind === 'single'"
					:doctype="section.doctype"
					:fields="section.fields"
				/>
			</div>
		</section>
	</div>
</template>
