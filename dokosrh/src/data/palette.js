// Which HR area a screen belongs to, so it can be tinted with that area's hue.
//
// The hue values themselves live in index.css as [data-area="…"] custom
// properties (--area-tint / --area-line / --area-ink) rather than in Tailwind
// classes, for three reasons: Tailwind's JIT cannot see a dynamically built
// `bg-${hue}-50`; one attribute on a wrapper tints every descendant; and the
// dark-mode overrides come free off the `data-theme` attribute data/theme.js
// already sets on <html>.
//
// This module only answers "which area is this?". Status colour is NOT part of
// it — a status means the same thing in every area (see statusColors.js).
import { analyticsArea } from "@/data/areas/analytics";
import { attendanceArea } from "@/data/areas/attendance";
import { expensesArea } from "@/data/areas/expenses";
import { leavesArea } from "@/data/areas/leaves";
import { lifecycleArea } from "@/data/areas/lifecycle";
import { peopleArea } from "@/data/areas/people";
import { performanceArea } from "@/data/areas/performance";
import { recruitmentArea } from "@/data/areas/recruitment";
import { skillsArea } from "@/data/areas/skills";
import { talentArea } from "@/data/areas/talent";
import { trainingArea } from "@/data/areas/training";

const AREAS = [
	peopleArea,
	leavesArea,
	attendanceArea,
	expensesArea,
	recruitmentArea,
	lifecycleArea,
	performanceArea,
	skillsArea,
	talentArea,
	trainingArea,
	analyticsArea,
];

// A doctype listed under two areas: say which one owns its record page, rather
// than letting AREAS array order decide silently. Training Event is surfaced in
// Lifecycle for convenience but belongs to Training.
const AREA_OVERRIDES = {
	"Training Event": "training",
};

// Otherwise derived from the area configs rather than hand-written, so adding a
// tab to an area automatically colours that doctype's record page.
export const areaOfDoctype = { ...AREA_OVERRIDES };
for (const area of AREAS) {
	for (const tab of area.tabs || []) {
		const doctype = tab.config?.doctype;
		if (doctype && !areaOfDoctype[doctype]) areaOfDoctype[doctype] = area.key;
	}
}

// Self-service routes reuse their admin counterpart's hue so, say, Leave looks
// like Leaves. Keys are route path prefixes, longest match first.
const SELF_SERVICE_AREAS = [
	["/directory", "people"],
	["/documents", "people"],
	["/leave", "leaves"],
	["/attendance", "attendance-admin"],
	["/expenses", "expenses-admin"],
	["/roster", "attendance-admin"],
];

export function areaOfRoute(path) {
	const area = AREAS.find((a) => path === a.basePath || path.startsWith(`${a.basePath}/`));
	if (area) return area.key;
	const self = SELF_SERVICE_AREAS.find(
		([prefix]) => path === prefix || path.startsWith(`${prefix}/`),
	);
	return self ? self[1] : null;
}
