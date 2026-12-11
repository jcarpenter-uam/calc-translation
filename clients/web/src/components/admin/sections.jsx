import UserManagement from "@calc-translation/ui/components/admin/user-management";
import TenantManagement from "@calc-translation/ui/components/admin/tenant-management";
import LogViewing from "@calc-translation/ui/components/admin/log-viewing";
import ReviewsManagement from "@calc-translation/ui/components/admin/reviews";
import BugReportsManagement from "@calc-translation/ui/components/admin/bug-reports";
import { useAdmin } from "../../context/admin.jsx";

export function UserManagementSection() {
  const { users } = useAdmin();

  return (
    <UserManagement
      users={users.data}
      onToggleAdmin={users.toggleUserAdmin}
      onDeleteUser={users.deleteUser}
    />
  );
}

export function TenantManagementSection() {
  const { tenants } = useAdmin();

  return (
    <TenantManagement
      tenants={tenants.data}
      onCreateTenant={tenants.createTenant}
      onUpdateTenant={tenants.updateTenant}
      onDeleteTenant={tenants.deleteTenant}
      onDeleteAuth={async (tenantId, provider) => {
        const response = await fetch(`/api/tenant/${encodeURIComponent(tenantId)}/auth/${provider}`, {
          method: "DELETE",
        });
        if (response.ok) tenants.refetchTenants();
        return { ok: response.ok, closeEditor: response.status !== 204 };
      }}
    />
  );
}

export function LogViewingSection() {
  const { logs } = useAdmin();

  return (
    <LogViewing
      logs={logs.data}
      loading={logs.loading}
      error={logs.error}
      onRefresh={logs.fetchLogs}
    />
  );
}

export function ReviewsSection() {
  const { reviews } = useAdmin();

  return (
    <ReviewsManagement
      reviews={reviews.data}
      loading={reviews.loading}
      error={reviews.error}
      onRefresh={reviews.refetchReviews}
    />
  );
}

export function BugReportsSection() {
  const { bugReports } = useAdmin();

  return (
    <BugReportsManagement
      reports={bugReports.data}
      loading={bugReports.loading}
      error={bugReports.error}
      filter={bugReports.status}
      onFilterChange={bugReports.setStatus}
      onRefresh={bugReports.refetchBugReports}
      onViewLog={bugReports.getBugReportLog}
      onSetResolved={bugReports.setBugReportResolved}
    />
  );
}
