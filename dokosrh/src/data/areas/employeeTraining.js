import { createResource } from "frappe-ui";

const myTraining = createResource({
	url: "hrms.api.dokosrh.get_my_training",
});

export const employeeTrainingArea = {
	key: "employee-training",
	// Labels are getters: __() must run at render time, once the translations are loaded.
	get label() {
		return __("My Training");
	},
	icon: "lucide-graduation-cap",

	header: {
		get eyebrow() {
			return __("My Training");
		},
		icon: "book-open",
		get description() {
			return __("Follow your training journey and develop your skills.");
		},
	},

	summary: {
		resource: myTraining,

		widgets: [
			{
				key: "this_year",
				get label() {
					return __("This year");
				},
				icon: "calendar",
				get description() {
					return __("trainings this year");
				},
				route: {
					name: "MyTraining",
					params: {
						tab: "this-year",
					},
				},
			},
			{
				key: "upcoming",
				get label() {
					return __("Upcoming");
				},
				icon: "calendar",
				get description() {
					return __("upcoming trainings");
				},
				route: {
					name: "MyTraining",
					params: {
						tab: "upcoming",
					},
				},
			},
			{
				key: "to_evaluate",
				get label() {
					return __("To evaluate");
				},
				icon: "clipboard",
				get description() {
					return __("pending evaluations");
				},
				route: {
					name: "MyTraining",
					params: {
						tab: "to-evaluate",
					},
				},
			},
			{
				key: "catalog",
				get label() {
					return __("Catalogue");
				},
				icon: "book-open",
				get description() {
					return __("available trainings");
				},
				route: {
					name: "MyTraining",
					params: {
						tab: "catalog",
					},
				},
			},
		],
	},
};
