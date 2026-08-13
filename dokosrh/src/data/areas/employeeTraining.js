import { createResource } from "frappe-ui";

const myTraining = createResource({
    url: "hrms.api.dokosrh.get_my_training",
});

export const employeeTrainingArea = {
    key: "employee-training",
    label: __("My Training"),
    icon: "lucide-graduation-cap",

    header: {
        eyebrow: __("My Training"),
        icon: "book-open",
        description: __(
            "Suivez votre parcours de formation et développez vos compétences."
        ),
    },

    summary: {
        resource: myTraining,

        widgets: [
            {
                key: "this_year",
                label: __("This year"),
                icon: "calendar",
                description: __("formations cette année"),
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
                description: __("formations à venir"),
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
                description: __("évaluations en attente"),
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
                description: __("formations disponibles"),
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