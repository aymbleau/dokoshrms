<script setup>

import { computed } from "vue";
import { createResource } from "frappe-ui";

import {
	Users,
	UserPlus,
	ClipboardList,
	RefreshCcw
} from "lucide-vue-next";

import { Button } from "frappe-ui";



/*
|--------------------------------------------------------------------------
| Employees
|--------------------------------------------------------------------------
*/

const employees = createResource({

	url: "frappe.client.get_list",

	params: {

		doctype: "Employee",

		fields: [
			"name",
			"employee_name",
			"status",
		],

		filters: {

			status: "Active",

		},

		limit_page_length: 0,

	},

	auto: true,

});



/*
|--------------------------------------------------------------------------
| Recruitment
|--------------------------------------------------------------------------
*/


const applicants = createResource({

	url: "frappe.client.get_list",

	params: {

		doctype: "Job Applicant",

		fields: [

			"name",
			"applicant_name",
			"status",

		],

		filters: {

			status: [
				"not in",
				[
					"Rejected",
					"Withdrawn",
				],
			],

		},

		limit_page_length: 0,

	},

	auto: true,

});




/*
|--------------------------------------------------------------------------
| Onboarding
|--------------------------------------------------------------------------
*/


const onboardings = createResource({

	url: "frappe.client.get_list",

	params: {

		doctype: "Employee Onboarding",

		fields: [

			"name",
			"employee_name",
			"boarding_status",

		],

		filters: {

			docstatus: [
				"!=",
				2
			],

		},

		limit_page_length: 0,

	},

	auto: true,

});





const refresh = () => {

	employees.reload();
	applicants.reload();
	onboardings.reload();

};



const stats = computed(() => [

	{
		label: __("Collaborateurs actifs"),
		value: employees.data?.length || 0,
		icon: Users,
		color: "blue",
	},


	{
		label: __("Candidatures ouvertes"),
		value: applicants.data?.length || 0,
		icon: UserPlus,
		color: "green",
	},


	{
		label: __("Onboardings en cours"),
		value: onboardings.data?.length || 0,
		icon: ClipboardList,
		color: "orange",
	},

]);

</script>



<template>

	<div class="space-y-6">


		<div class="flex items-center justify-between">

			<div>

				<h2 class="text-xl font-semibold text-ink-gray-9">
					{{ __("Vue RH") }}
				</h2>

				<p class="text-sm text-ink-gray-5">
					{{ __("Pilotage du cycle de vie collaborateur") }}
				</p>

			</div>


			<Button
				variant="subtle"
				@click="refresh"
			>

				<RefreshCcw class="h-4 w-4 mr-2"/>

				{{ __("Actualiser") }}

			</Button>


		</div>




		<div
			class="
				grid
				grid-cols-1
				md:grid-cols-3
				gap-4
			"
		>


			<div

				v-for="stat in stats"

				:key="stat.label"

				class="
					rounded-xl
					border
					border-outline-gray-2
					bg-white
					p-5
				"

			>


				<div class="flex items-center justify-between">


					<div>

						<p class="text-sm text-ink-gray-5">

							{{ stat.label }}

						</p>


						<p class="mt-2 text-3xl font-semibold text-ink-gray-9">

							{{ stat.value }}

						</p>


					</div>


					<component

						:is="stat.icon"

						class="
							h-8
							w-8
							text-ink-gray-5
						"

					/>


				</div>


			</div>


		</div>





		<div class="grid grid-cols-1 lg:grid-cols-2 gap-4">


			<div
				class="
					rounded-xl
					border
					border-outline-gray-2
					bg-white
					p-5
				"
			>

				<h3 class="font-semibold">

					{{ __("Dernières candidatures") }}

				</h3>


				<div class="mt-4 space-y-2">


					<div

						v-for="applicant in applicants.data?.slice(0,5)"

						:key="applicant.name"

						class="
							flex
							justify-between
							text-sm
						"

					>

						<span>

							{{ applicant.applicant_name }}

						</span>


						<span class="text-ink-gray-5">

							{{ applicant.status }}

						</span>


					</div>


				</div>


			</div>





			<div
				class="
					rounded-xl
					border
					border-outline-gray-2
					bg-white
					p-5
				"
			>


				<h3 class="font-semibold">

					{{ __("Onboardings actifs") }}

				</h3>


				<div class="mt-4 space-y-2">


					<div

						v-for="onboarding in onboardings.data?.slice(0,5)"

						:key="onboarding.name"

						class="flex justify-between text-sm"

					>

						<span>

							{{ onboarding.employee_name }}

						</span>


						<span class="text-ink-gray-5">

							{{ onboarding.boarding_status }}

						</span>


					</div>


				</div>


			</div>


		</div>


	</div>

</template>