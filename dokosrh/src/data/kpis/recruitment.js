export const recruitmentKpis = [
	{
		key: "open_openings",
		label: __("Open positions"),
		icon: "briefcase",
		description: __("Active recruitment needs"),
		resource: "hrms.api.recruitment.get_recruitment_summary",
		field: "open_openings",
	},

	{
		key: "applicants_this_month",
		label: __("New applicants"),
		icon: "users",
		description: __("Candidates this month"),
		resource: "hrms.api.recruitment.get_recruitment_summary",
		field: "applicants_this_month",
	},

	{
		key: "upcoming_interviews",
		label: __("Upcoming interviews"),
		icon: "calendar",
		description: __("Next 7 days"),
		resource: "hrms.api.recruitment.get_recruitment_summary",
		field: "upcoming_interviews",
	},

	{
		key: "pending_offers",
		label: __("Pending offers"),
		icon: "mail",
		description: __("Waiting for response"),
		resource: "hrms.api.recruitment.get_recruitment_summary",
		field: "pending_offers",
	},
];