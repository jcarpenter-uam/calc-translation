import { useState } from "react";
import BugReports from "@calc-translation/ui/components/admin/bug-reports";

export default function BugReportsManagement({ onRefresh, ...props }) {
  const [filter, setFilter] = useState("open");
  const changeFilter = (nextFilter) => {
    setFilter(nextFilter);
    onRefresh(nextFilter);
  };
  return (
    <BugReports {...props} filter={filter} onFilterChange={changeFilter} onRefresh={onRefresh} />
  );
}
