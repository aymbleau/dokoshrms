import { createResource } from "frappe-ui";
import { inject, reactive, ref } from "vue"
import { employeeResource } from "@/data/employee"


export const timerStore = reactive([])

// @TODO
const start = new Date();
start.setDate(1);
start.setHours(0)
start.setMinutes(0)
start.setSeconds(0)
const end = new Date("9999-01-01 00:00:00Z");


export const timeLogsListResource = createResource({
    auto: true,
    url: 'erpnext.projects.doctype.timesheet.timesheet.get_time_logs',
    method: 'GET',
    params: {
        start: start.toISOString(),
        end: end.toISOString(),
    },
    transform(timeLogs) {
        return timeLogs.data;
    },
});

export function getListOfTimers() {

    return timerStore
}
export function getListOfTimeLogs() {

    return timeLogsListResource.data
}


function generateTimerId() {
    return `@timer:${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

export function makeNewTimer(data) {
    return {
        ...data,
        from_time: ISOLocaleString(new Date()),
        to_time: null,
        timerId: generateTimerId(),
    }
}


export function ISOLocaleString(d) {
    const pad = n => n < 10 ? '0' + n : n;
    return d.getFullYear() + '-'
        + pad(d.getMonth() + 1) + '-'
        + pad(d.getDate()) + 'T'
        + pad(d.getHours()) + ':'
        + pad(d.getMinutes()) + ':'
        + pad(d.getSeconds());
}

export async function upsertTimeLog(timeLog) {
    // await employeeResource.promise

    if (isTimer(timeLog)) {
        const existingTimer = timerStore.find(timer => timer.timerId === timeLog.timerId);
        if (existingTimer) {
            Object.assign(existingTimer, timeLog);
        } else {
            timerStore.push(timeLog);
        }
    } else {
        console.log(timeLog);

        timeLog.doctype = "Timesheet Detail";
        timeLog.employee ??= employeeResource.data?.name;

        if (!timeLog.to_time || !timeLog.activity_type) {
            throw new Error("To Time and Activity Type are required.");
        }

        timeLog.from_time = formatDateForMySQL(timeLog.from_time);
        timeLog.to_time = formatDateForMySQL(timeLog.to_time);

        const method = 'erpnext.projects.doctype.timesheet.timesheet.add_time_log';

        const requestData = JSON.stringify(timeLog);

        return await frappeRequest({
            method: 'POST',
            url: '/api/method/' + method,
            params: { values: requestData },
        });
    }

}

/**
 * @param {string} id 
 * @returns {object | null}
 */
export async function getTimeLog(id) {
    if (isTimerId(id)) {
        return timerStore.find(timer => timer.timerId === id);
    } else {
        const list = await frappeRequest({
            method: 'POST',
            url: '/api/method/' + 'erpnext.projects.doctype.timesheet.timesheet.get_time_logs',
            params: {
                start: "0000-01-01 00:00:00Z",
                end: "9999-01-01 00:00:00Z",
                filters: JSON.stringify(["Timesheet Detail", "name", "=", id]),
            },
        });
        return list[0]
    }
}

export function useTimeLog(id) {
    const timeLog = ref(null)

}

export function isTimer(timeLog) {
    if (timeLog.timerId) {
        return true
    }
    // if (!timeLog.to_time) {
    //     return true
    // }
    return false
}

export function isTimerId(id) {
    if (id.startsWith("@timer:")) {
        return true
    }
    return false
}