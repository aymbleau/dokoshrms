// @ts-check

import { createResource, frappeRequest } from "frappe-ui";
import { employeeResource } from "@/data/employee";
import { toast } from "frappe-ui";

/** @type {Array<{ timerId: string }>} */ 
import { useLocalStorage } from "@vueuse/core";
export const timerStore = useLocalStorage("test:timerStore", [])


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

    return timerStore.value
}
export function getListOfTimeLogs() {

    return timeLogsListResource.data
}


function generateTimerId() {
    return `@timer:${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

export function makeNewTimer(data = {}) {
    return {
        ...data,
        from_time: ISOLocaleString(new Date()),
        to_time: "",
        timerId: generateTimerId(),
    }
}


export function ISOLocaleString(d) {
    const pad = n => n < 10 ? '0' + n : n;
    return d.getFullYear() + '-'
        + pad(d.getMonth() + 1) + '-'
        + pad(d.getDate()) + ' '
        + pad(d.getHours()) + ':'
        + pad(d.getMinutes()) + ':'
        + pad(d.getSeconds());
}

/**
 * @param {object} timeLog 
 * @returns {Promise<undefined>}
 */
export async function upsertTimeLog(timeLog) {
    // await employeeResource.promise

    if (isTimer(timeLog) && timeLog.to_time) {
        await upsertTimeLog({ ...timeLog, timerId: null })
        const index = timerStore.value.findIndex(timer => timer.timerId === timeLog.timerId);
        timerStore.value.splice(index, 1)
    } else if (isTimer(timeLog)) {
        const existingTimer = timerStore.value.find(timer => timer.timerId === timeLog.timerId);
        if (existingTimer) {
            Object.assign(existingTimer, timeLog);
        } else {
            timerStore.value.push(timeLog);
        }
    } else if (!timeLog.to_time) {
        const timer = makeNewTimer()
        Object.assign(timer, timeLog)
        timerStore.value.push(timer);
        toast({
            title: "Success",
            text: 'Timer Started!',
            icon: "check-circle",
            position: "bottom-center",
            iconClasses: "text-green-500",
        })
    } else {
        console.log(timeLog);

        timeLog.doctype = "Timesheet Detail";
        timeLog.employee ??= employeeResource.data?.name;

        if (!timeLog.to_time || !timeLog.activity_type) {
            throw new Error("To Time and Activity Type are required.");
        }

        const method = 'erpnext.projects.doctype.timesheet.timesheet.add_time_log';

        const requestData = JSON.stringify(timeLog);

        await frappeRequest({
            method: 'POST',
            url: '/api/method/' + method,
            params: { values: requestData },
        });
        timeLogsListResource.reload();
    }
   
    
}

/**
 * @param {string} id 
 * @returns {Promise<object>}
 */
export async function getTimeLog(id) {
    if (isTimerId(id)) {
        const timer = timerStore.value.find(timer => timer.timerId === id);
        if (!timer) {
            throw new Error("no such timer")
        }
        return timer
    } else {
        const list = await frappeRequest({
            method: 'POST',
            url: '/api/method/' + 'erpnext.projects.doctype.timesheet.timesheet.get_time_logs',
            params: {
                start: "0000-01-01 00:00:00Z",
                end: "9999-01-01 00:00:00Z",
                filters: JSON.stringify([["Timesheet Detail", "name", "=", id]]),
            },
        });
        
        return list[0]
    }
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


/**
 * @param {{ docstatus?: number; }} doc
 */
export function isReadOnly(doc) {
    return (doc.docstatus || 0) !== 0;
}
