import { ref } from "vue"
export const timerStore = ref([])

export function ISOLocaleString(d) {
    const pad = n => n < 10 ? '0' + n : n;
    return d.getFullYear() + '-'
        + pad(d.getMonth() + 1) + '-'
        + pad(d.getDate()) + 'T'
        + pad(d.getHours()) + ':'
        + pad(d.getMinutes()) + ':'
        + pad(d.getSeconds());
}

export function upsertTimerLog(data) {
    timerStore.value.push(data)
}
