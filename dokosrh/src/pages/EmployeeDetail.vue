<script setup>
// Legacy route: /directory/:employee now redirects to the BESPOKE_PAGE at
// /r/employee/:name.  This wrapper exists so that old bookmarks and links
// keep working.
import { watch } from "vue";
import { useRoute, useRouter } from "vue-router";

const route = useRoute();
const router = useRouter();

watch(
	() => route.params.employee,
	(emp) => {
		if (emp) {
			router.replace({ name: "Record", params: { slug: "employee", name: emp } });
		}
	},
	{ immediate: true },
);
</script>

<template>
	<BPage>
		<div class="py-8 text-center text-ink-gray-5">
			{{ __("Redirecting…") }}
		</div>
	</BPage>
</template>
