import { createResource } from "frappe-ui";

const myTraining = createResource({
    url: "hrms.api.training.get_my_training",
});

export const employeeTrainingArea = {
    key: "employee-training",
    label: __("My Training"),
    icon: "lucide-graduation-cap",

    header: {
        eyebrow: __("My Training"),
        icon: "book-open",
        description: __(
            "Follow your training journey and develop your skills."
        ),
    },

    summary: {
        resource: myTraining,

        widgets: [
            {
                key: "this_year",
                label: __("This year"),
                icon: "calendar",
                description: __("trainings this year"),
                route: {
                    name: "MyTraining",
                    params: {
                        tab: "this-year",
                    },
                },
            },
            {
                key: "upcoming",
                label: __("Upcoming"),
                icon: "calendar",
                description: __("upcoming trainings"),
                route: {
                    name: "MyTraining",
                    params: {
                        tab: "upcoming",
                    },
                },
            },
            {
                key: "to_evaluate",
                label: __("To evaluate"),
                icon: "clipboard",
                description: __("pending evaluations"),
                route: {
                    name: "MyTraining",
                    params: {
                        tab: "to-evaluate",
                    },
                },
            },
            {
                key: "catalog",
                label: __("Catalogue"),
                icon: "book-open",
                description: __("available trainings"),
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