import { createResource } from "frappe-ui"
import { employeeResource } from "./employee"



export function getTimeLogs(startDate = new Date(), endDate = null) { 
  return createResource({
    url: "erpnext.projects.doctype.timesheet.timesheet.get_time_logs",
    params: {
      start: startDate,
      end: endDate,
    },
    auto: true,
    cache: "timesheet:time_logs",
    transform(data) {
      return data.map((log) => {
        log.doctype = "Timesheet Detail";
        return log;
      });
    },
  });
}